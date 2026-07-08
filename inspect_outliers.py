"""
토큰 사용량이 유독 큰 IP들의 raw_tool_cache.json 내용을 직접 확인해서,
'도구 응답 자체가 큰 것'인지 '모델이 헤맨 것'인지 구분한다.

사용법:
    python inspect_outliers.py
"""

import json

OUTLIER_IPS = [
    "8.8.4.221",
    "64.6.65.77",
    "208.67.222.214",
    "185.228.169.100",
    "168.227.224.197",
]

with open("data/raw_tool_cache.json", "r", encoding="utf-8") as f:
    cache = json.load(f)

for ip in OUTLIER_IPS:
    print(f"\n{'=' * 60}\n{ip}\n{'=' * 60}")
    for tool_name in ("rdap", "ptr", "geoip"):
        entry = cache.get(tool_name, {}).get(ip)
        entry_str = json.dumps(entry, ensure_ascii=False)
        print(f"[{tool_name}] 응답 길이: {len(entry_str)}자")
        print(f"  {entry_str[:300]}")