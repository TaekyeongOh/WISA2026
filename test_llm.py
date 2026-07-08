"""
crewAI Agent/Task 없이, .env에 설정한 LLM이 실제로 잘 연결되는지만
먼저 확인하는 스크립트. (Ollama 로컬 / Gemini API / OpenAI API 지원)

.env 예시 (Gemini 무료 티어, 2차 실험):
    LLM_MODEL=gemini/gemini-2.5-flash
    GEMINI_API_KEY=AQ.xxxx   (새 형식 AQ. 키 / 구형식 AIza 키 모두 가능)

.env 예시 (Ollama 로컬, 1차 실험):
    LLM_MODEL=ollama/llama3.1:8b
    LLM_BASE_URL=http://localhost:11434
"""

import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import os
from dotenv import load_dotenv
from crewai import LLM

load_dotenv()

MODEL_NAME = os.getenv("LLM_MODEL", "gemini/gemini-2.5-flash")

llm_kwargs = {"model": MODEL_NAME, "temperature": 0}

if MODEL_NAME.startswith("ollama/"):
    llm_kwargs["base_url"] = os.getenv("LLM_BASE_URL", "http://localhost:11434")
    print(f"모델: {MODEL_NAME} (로컬 Ollama)")
    print(f"서버: {llm_kwargs['base_url']}")

elif MODEL_NAME.startswith("gemini/"):
    key = os.getenv("GEMINI_API_KEY")
    print(f"모델: {MODEL_NAME} (Gemini API)")
    if not key:
        print("오류: .env에 GEMINI_API_KEY가 없습니다. AI Studio에서 발급한 키를 넣어주세요.")
        sys.exit(1)
    print(f"API 키: {key[:5]}...{key[-4:]} (마스킹됨)")
    if "flash" not in MODEL_NAME.lower():
        print(f"경고: '{MODEL_NAME}'은(는) 무료 티어 대상이 아닐 수 있습니다. "
              "무료 사용은 flash 계열을 권장합니다.")

else:  # OpenAI 계열
    key = os.getenv("OPENAI_API_KEY")
    print(f"모델: {MODEL_NAME} (OpenAI API)")
    if not key:
        print("오류: .env에 OPENAI_API_KEY가 없습니다. 먼저 설정해주세요.")
        sys.exit(1)
    print(f"API 키: {key[:7]}...{key[-4:]} (마스킹됨)")
    llm_kwargs["seed"] = 42

llm = LLM(**llm_kwargs)

print("연결 시도 중...\n")
response = llm.call("안녕? 한 문장으로만 대답해줘.")
print("응답:", response)

# JSON 출력 능력도 미리 점검 (본 실험의 Task 3 출력 형식과 동일한 요구)
print("\nJSON 형식 테스트 중...")
json_test = llm.call(
    '다음 형식의 JSON만 출력해. 다른 텍스트 금지: '
    '{"ip": "8.8.8.8", "risk_score": 10, "label": "정상", "confidence": "high"}'
)
print("응답:", json_test)