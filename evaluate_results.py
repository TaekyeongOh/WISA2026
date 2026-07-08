"""
run_pilot.py 완료 후, SAS/MAS 결과를 ground_truth.csv와 IP 기준으로 조인해서
Accuracy, F1, 악성 Recall, 파싱 실패율, 평균 런타임/토큰, API 비용을 계산한다.

[2차 실험 대응 변경사항]
1. run 폴더 지원:
       python evaluate_results.py                          -> 가장 최근 run_* 폴더 자동 선택
       python evaluate_results.py data/outputs/run_...     -> 특정 run 폴더 지정
       python evaluate_results.py data/outputs             -> 구버전 평평한 결과도 평가 가능
2. API 비용 계산: run_metadata.json의 모델명으로 단가를 찾아
   prompt/completion 토큰에서 달러 비용을 산출 (Ollama는 $0).
   -> 1,000개 본 실험 비용 추정의 근거가 됨.

agent_output_*.csv에 label 컬럼이 없으면(구버전) raw_output에서 직접 파싱한다.
"""

import sys
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, recall_score, precision_score

GROUND_TRUTH = "data/ground_truth.csv"

# 1M 토큰당 (입력 단가, 출력 단가) 달러. ※ 가격은 변동되므로 실행 전
# https://openai.com/api/pricing 에서 최신 단가로 갱신할 것.
PRICING_PER_1M = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
}


def resolve_output_dir() -> Path:
    """인자로 받은 폴더 > 가장 최근 run_* 폴더 > data/outputs 순으로 결정."""
    if len(sys.argv) > 1:
        d = Path(sys.argv[1])
        if not d.exists():
            sys.exit(f"폴더가 존재하지 않습니다: {d}")
        return d

    base = Path("data/outputs")
    runs = sorted(base.glob("run_*"))
    if runs:
        latest = runs[-1]
        print(f"run 폴더 미지정 -> 가장 최근 폴더 자동 선택: {latest}")
        return latest
    return base


def load_model_pricing(output_dir: Path):
    """run_metadata.json의 모델명으로 단가를 찾는다. 못 찾으면 (0, 0)."""
    meta_path = output_dir / "run_metadata.json"
    model = None
    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            model = json.load(f).get("model")

    if not model or model.startswith("ollama/"):
        return model, (0.0, 0.0)

    for key, price in PRICING_PER_1M.items():
        if key in model:
            return model, price

    print(f"경고: '{model}'의 단가가 PRICING_PER_1M에 없어 비용을 $0으로 계산합니다. "
          f"단가표에 추가해주세요.")
    return model, (0.0, 0.0)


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


def evaluate(system_name: str, output_dir: Path, price_in: float, price_out: float) -> dict:
    gt = pd.read_csv(GROUND_TRUTH)[["ip", "label"]].rename(columns={"label": "true_label"})

    pred_path = output_dir / f"agent_output_{system_name}.csv"
    if not pred_path.exists():
        return {"system": system_name, "note": f"{pred_path} 없음 - 실행이 완료되었는지 확인"}
    pred = pd.read_csv(pred_path)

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
        print(f"[{system_name}] 참고: label 컬럼이 없어 raw_output에서 직접 파싱했습니다.")

    if len(valid) == 0:
        return {"system": system_name, "total": total, "parse_fail_count": int(parse_fail),
                "note": "유효한 예측이 하나도 없음 - raw_output을 직접 확인하세요"}

    y_true = valid["true_label"].astype(int)
    y_pred = valid["pred_binary"].astype(int)

    # ---------- API 비용 계산 ----------
    prompt_sum = pred["prompt_tokens"].sum(skipna=True)
    completion_sum = pred["completion_tokens"].sum(skipna=True)
    cost = (prompt_sum * price_in + completion_sum * price_out) / 1_000_000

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
        "total_prompt_tokens": int(prompt_sum),
        "total_completion_tokens": int(completion_sum),
        "api_cost_usd": round(cost, 4),
        "crew_error_count": int(pred["error"].notna().sum()),
    }


if __name__ == "__main__":
    output_dir = resolve_output_dir()
    model, (price_in, price_out) = load_model_pricing(output_dir)
    print(f"평가 대상: {output_dir}  (모델: {model or '메타데이터 없음'}, "
          f"단가: ${price_in}/${price_out} per 1M)\n")

    results = [evaluate("sas", output_dir, price_in, price_out),
               evaluate("mas", output_dir, price_in, price_out)]
    summary = pd.DataFrame(results)
    print(summary.to_string(index=False))

    summary.to_csv(output_dir / "evaluation_summary.csv", index=False)
    print(f"\n저장 완료: {output_dir / 'evaluation_summary.csv'}")

    # 1,000개 본 실험 비용 추정 (파일럿 40개 기준 단순 스케일업)
    if price_in > 0 and "api_cost_usd" in summary.columns:
        pilot_cost = summary["api_cost_usd"].sum()
        print(f"\n[본 실험 비용 추정] 파일럿 총 ${pilot_cost:.4f} × 25배(40->1000개) "
              f"≈ ${pilot_cost * 25:.2f}")