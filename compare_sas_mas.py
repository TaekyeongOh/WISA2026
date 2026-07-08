"""
evaluate_results.py 이후, SAS와 MAS가 IP별로 정말 같은 예측을 냈는지,
그리고 토큰 사용량에 극단적인 이상치(무한루프성 폭주)가 있는지 확인한다.

사용법:
    python compare_sas_mas.py
"""

import pandas as pd
from evaluate_results import get_label_risk_confidence

OUTPUT_DIR = "data/outputs"

sas = pd.read_csv(f"{OUTPUT_DIR}/agent_output_sas.csv")
mas = pd.read_csv(f"{OUTPUT_DIR}/agent_output_mas.csv")

for df in (sas, mas):
    extracted = df.apply(get_label_risk_confidence, axis=1, result_type="expand")
    extracted.columns = ["final_label", "final_risk_score", "final_confidence"]
    df[["final_label", "final_risk_score", "final_confidence"]] = extracted

merged = sas.merge(
    mas, on="ip", suffixes=("_sas", "_mas")
)

merged["agree"] = merged["final_label_sas"] == merged["final_label_mas"]

print("=== SAS vs MAS 라벨 일치 여부 ===")
print(f"전체 {len(merged)}개 중 일치: {merged['agree'].sum()}개 "
      f"({merged['agree'].mean() * 100:.1f}%)")
print("\n불일치한 IP 목록:")
print(merged.loc[~merged["agree"], ["ip", "final_label_sas", "final_label_mas"]]
      .to_string(index=False))

print("\n=== 토큰 사용량 분포 (이상치 확인) ===")
print("--- SAS ---")
print(sas["total_tokens"].describe())
print("\n--- MAS ---")
print(mas["total_tokens"].describe())

print("\n=== 토큰 상위 5개 IP (SAS) ===")
print(sas.nlargest(5, "total_tokens")[["ip", "total_tokens", "runtime_sec"]].to_string(index=False))

print("\n=== 토큰 상위 5개 IP (MAS) ===")
print(mas.nlargest(5, "total_tokens")[["ip", "total_tokens", "runtime_sec"]].to_string(index=False))