"""
파일럿(40개 IP)로 SAS -> MAS 순서로 각각 실행하고,
IP별 결과/런타임/토큰 사용량을 CSV로 저장한다.

[Gemini 무료 티어 + 재개(resume) 지원 버전]
1. 실행마다 data/outputs/run_YYYYMMDD_HHMMSS[_태그]/ 폴더 생성 (덮어쓰기 방지)
2. LLM_MODEL 접두사로 자동 분기: ollama/ -> 로컬, gemini/ -> Gemini API, 그 외 -> OpenAI
3. 무료 티어 보호장치:
   - gemini인데 flash 계열이 아니면 실행 전 중단 (무료 대상 아님)
   - 429 분당 한도 -> 자동 대기 후 재시도(최대 3회)
   - 429 일일 한도(RPD) -> 중간 저장 후 안전 종료
4. 재개 모드: 중단된 run 폴더를 지정하면 성공한 IP는 건너뛰고
   실패/미완료 IP만 이어서 실행 (SAS가 이미 끝났으면 자동으로 MAS부터 진행)

사용법:
    python run_pilot.py                                        # 새 실행
    python run_pilot.py gemini_flash                           # 새 실행 + 폴더 태그
    python run_pilot.py --resume data/outputs/run_20260708_...  # 이어서 실행

.env 예시:
    LLM_MODEL=gemini/gemini-3.1-flash-lite
    GEMINI_API_KEY=AQ.xxxx   (새 형식 AQ. 키 / 구형식 AIza 키 모두 가능)

※ "확실한 무료"의 최종 보증은 코드가 아니라, AI Studio에서 이 키의 프로젝트가
   Free 플랜(결제 미연결)인지 확인하는 것. 결제 미연결이면 한도 초과 시
   과금이 아니라 429 에러만 발생한다.
※ rate limit은 키가 아닌 "프로젝트" 단위이므로 같은 프로젝트에서 키만 바꿔도
   한도는 늘지 않는다. 기본 전략은 리셋(태평양 자정) 후 --resume.
"""

import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import os
import time
import json
from datetime import datetime
import pandas as pd
from dotenv import load_dotenv
from crewai import LLM

from crews.sas_crew import build_sas_crew
from crews.mas_crew import build_mas_crew

load_dotenv()

PILOT_CSV = "data/pilot_ip_list_40.csv"
SEED = 42                 # OpenAI 계열에서만 사용
RATE_LIMIT_RETRIES = 3    # 분당 한도(429) 시 재시도 횟수
RATE_LIMIT_WAIT_SEC = 65  # 분당 한도는 롤링 윈도우이므로 60초+여유 대기

# ---------- 인자 처리: 새 실행 vs 재개 ----------
args = sys.argv[1:]
RESUME = False
run_tag = ""

if args and args[0] == "--resume":
    if len(args) < 2:
        sys.exit("사용법: python run_pilot.py --resume <기존 run 폴더 경로>")
    OUTPUT_DIR = args[1].rstrip("/\\")
    if not os.path.isdir(OUTPUT_DIR):
        sys.exit(f"폴더가 존재하지 않습니다: {OUTPUT_DIR}")
    RESUME = True
    run_id = os.path.basename(OUTPUT_DIR)
    print(f"재개 모드: {OUTPUT_DIR} 의 미완료 IP만 이어서 실행합니다.\n")
else:
    if args:
        run_tag = args[0].strip()
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S") + (f"_{run_tag}" if run_tag else "")
    OUTPUT_DIR = os.path.join("data", "outputs", f"run_{run_id}")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"이번 실행 결과 저장 폴더: {OUTPUT_DIR}\n")

# ---------- LLM 설정 (Ollama / Gemini / OpenAI 자동 분기) ----------
MODEL_NAME = os.getenv("LLM_MODEL", "gemini/gemini-3.1-flash-lite")

llm_kwargs = {"model": MODEL_NAME, "temperature": 0}

if MODEL_NAME.startswith("ollama/"):
    llm_kwargs["base_url"] = os.getenv("LLM_BASE_URL", "http://localhost:11434")

elif MODEL_NAME.startswith("gemini/"):
    if not os.getenv("GEMINI_API_KEY"):
        sys.exit("오류: .env에 GEMINI_API_KEY가 없습니다. AI Studio에서 발급한 키를 넣어주세요.")
    # 무료 티어 대상은 Flash/Flash-Lite/Gemma 계열. Pro 계열은 유료 전용이므로 차단.
    if not any(k in MODEL_NAME.lower() for k in ("flash", "gemma")):
        sys.exit(
            f"중단: '{MODEL_NAME}'은(는) 무료 티어 대상 모델이 아닐 수 있습니다.\n"
            "무료로 사용하려면 flash 또는 gemma 계열"
            "(예: gemini/gemini-3.1-flash-lite)을 지정하세요."
        )

else:  # OpenAI 계열
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit("오류: .env에 OPENAI_API_KEY가 없습니다.")
    llm_kwargs["seed"] = SEED

llm = LLM(**llm_kwargs)
print(f"모델: {MODEL_NAME} (temperature=0)")


def is_rate_limit_error(e: Exception) -> bool:
    msg = str(e)
    return "429" in msg or "RESOURCE_EXHAUSTED" in msg or "RateLimit" in msg


def is_daily_quota_error(e: Exception) -> bool:
    """일일 한도(RPD) 소진 여부 추정. 에러 메시지에 per-day 관련 문구가 있으면 True."""
    msg = str(e).lower()
    return "per day" in msg or "daily" in msg or "perday" in msg or "rpd" in msg


