"""
run_pilot.py 완료 후, SAS/MAS 결과를 ground_truth.csv와 IP 기준으로 조인해서
Accuracy, F1, 악성 Recall, 파싱 실패율, 평균 런타임/토큰을 계산한다.

agent_output_*.csv에 label/risk_score/confidence 컬럼이 이미 있으면 그걸 쓰고,
없으면(구버전 run_pilot.py로 생성된 경우) raw_output 텍스트에서 JSON을 직접
파싱해서 뽑아낸다. -> 다시 실험을 돌릴 필요 없이 기존 결과로 평가 가능.

사용법:
    python evaluate_results.py
"""

import json
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, recall_score, precision_score

# 실제 ground_truth.csv 경로에 맞게 수정하세요
GROUND_TRUTH = "data/ground_truth.csv"
OUTPUT_DIR = "data/outputs"


def label_to_binary(label):
    """모델이 뱉은 '정상'/'악성' 문자열을 0/1로 변환. 형식이 이상하면 None."""
    if pd.isna(label):
        return None
    label = str(label).strip()
    if label == "악성":
        return 1
    if label == "정상":
        return 0
    return None  # 모델이 스키마를 벗어난 값을 내놓은 경우


def extract_from_raw(raw_output):
    """raw_output 텍스트 안에서 { ... } JSON 구간을 찾아 파싱."""
    if pd.isna(raw_output):
        return None, None, None
    text = str(raw_output)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None, None, None
    try:
        parsed = json.loads(text[start:end + 1])
        return parsed.get("label"), parsed.get("risk_score"), parsed.get("confidence")
    except (json.JSONDecodeError, AttributeError):
        return None, None, None


def get_label_risk_confidence(row):
    """label 컬럼이 이미 있고 값이 있으면 그대로, 없으면 raw_output에서 파싱."""
    existing_label = row.get("label")
    if pd.notna(existing_label):
        return existing_label, row.get("risk_score"), row.get("confidence")
    return extract_from_raw(row.get("raw_output"))


def evaluate(system_name: str) -> dict:
    gt = pd.read_csv(GROUND_TRUTH)[["ip", "label"]].rename(columns={"label": "true_label"})
    pred = pd.read_csv(f"{OUTPUT_DIR}/agent_output_{system_name}.csv")

    used_fallback_parsing = "label" not in pred.columns

    extracted = pred.apply(get_label_risk_confidence, axis=1, result_type="expand")
    extracted.columns = ["final_label", "final_risk_score", "final_confidence"]
    pred = pd.concat([pred, extracted], axis=1)

    merged = pred.merge(gt, on="ip", how="left")
    merged["pred_binary"] = merged["final_label"].apply(label_to_binary)

    total = len(merged)
    parse_fail = merged["pred_binary"].isna().sum()
    valid = merged.dropna(subset=["pred_binary", "true_label"])

    if used_fallback_parsing:
        print(f"[{system_name}] 참고: label 컬럼이 없어 raw_output에서 직접 파싱했습니다 "
              f"(구버전 run_pilot.py로 생성된 결과로 보입니다).")

    if len(valid) == 0:
        return {"system": system_name, "total": total, "parse_fail_count": int(parse_fail),
                "note": "유효한 예측이 하나도 없음 - raw_output을 직접 확인하세요"}

    y_true = valid["true_label"].astype(int)
    y_pred = valid["pred_binary"].astype(int)

    return {
        "system": system_name,
        "total": total,
        "parse_fail_count": int(parse_fail),
        "parse_fail_rate": round(parse_fail / total, 3),
        "accuracy": round(accuracy_score(y_true, y_pred), 3),
        "f1": round(f1_score(y_true, y_pred, zero_division=0), 3),
        "malicious_recall": round(recall_score(y_true, y_pred, pos_label=1, zero_division=0), 3),
        "malicious_precision": round(precision_score(y_true, y_pred, pos_label=1, zero_division=0), 3),
        "avg_runtime_sec": round(pred["runtime_sec"].mean(), 2),
        "avg_total_tokens": round(pred["total_tokens"].mean(skipna=True), 1),
        "crew_error_count": int(pred["error"].notna().sum()),
    }


if __name__ == "__main__":
    results = [evaluate("sas"), evaluate("mas")]
    summary = pd.DataFrame(results)
    print(summary.to_string(index=False))
    summary.to_csv(f"{OUTPUT_DIR}/evaluation_summary.csv", index=False)
    print(f"\n저장 완료: {OUTPUT_DIR}/evaluation_summary.csv")