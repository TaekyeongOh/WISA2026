"""
SAS와 MAS가 IP별로 정말 같은 예측을 냈는지(라벨 일치율),
IP당 '실제' 토큰 사용량과 이상치, 429/에러로 오염된 행을 확인한다.

[중요] agent_output_*.csv의 total_tokens / successful_requests는
IP별 값이 아니라 crew 객체에 누적되는 값이므로, IP당 실제 사용량은
반드시 차분(diff)으로 복원해서 분석한다.
"""

import sys
from pathlib import Path
import pandas as pd
from evaluate_results import get_label_risk_confidence

RUNTIME_OUTLIER_SEC = 90  # 이보다 길면 429 재시도 대기가 포함됐을 가능성


def resolve_output_dir() -> Path:
    if len(sys.argv) > 1:
        d = Path(sys.argv[1])
        if not d.exists():
            sys.exit(f"폴더가 존재하지 않습니다: {d}")
        return d
    base = Path("data/outputs")
    runs = sorted(base.glob("run_*"))
    if runs:
        print(f"run 폴더 미지정 -> 가장 최근 폴더 자동 선택: {runs[-1]}\n")
        return runs[-1]
    return base


def add_per_ip_tokens(df: pd.DataFrame) -> pd.DataFrame:
    """누적 카운터를 차분해서 IP당 실제 토큰/요청수 컬럼을 추가한다.

    주의: 재개(--resume)된 run은 CSV 행 순서가 실행 순서와 같고,
    새 세션에서 crew 카운터가 0부터 다시 시작하므로 차분이 음수가 되는
    지점이 세션 경계다. 음수 차분은 '해당 행의 원래 누적값'으로 대체한다.
    """
    for col, new in [("total_tokens", "tokens_per_ip"),
                     ("successful_requests", "requests_per_ip")]:
        if col not in df.columns:
            continue
        d = df[col].diff()
        d.iloc[0] = df[col].iloc[0]          # 첫 행 = 누적 시작값
        neg = d < 0                           # 세션 경계(카운터 리셋)
        d[neg] = df.loc[neg, col]
        df[new] = d
    return df


output_dir = resolve_output_dir()
sas = pd.read_csv(output_dir / "agent_output_sas.csv")
mas = pd.read_csv(output_dir / "agent_output_mas.csv")

for df in (sas, mas):
    extracted = df.apply(get_label_risk_confidence, axis=1, result_type="expand")
    extracted.columns = ["final_label", "final_risk_score", "final_confidence"]
    df[["final_label", "final_risk_score", "final_confidence"]] = extracted
    add_per_ip_tokens(df)

# ---------- 0. 에러/오염 행 점검 ----------
print("=== 데이터 품질 점검 ===")
for name, df in [("SAS", sas), ("MAS", mas)]:
    errs = df[df["error"].notna()]
    slow = df[df["runtime_sec"] > RUNTIME_OUTLIER_SEC]
    print(f"[{name}] 에러 행: {len(errs)}개 / "
          f"런타임 {RUNTIME_OUTLIER_SEC}s 초과(429 대기 포함 의심): {len(slow)}개")
    if len(errs):
        print("  에러 IP:", errs["ip"].tolist())
        print("  -> python run_pilot.py --resume", output_dir, "으로 재실행 가능")
    if len(slow):
        print("  런타임 아웃라이어 IP:", slow["ip"].tolist(),
              "(효율성 분석 시 각주/제외 대상)")

# ---------- 1. 라벨 일치율 ----------
merged = sas.merge(mas, on="ip", suffixes=("_sas", "_mas"))
merged["agree"] = merged["final_label_sas"] == merged["final_label_mas"]

print("\n=== SAS vs MAS 라벨 일치 여부 ===")
print(f"전체 {len(merged)}개 중 일치: {int(merged['agree'].sum())}개 "
      f"({merged['agree'].mean() * 100:.1f}%)")
dis = merged.loc[~merged["agree"],
                 ["ip", "final_label_sas", "final_label_mas",
                  "final_confidence_sas", "final_confidence_mas"]]
if len(dis):
    print("\n불일치한 IP 목록:")
    print(dis.to_string(index=False))
else:
    print("불일치 없음 — 1차 실험과 동일하게 100% 일치 (구조적 수렴 가설 지지)")

# ---------- 2. IP당 실제 토큰 (차분 기반) ----------
print("\n=== IP당 실제 토큰 사용량 (누적 아님, 차분 복원값) ===")
for name, df in [("SAS", sas), ("MAS", mas)]:
    t = df["tokens_per_ip"]
    print(f"\n--- {name} ---")
    print(f"평균 {t.mean():,.0f} / 중앙값 {t.median():,.0f} / "
          f"최소 {t.min():,.0f} / 최대 {t.max():,.0f} / 합계 {t.sum():,.0f}")

ratio_mean = mas["tokens_per_ip"].mean() / sas["tokens_per_ip"].mean()
ratio_median = mas["tokens_per_ip"].median() / sas["tokens_per_ip"].median()
print(f"\nMAS/SAS 토큰 비율: 평균 기준 {ratio_mean:.2f}배, "
      f"중앙값 기준 {ratio_median:.2f}배")
print("(중앙값 기준이 이상치에 강건 — 보고서에는 둘 다 기재 권장)")

# ---------- 3. 토큰 이상치 (IP당 실제값 기준) ----------
for name, df in [("SAS", sas), ("MAS", mas)]:
    print(f"\n=== IP당 토큰 상위 5개 ({name}) ===")
    print(df.nlargest(5, "tokens_per_ip")
          [["ip", "tokens_per_ip", "requests_per_ip", "runtime_sec"]]
          .to_string(index=False))