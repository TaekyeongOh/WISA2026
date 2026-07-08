"""
① RDAP/WHOIS Lookup
IP -> ASN/소속기관/국가/CIDR/할당일 등 등록정보 조회 (rdap.org)
Rate limit: Cloudflare 기준 10 요청/10초 -> 호출마다 1.1초 대기
"""

import time
import requests
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from .cache import get_cached, set_cached


class RDAPInput(BaseModel):
    ip: str = Field(..., description="조회할 IP 주소 (예: 8.8.8.8)")


class RDAPLookupTool(BaseTool):
    name: str = "RDAP Lookup"
    description: str = (
        "IP 주소의 ASN, 소속 기관명, 등록 국가, CIDR 대역, 네트워크 상태를 조회한다. "
        "입력은 IP 주소 문자열 하나."
    )
    args_schema: type[BaseModel] = RDAPInput

    def _run(self, ip: str) -> dict:
        cached = get_cached("rdap", ip)
        if cached is not None:
            return cached

        result: dict
        try:
            resp = requests.get(f"https://rdap.org/ip/{ip}", timeout=5)
            time.sleep(1.1)

            if resp.status_code != 200:
                result = {"error": f"http_{resp.status_code}"}
            else:
                data = resp.json()

                org_name = None
                entities = data.get("entities", [])
                if entities:
                    vcard = entities[0].get("vcardArray", [])
                    if len(vcard) > 1:
                        for field in vcard[1]:
                            if field[0] == "fn":
                                org_name = field[3]
                                break

                result = {
                    "network_name": data.get("name"),
                    "handle": data.get("handle"),
                    "country": data.get("country"),
                    "start_address": data.get("startAddress"),
                    "end_address": data.get("endAddress"),
                    "org_name": org_name,
                    "status": data.get("status"),
                }
        except Exception as e:
            result = {"error": str(e)}

        set_cached("rdap", ip, result)
        return result
