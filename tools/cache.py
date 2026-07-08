"""
IP별 도구 원본 응답 캐시.

SAS와 MAS가 같은 IP에 대해 서로 다른 시점에 도구를 호출하면
실시간 API 값(예: RDAP 등록정보, GeoIP 위치)이 바뀌어 있을 수 있다.
이 캐시는 IP당 최초 1회만 실제 API를 호출하고, 이후에는 캐시된 값을
재사용하게 해서 "입력 데이터가 완전히 동일한 상태"에서 SAS vs MAS를
비교할 수 있게 한다.

주의: 파일럿(40개) 규모에서는 매 호출마다 전체 JSON을 읽고 쓰는 방식으로
충분하다. 1,000개 본 실험으로 넘어갈 때는 속도 저하가 있을 수 있으니
sqlite로 교체하는 것을 권장한다.
"""

import json
import os
from pathlib import Path

CACHE_FILE = Path(os.getenv("TOOL_CACHE_PATH", "data/raw_tool_cache.json"))
CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)


def _load_cache() -> dict:
    if CACHE_FILE.exists():
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}
    return {}


def _save_cache(cache: dict) -> None:
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def get_cached(tool_name: str, ip: str):
    cache = _load_cache()
    return cache.get(tool_name, {}).get(ip)


def set_cached(tool_name: str, ip: str, data: dict) -> None:
    cache = _load_cache()
    cache.setdefault(tool_name, {})[ip] = data
    _save_cache(cache)
