"""
run_pilot.py로 40개를 통째로 돌리기 전에,
SAS/MAS 크루가 실제로 에러 없이 끝까지 도는지 IP 2개로만 먼저 확인한다.
"""

import sys
if sys.platform == "win32":
    # Windows 한국어 환경 기본 콘솔 인코딩(cp949)이 crewAI가 출력하는
    # 이모지(🚀📋✅🔧 등)를 표현하지 못해 로그가 깨지는 문제 방지
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import os
import time
from dotenv import load_dotenv
from crewai import LLM

from crews.sas_crew import build_sas_crew
from crews.mas_crew import build_mas_crew

load_dotenv()

TEST_IPS = ["8.8.8.8", "1.1.1.1"]

llm = LLM(
    model=os.getenv("LLM_MODEL"),
    base_url=os.getenv("LLM_BASE_URL"),
    temperature=0,
)


def try_crew(system_name: str, crew):
    for ip in TEST_IPS:
        print(f"\n--- [{system_name}] {ip} ---")
        start = time.perf_counter()
        output = crew.kickoff(inputs={"ip": ip})
        elapsed = time.perf_counter() - start

        print("최종 출력:", output.raw)
        print(f"소요 시간: {elapsed:.1f}초")

        # token_usage 속성이 실제로 어떻게 생겼는지 여기서 눈으로 확인
        usage = getattr(output, "token_usage", None)
        print("token_usage 객체:", usage)


if __name__ == "__main__":
    print("=== SAS 드라이런 (IP 2개) ===")
    try_crew("sas", build_sas_crew(llm))

    print("\n=== MAS 드라이런 (IP 2개) ===")
    try_crew("mas", build_mas_crew(llm))

    print("\n드라이런 완료. 에러 없이 여기까지 왔고 최종 출력이 JSON 형태로 "
          "나왔다면 run_pilot.py로 40개 전체를 돌려도 됩니다.")