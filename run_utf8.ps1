# 사용법: .\run_utf8.ps1 dry_run.py
#        .\run_utf8.ps1 run_pilot.py
#
# crewAI가 콘솔에 이모지를 출력할 때 Windows 한국어 환경(cp949)에서
# 깨지는 문제를 막기 위해, PYTHONUTF8=1을 설정한 상태로 파이썬을 실행한다.

$env:PYTHONUTF8 = "1"
python @args