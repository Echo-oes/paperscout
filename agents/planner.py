"""Planner 智能体：主题解析与检索策略规划（功能 F1）。

职责：把自然语言调研主题转成 3-5 组中英文检索关键词，并说明生成理由。
"""
from __future__ import annotations

from helloagents.agent import BaseAgent
from helloagents.message import MessageBus
from helloagents.logger import EventLogger
from helloagents.llm import LLMClient


class PlannerAgent(BaseAgent):
    def __init__(self, llm: LLMClient, bus: MessageBus, logger: EventLogger):
        super().__init__("Planner", "主题解析：生成中英文检索关键词并说明理由",
                         llm, None, bus, logger)  # type: ignore[arg-type]

    def system_prompt(self) -> str:
        return ("你是 PaperScout 的 Planner。职责是把用户的调研主题拆成可执行的检索计划："
                "生成 3-5 组中英文关键词，每组给出理由，覆盖核心概念与常见同义表述。")

    def run(self, task: str, **kwargs: Any) -> list[dict]:  # type: ignore[override]
        self.logger.log("PLAN_START", f"Planner 收到主题：{task[:120]}")
        keywords = self.llm.generate_keywords(task)
        self.logger.log("PLAN_DONE", f"Planner 生成 {len(keywords)} 组关键词", keywords)
        self.bus.send("Planner", "Searcher", {"topic": task, "keywords": keywords}, kind="task")
        return keywords
