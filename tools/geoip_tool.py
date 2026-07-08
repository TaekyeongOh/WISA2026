"""
③ GeoIP / Connection-Type Lookup
IP -> 국가/도시/ISP/호스팅·프록시·모바일 여부 조회 (ip-api.com)
Rate limit: 무료 단건 엔드포인트 45 요청/분 -> 호출마다 1.4초 대기
"""

import time
from typing import ClassVar

import requests
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from .cache import get_cached, set_cached


class GeoIPInput(BaseModel):
    ip: str = Field(..., description="조회할 IP 주소 (예: 8.8.8.8)")


class GeoIPLookupTool(BaseTool):
    name: str = "GeoIP ConnectionType Lookup"
    description: str = (
        "IP 주소의 국가/도시, ISP/소속기관, 호스팅(hosting)/프록시(proxy)/모바일(mobile) "
        "여부를 조회한다."
    )
    args_schema: type[BaseModel] = GeoIPInput

    FIELDS: ClassVar[str] = "status,message,country,city,isp,org,hosting,proxy,mobile,query"

    def _run(self, ip: str) -> dict:
        cached = get_cached("geoip", ip)
        if cached is not None:
            return cached

        try:
            url = f"http://ip-api.com/json/{ip}?fields={self.FIELDS}"
            resp = requests.get(url, timeout=5)
            time.sleep(1.4)

            data = resp.json()
            if data.get("status") != "success":
                result = {"error": data.get("message", "lookup_failed")}
            else:
                result = {
                    "country": data.get("country"),
                    "city": data.get("city"),
                    "isp": data.get("isp"),
                    "org": data.get("org"),
                    "hosting": data.get("hosting"),
                    "proxy": data.get("proxy"),
                    "mobile": data.get("mobile"),
                }
        except Exception as e:
            result = {"error": str(e)}

        set_cached("geoip", ip, result)
        return result