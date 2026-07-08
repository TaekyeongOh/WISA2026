"""
② Reverse DNS(PTR) Lookup
IP -> PTR 호스트네임 존재 여부/값 조회 (표준 라이브러리 socket 사용, 별도 API 아님)
"""

import socket
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from .cache import get_cached, set_cached


class PTRInput(BaseModel):
    ip: str = Field(..., description="조회할 IP 주소 (예: 8.8.8.8)")


class PTRLookupTool(BaseTool):
    name: str = "Reverse DNS PTR Lookup"
    description: str = (
        "IP 주소의 PTR(역방향 DNS) 레코드 존재 여부와 호스트네임을 조회한다. "
        "PTR이 없는 것도 유효한 정보다(가정용 회선/동적 IP는 흔히 PTR 없음)."
    )
    args_schema: type[BaseModel] = PTRInput

    def _run(self, ip: str) -> dict:
        cached = get_cached("ptr", ip)
        if cached is not None:
            return cached

        socket.setdefaulttimeout(3)
        try:
            hostname, _, _ = socket.gethostbyaddr(ip)
            result = {"ptr_exists": True, "ptr_hostname": hostname}
        except (socket.herror, socket.gaierror, socket.timeout):
            result = {"ptr_exists": False, "ptr_hostname": None}
        except Exception as e:
            result = {"ptr_exists": False, "ptr_hostname": None, "error": str(e)}

        set_cached("ptr", ip, result)
        return result
