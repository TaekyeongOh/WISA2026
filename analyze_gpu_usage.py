"""
run_pilot.py 실행이 끝난 후, gpu_logger.py가 남긴 gpu_log.csv와
run_pilot.py가 남긴 run_metadata.json(SAS/MAS 구간 시작~끝 시각)을 합쳐서
SAS 구간 / MAS 구간 각각의 평균·최대 GPU 사용률을 계산한다.

사용법 (run_pilot.py, gpu_logger.py 둘 다 끝난 뒤):
    python analyze_gpu_usage.py
"""

import json
import pandas as pd

GPU_LOG = "data/outputs/gpu_log.csv"
METADATA = "data/outputs/run_metadata.json"
OUTPUT = "data/outputs/gpu_usage_summary.csv"


def summarize(gpu_log: pd.DataFrame, meta: dict, phase: str) -> dict:
    start = pd.to_datetime(meta[f"{phase}_start"])
    end = pd.to_datetime(meta[f"{phase}_end"])
    window = gpu_log[(gpu_log["timestamp"] >= start) & (gpu_log["timestamp"] <= end)]

    if len(window) == 0:
        print(f"경고: {phase} 구간에 해당하는 GPU 로그가 없습니다. "
              f"gpu_logger.py를 run_pilot.py와 동시에 켜두셨는지 확인하세요.")

    return {
        "phase": phase,
        "duration_sec": (end - start).total_seconds(),
        "avg_gpu_util_percent": window["gpu_util_percent"].mean(),
        "max_gpu_util_percent": window["gpu_util_percent"].max(),
        "avg_mem_used_mb": window["mem_used_mb"].mean(),
        "sample_count": len(window),
    }


if __name__ == "__main__":
    gpu_log = pd.read_csv(GPU_LOG, parse_dates=["timestamp"])

    with open(METADATA, "r", encoding="utf-8") as f:
        meta = json.load(f)

    summary = pd.DataFrame([
        summarize(gpu_log, meta, "sas"),
        summarize(gpu_log, meta, "mas"),
    ])

    print(summary.to_string(index=False))
    summary.to_csv(OUTPUT, index=False)
    print(f"\n저장 완료: {OUTPUT}")