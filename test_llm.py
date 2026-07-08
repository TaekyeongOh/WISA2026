"""
crewAI Agent/Task 없이, .env에 설정한 LLM(Ollama 등)이 실제로
잘 연결되는지만 먼저 확인하는 스크립트.
"""

import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import os
from dotenv import load_dotenv
from crewai import LLM

load_dotenv()

llm = LLM(
    model=os.getenv("LLM_MODEL"),
    base_url=os.getenv("LLM_BASE_URL"),
)

print(f"모델: {os.getenv('LLM_MODEL')}")
print(f"서버: {os.getenv('LLM_BASE_URL')}")
print("연결 시도 중...\n")

response = llm.call("안녕? 한 문장으로만 대답해줘.")
print("응답:", response)