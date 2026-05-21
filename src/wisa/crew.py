import time
import psutil
import os
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

@CrewBase
class WisaCrew:
    """Task 1 — 단순 분류 (MAS)"""

    # agents_config = 'config/agents.yaml'
    # tasks_config  = 'config/tasks.yaml'

    # # ── Agents ──────────────────────────────
    # @agent
    # def orchestrator(self) -> Agent:
    #     return Agent(
    #         config=self.agents_config['orchestrator'],
    #         verbose=True
    #     )

    # @agent
    # def query_agent(self) -> Agent:
    #     return Agent(
    #         config=self.agents_config['query_agent'],
    #         verbose=True
    #     )

    # @agent
    # def classifier(self) -> Agent:
    #     return Agent(
    #         config=self.agents_config['classifier'],
    #         verbose=True
    #     )

    # @agent
    # def output_agent(self) -> Agent:
    #     return Agent(
    #         config=self.agents_config['output_agent'],
    #         verbose=True
    #     )

    # # ── Tasks ───────────────────────────────
    # @task
    # def parse_task(self) -> Task:
    #     return Task(config=self.tasks_config['parse_task'])

    # @task
    # def classify_task(self) -> Task:
    #     return Task(config=self.tasks_config['classify_task'])

    # @task
    # def output_task(self) -> Task:
    #     return Task(config=self.tasks_config['output_task'])

    # # ── Crew ────────────────────────────────
    # @crew
    # def crew(self) -> Crew:
    #     return Crew(
    #         agents=self.agents,
    #         tasks=self.tasks,
    #         process=Process.sequential,
    #         verbose=True
    #     )

    """Task 1 — 단순 분류 (SAS)"""

    agents_config = 'config/agents.yaml'
    tasks_config  = 'config/tasks.yaml'

    @agent
    def security_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config['security_analyst'],
            verbose=True
        )

    @task
    def single_task(self) -> Task:
        return Task(config=self.tasks_config['single_task'])

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True
        )