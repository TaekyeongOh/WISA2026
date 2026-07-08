"""
파일럿(40개 IP)로 SAS -> MAS 순서로 각각 실행하고,
IP별 결과/런타임/토큰 사용량을 CSV로 저장한다.

실행 전 체크리스트:
1. python smoke_test.py 로 도구 3개가 정상 동작하는지 먼저 확인했는가
2. LLM 서버(Ollama 등)가 켜져 있는가
3. data/pilot_ip_list_40.csv 가 이 프로젝트의 data/ 폴더에 있는가
"""

import sys
if sys.platform == "win32":
    # Windows 한국어 환경 기본 콘솔 인코딩(cp949)이 crewAI가 출력하는
    # 이모지(🚀📋✅🔧 등)를 표현하지 못해 로그가 깨지는 문제 방지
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
OUTPUT_DIR = "data/outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)

llm = LLM(
    model=os.getenv("LLM_MODEL", "ollama/llama3.1:8b"),
    base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434"),
    temperature=0,
)


def run_experiment(system_name: str, build_fn):
    ip_list = pd.read_csv(PILOT_CSV)["ip"].tolist()
    crew = build_fn(llm)
    results = []

    for i, ip in enumerate(ip_list, start=1):
        start = time.perf_counter()
        try:
            output = crew.kickoff(inputs={"ip": ip})
            elapsed = time.perf_counter() - start

            # 사용 중인 crewAI 버전에 따라 token_usage 속성명이 다를 수 있음.
            # 첫 실행 시 print(output) / print(dir(output))으로 실제 구조 확인 권장.
            usage = getattr(output, "token_usage", None)

            # output_pydantic을 Task 3에 걸어뒀으므로, 파싱 성공 시
            # output.pydantic에서 바로 필드를 꺼낼 수 있다 (raw_output 텍스트
            # 파싱보다 훨씬 안정적).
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
            print(f"[{system_name}] {i}/{len(ip_list)} 완료 — {ip} ({elapsed:.1f}s)")

        except Exception as e:
            elapsed = time.perf_counter() - start
            results.append({
                "ip": ip,
                "raw_output": None,
                "label": None,
                "risk_score": None,
                "confidence": None,
                "runtime_sec": round(elapsed, 2),
                "total_tokens": None,
                "prompt_tokens": None,
                "completion_tokens": None,
                "cached_prompt_tokens": None,
                "successful_requests": None,
                "error": str(e),
            })
            print(f"[{system_name}] {i}/{len(ip_list)} 실패 — {ip}: {e}")

        # 10개마다 중간 저장 (중단되어도 복구 가능하도록)
        if i % 10 == 0 or i == len(ip_list):
            pd.DataFrame(results).to_csv(
                f"{OUTPUT_DIR}/agent_output_{system_name}.csv", index=False
            )
            print(f"  ↳ 중간 저장 완료 ({i}/{len(ip_list)})")

    return pd.DataFrame(results)


if __name__ == "__main__":
    metadata = {}

    metadata["sas_start"] = datetime.now().isoformat()
    print("=== SAS 파일럿 실행 (40개) ===")
    run_experiment("sas", build_sas_crew)
    metadata["sas_end"] = datetime.now().isoformat()

    metadata["mas_start"] = datetime.now().isoformat()
    print("\n=== MAS 파일럿 실행 (40개) ===")
    run_experiment("mas", build_mas_crew)
    metadata["mas_end"] = datetime.now().isoformat()

    with open(f"{OUTPUT_DIR}/run_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(
        "\n완료. data/outputs/agent_output_sas.csv, agent_output_mas.csv, "
        "run_metadata.json 확인."
    )