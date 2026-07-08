"""
GPU 사용률/VRAM 사용량을 2초 간격으로 기록한다.
run_pilot.py를 돌리는 동안 '별도 터미널'에서 같이 실행해두면,
나중에 SAS 구간/MAS 구간의 GPU 사용률을 비교할 수 있다.

사용법:
    (터미널 1) python run_pilot.py
    (터미널 2) python gpu_logger.py

Ctrl+C로 종료할 때까지 계속 기록한다. run_pilot.py가 끝나면 같이 꺼주면 된다.
"""

import csv
import subprocess
import time
from datetime import datetime
from pathlib import Path

OUTPUT_PATH = Path("data/outputs/gpu_log.csv")
OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
POLL_INTERVAL_SEC = 2


def query_gpu():
    result = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=utilization.gpu,memory.used,memory.total",
            "--format=csv,noheader,nounits",
        ],
        encoding="utf-8",
    )
    util, mem_used, mem_total = [x.strip() for x in result.strip().split(",")]
    return float(util), float(mem_used), float(mem_total)


if __name__ == "__main__":
    write_header = not OUTPUT_PATH.exists()
    with open(OUTPUT_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["timestamp", "gpu_util_percent", "mem_used_mb", "mem_total_mb"])

        print(f"GPU 로깅 시작 (Ctrl+C로 종료) -> {OUTPUT_PATH}")
        try:
            while True:
                util, mem_used, mem_total = query_gpu()
                ts = datetime.now().isoformat()
                writer.writerow([ts, util, mem_used, mem_total])
                f.flush()
                print(f"{ts}  GPU {util:.0f}%  VRAM {mem_used:.0f}/{mem_total:.0f}MB")
                time.sleep(POLL_INTERVAL_SEC)
        except KeyboardInterrupt:
            print("\nGPU 로깅 종료.")