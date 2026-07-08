# IP 위협 분류 실험: SAS vs MAS (파일럿 40개)

## 폴더 구조

```
ip_experiment/
├── requirements.txt
├── .env.example
├── smoke_test.py          # 1단계: 도구 3개만 단독 검증
├── run_pilot.py           # 2단계: SAS/MAS 파일럿 실행
├── tools/
│   ├── cache.py           # IP별 raw 응답 캐시 (SAS/MAS 공유)
│   ├── rdap_tool.py       # ① RDAP/WHOIS
│   ├── ptr_tool.py        # ② Reverse DNS PTR
│   └── geoip_tool.py      # ③ GeoIP/ConnectionType
├── crews/
│   ├── sas_crew.py        # 단일 에이전트, Task 3개
│   └── mas_crew.py        # 에이전트 3개, Task 1개씩
└── data/
    ├── pilot_ip_list_40.csv   # 여기에 파일럿 IP 40개 파일을 넣을 것
    └── outputs/               # 실행 결과가 저장되는 곳
```

## VSCode 세팅 순서

```bash
# 1. 가상환경 생성 및 활성화
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 2. 패키지 설치
pip install -r requirements.txt

# 3. 환경변수 파일 준비
cp .env.example .env
# .env 파일 열어서 LLM_MODEL / LLM_BASE_URL을 실제 사용 환경에 맞게 수정

# 4. 파일럿 IP 리스트를 data/ 폴더에 위치
#    (이전에 만든 pilot_ip_list_40.csv를 data/ 아래로 복사)
```

## 실행 순서 (반드시 이 순서로)

### 1단계 — 도구 3개만 먼저 검증

```bash
python smoke_test.py
```

RDAP/PTR/GeoIP 각각에서 에러 없이 값이 나오는지 확인. 이 단계를 건너뛰고
바로 crewAI를 돌리면, 문제가 생겼을 때 "도구 코드 문제"인지 "LLM/프롬프트
문제"인지 구분이 안 돼서 디버깅이 훨씬 오래 걸립니다.

에러가 난다면:
- `ConnectionError` / `Timeout` → 방화벽/네트워크에서 rdap.org, ip-api.com이
  막혀 있는지 확인
- PTR이 항상 `ptr_exists: False`만 나온다면 → 회사/학교 네트워크의 DNS가
  역방향 조회를 막고 있을 수 있음 (개인 네트워크에서 재시도)

### 2단계 — LLM 서버 확인 (로컬 모델 사용 시)

Ollama를 쓰신다면 별도 터미널에서:

```bash
ollama serve
ollama run llama3.1:8b   # 처음 한 번은 모델 다운로드
```

`.env`의 `LLM_MODEL`, `LLM_BASE_URL`이 이 서버와 일치하는지 확인.

### 3단계 — 파일럿 실행

```bash
python run_pilot.py
```

SAS 40개 → MAS 40개 순서로 순차 실행됩니다 (동시 실행 아님 — 런타임 비교가
목적이라 병렬 실행하면 지표가 왜곡됩니다). 10개마다 중간 저장되므로 중간에
멈춰도 `data/outputs/agent_output_sas.csv`를 열어 어디까지 됐는지 확인 가능.

## 결과 확인

- `data/outputs/agent_output_sas.csv`
- `data/outputs/agent_output_mas.csv`

각 파일에 `ip, raw_output, runtime_sec, total_tokens, prompt_tokens,
completion_tokens, error` 컬럼이 있습니다. 이후 `ground_truth.csv`와 IP
기준으로 조인해서 Accuracy/F1/Recall을 계산하면 됩니다.

## 알아두실 점 (제가 직접 실행해보지 못한 부분)

- 이 코드는 crewAI 최신 문서 기준으로 작성했지만, 실제 설치된 crewAI 버전에
  따라 `LLM` 클래스 인자명, `CrewOutput.token_usage`의 정확한 속성명이 조금
  다를 수 있습니다. `run_pilot.py`에서 에러가 나면 `print(dir(output))`으로
  실제 속성을 확인해서 맞춰주세요.
- RDAP 응답에서 `org_name`을 vCard에서 파싱하는 부분은 RIR(ARIN/RIPE 등)마다
  응답 구조가 조금씩 달라서, 특정 IP에서는 `None`이 나올 수 있습니다.
  `smoke_test.py` 결과를 보고 실제 JSON 구조를 한 번 눈으로 확인하시는 걸
  권장합니다.
- 저의 실행 환경은 rdap.org / ip-api.com에 대한 아웃바운드 네트워크가 막혀
  있어 실제 API 응답으로 검증하지 못했습니다. 로컬에서 `smoke_test.py`를
  가장 먼저 돌려서 확인해주세요.
