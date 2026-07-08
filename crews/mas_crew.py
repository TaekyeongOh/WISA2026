"""
MAS (Multi-Agent System)
수집/가공/판단을 각각 다른 에이전트가 맡는다.
Task 설명 텍스트는 SAS와 완전히 동일하게 유지하고 [역할: ...] 태그만 뺐다
(통제변인: 에이전트 수만 다르게).
도구는 수집 에이전트에만 부여한다 (가공/판단 에이전트는 tools=[]).
"""

from crewai import Agent, Task, Crew, Process

from tools.rdap_tool import RDAPLookupTool
from tools.ptr_tool import PTRLookupTool
from tools.geoip_tool import GeoIPLookupTool


def build_mas_crew(llm) -> Crew:
    collector = Agent(
        role="정보 수집 에이전트",
        goal="IP 주소에 대한 정보를 도구를 사용해 수집한다",
        backstory="사이버보안 분석 경험이 있는 IP 평판 분석가.",
        tools=[RDAPLookupTool(), PTRLookupTool(), GeoIPLookupTool()],
        llm=llm,
        verbose=True,
    )
    processor = Agent(
        role="데이터 가공 에이전트",
        goal="수집된 raw 데이터를 고정 스키마로 구조화한다",
        backstory="사이버보안 분석 경험이 있는 IP 평판 분석가.",
        tools=[],
        llm=llm,
        verbose=True,
    )
    judge = Agent(
        role="위험도 판단 에이전트",
        goal="구조화된 데이터를 바탕으로 위험도를 평가하고 정상/악성으로 분류한다",
        backstory="사이버보안 분석 경험이 있는 IP 평판 분석가.",
        tools=[],
        llm=llm,
        verbose=True,
    )

    task1 = Task(
        description=(
            "다음 IP 주소에 대한 정보를 도구 3개"
            "(RDAP Lookup, Reverse DNS PTR Lookup, GeoIP ConnectionType Lookup)를 "
            "모두 사용하여 수집하라: {ip}\n"
            "각 도구의 원본 응답을 그대로 취합해서 보고하라. 이 단계에서 도구를 "
            "사용하지 않고 지식만으로 답하지 말 것."
        ),
        expected_output="RDAP, PTR, GeoIP 각 도구의 raw 응답을 포함한 JSON",
        agent=collector,
    )

    task2 = Task(
        description=(
            "이전 단계에서 수집된 raw 정보를 다음 고정 스키마로 구조화하라. "
            "이 단계에서는 도구를 사용하지 말고 이전 단계 결과만 활용하라.\n"
            "스키마: {{asn_or_handle, org_name, country, cidr_range, ptr_exists, "
            "ptr_hostname, hosting, proxy, mobile}}"
        ),
        expected_output="위 스키마를 따르는 구조화된 JSON 하나",
        agent=processor,
        context=[task1],
    )

    task3 = Task(
        description=(
            "구조화된 데이터를 바탕으로 0~100 사이의 위험도 점수를 산정하고, "
            "정상 또는 악성으로 분류하라. 이 단계에서는 도구를 사용하지 말라.\n"
            '출력 형식(JSON만): {{"ip": "{ip}", "risk_score": 0-100, '
            '"label": "정상 또는 악성", "confidence": "high, medium 또는 low"}}'
        ),
        expected_output=(
            '{"ip": ..., "risk_score": ..., "label": ..., "confidence": ...} '
            "형태의 JSON 하나. 다른 텍스트는 포함하지 말 것."
        ),
        agent=judge,
        context=[task2],
    )

    return Crew(
        agents=[collector, processor, judge],
        tasks=[task1, task2, task3],
        process=Process.sequential,
        verbose=True,
        max_rpm=12,
    )
