"""
도구 3개(RDAP / PTR / GeoIP)가 정상 동작하는지,
그리고 공유 캐시(data/raw_tool_cache.json)가 실제로 히트하는지 확인한다.

2차 실험(GPT API)에서는 1차 실험 때 저장된 캐시를 그대로 재사용해야
"입력 데이터가 완전히 동일한 상태"에서 모델만 바뀐 비교가 성립하므로,
파일럿 IP가 이미 캐시에 들어있는지도 함께 점검한다.

사용법:
    python smoke_test.py
"""

import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import time
import pandas as pd

from tools.rdap_tool import RDAPLookupTool
from tools.ptr_tool import PTRLookupTool
from tools.geoip_tool import GeoIPLookupTool
from tools.cache import get_cached

TEST_IPS = ["8.8.8.8", "1.1.1.1"]
PILOT_CSV = "data/pilot_ip_list_40.csv"

# 도구 이름은 tools/cache.py에 저장될 때 쓰이는 키와 맞춰야 한다.
# (각 tool의 _run 안에서 set_cached(...)에 넘기는 이름을 확인해서 다르면 수정)
CACHE_KEYS = ["rdap", "ptr", "geoip"]


def check_tools():
    """도구 3개 단독 동작 + 두 번째 호출이 캐시로 빨라지는지 확인."""
    rdap, ptr, geoip = RDAPLookupTool(), PTRLookupTool(), GeoIPLookupTool()

    for ip in TEST_IPS:
        print(f"\n=== {ip} ===")
        for name, tool in [("RDAP ", rdap), ("PTR  ", ptr), ("GeoIP", geoip)]:
            t0 = time.perf_counter()
            first = tool._run(ip)
            t1 = time.perf_counter() - t0

            t0 = time.perf_counter()
            tool._run(ip)  # 두 번째 호출 -> 캐시 히트여야 함
            t2 = time.perf_counter() - t0

            hit = "캐시 OK" if t2 < t1 * 0.5 or t2 < 0.01 else "캐시 의심(두 번째 호출도 느림)"
            print(f"{name}: {str(first)[:80]}...  [1차 {t1:.2f}s / 2차 {t2:.3f}s -> {hit}]")


def check_pilot_cache_coverage():
    """파일럿 40개 IP가 캐시에 이미 들어있는지 점검 (2차 실험 전 필수 확인)."""
    try:
        ip_list = pd.read_csv(PILOT_CSV)["ip"].tolist()
    except FileNotFoundError:
        print(f"\n{PILOT_CSV} 없음 — 파일럿 캐시 커버리지 점검 생략")
        return

    print(f"\n=== 파일럿 {len(ip_list)}개 IP 캐시 커버리지 ===")
    for key in CACHE_KEYS:
        missing = [ip for ip in ip_list if get_cached(key, ip) is None]
        if missing:
            print(f"[{key}] 캐시 누락 {len(missing)}개: {missing[:5]}"
                  + (" ..." if len(missing) > 5 else ""))
        else:
            print(f"[{key}] 40/40 전부 캐시됨 — 1차 실험과 동일한 입력 보장")

    print("\n누락이 있다면: 실행 시 해당 IP만 실제 API를 새로 호출하게 되어")
    print("1차(Ollama) 실험과 도구 응답이 달라질 수 있음. 해석 시 참고할 것.")


if __name__ == "__main__":
    check_tools()
    check_pilot_cache_coverage()