def save_results(system_name: str, results: list):
    pd.DataFrame(results).to_csv(
        f"{OUTPUT_DIR}/agent_output_{system_name}.csv", index=False
    )


def load_previous(system_name: str, ip_list: list):
    """재개 모드: 기존 CSV에서 성공한 행만 살리고, 나머지 IP를 남은 목록으로 반환."""
    out_csv = f"{OUTPUT_DIR}/agent_output_{system_name}.csv"
    if not os.path.exists(out_csv):
        return [], ip_list

    prev = pd.read_csv(out_csv)
    # 성공 = error가 비어있는 행 (실패했던 IP는 이번에 다시 시도)
    ok = prev[prev["error"].isna()]
    done_ips = set(ok["ip"].astype(str))
    results = ok.to_dict("records")
    remaining = [ip for ip in ip_list if str(ip) not in done_ips]

    print(f"[{system_name}] 기존 결과: 성공 {len(done_ips)}개 유지, "
          f"남은 IP {len(remaining)}개 실행 예정")
    return results, remaining


def run_experiment(system_name: str, build_fn):
    ip_list = pd.read_csv(PILOT_CSV)["ip"].tolist()

    if RESUME:
        results, remaining = load_previous(system_name, ip_list)
        if not remaining:
            print(f"[{system_name}] 이미 40/40 완료 — 건너뜁니다.")
            return
    else:
        results, remaining = [], ip_list

    crew = build_fn(llm)
    total = len(ip_list)

    for ip in remaining:
        start = time.perf_counter()
        output, last_err = None, None

        # 분당 한도(429) 대응: 대기 후 재시도
        for attempt in range(1, RATE_LIMIT_RETRIES + 1):
            try:
                output = crew.kickoff(inputs={"ip": ip})
                break
            except Exception as e:
                last_err = e
                if is_rate_limit_error(e):
                    if is_daily_quota_error(e):
                        print(f"\n[{system_name}] 일일 요청 한도(RPD) 소진으로 보입니다: {e}")
                        save_results(system_name, results)
                        print(f"현재까지 {len(results)}/{total}개 저장 완료.")
                        print("한도는 태평양 시간 자정(한국 오후 4~5시경)에 리셋됩니다.")
                        print(f"재개 명령: python run_pilot.py --resume {OUTPUT_DIR}")
                        sys.exit(0)
                    print(f"[{system_name}] {ip}: 분당 한도 도달 "
                          f"({attempt}/{RATE_LIMIT_RETRIES}) — {RATE_LIMIT_WAIT_SEC}초 대기")
                    time.sleep(RATE_LIMIT_WAIT_SEC)
                else:
                    break  # rate limit 외 에러는 재시도하지 않음

        elapsed = time.perf_counter() - start

        if output is not None:
            usage = getattr(output, "token_usage", None)
            parsed = getattr(output, "pydantic", None)
            results.append({
                "ip": ip,
                "raw_output": output.raw,
                "label": getattr(parsed, "label", None),
                "risk_score": getattr(parsed, "risk_score", None),
                "confidence": getattr(parsed, "confidence", None),
                "runtime_sec": round(elapsed, 2),
                "total_tokens": getattr(usage, "total_tokens", None),
                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                "completion_tokens": getattr(usage, "completion_tokens", None),
                "cached_prompt_tokens": getattr(usage, "cached_prompt_tokens", None),
                "successful_requests": getattr(usage, "successful_requests", None),
                "error": None,
            })
            print(f"[{system_name}] {len(results)}/{total} 완료 — {ip} ({elapsed:.1f}s)")
        else:
            results.append({
                "ip": ip, "raw_output": None, "label": None, "risk_score": None,
                "confidence": None, "runtime_sec": round(elapsed, 2),
                "total_tokens": None, "prompt_tokens": None,
                "completion_tokens": None, "cached_prompt_tokens": None,
                "successful_requests": None, "error": str(last_err),
            })
            print(f"[{system_name}] {len(results)}/{total} 실패 — {ip}: {last_err}")

        # 5개마다 중간 저장 (중단되어도 --resume으로 복구 가능하도록)
        if len(results) % 5 == 0 or len(results) == total:
            save_results(system_name, results)
            print(f"  ↳ 중간 저장 완료 ({len(results)}/{total})")

    save_results(system_name, results)


if __name__ == "__main__":
    meta_path = f"{OUTPUT_DIR}/run_metadata.json"

    # 재개 모드면 기존 메타데이터를 이어서 기록
    if RESUME and os.path.exists(meta_path):
        with open(meta_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)
        metadata.setdefault("resumed_at", []).append(datetime.now().isoformat())
    else:
        metadata = {
            "run_id": run_id,
            "model": MODEL_NAME,
            "temperature": 0,
            "seed": SEED if (not MODEL_NAME.startswith(("ollama/", "gemini/"))) else None,
            "pilot_csv": PILOT_CSV,
            "tool_cache": os.getenv("TOOL_CACHE_PATH", "data/raw_tool_cache.json"),
            "note": "gemini free tier: temperature=0이어도 완전한 결정성 비보장",
            "sas_start": datetime.now().isoformat(),
        }

    print("\n=== SAS 파일럿 실행 (40개) ===")
    run_experiment("sas", build_sas_crew)
    metadata["sas_end"] = datetime.now().isoformat()

    metadata.setdefault("mas_start", datetime.now().isoformat())
    print("\n=== MAS 파일럿 실행 (40개) ===")
    run_experiment("mas", build_mas_crew)
    metadata["mas_end"] = datetime.now().isoformat()

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    print(f"\n완료. {OUTPUT_DIR}/ 확인. 평가: python evaluate_results.py {OUTPUT_DIR}")