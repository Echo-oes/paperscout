"""PaperScout 多智能体编排器：串联 Planner -> Searcher -> Writer，并管理会话与追问。"""
from __future__ import annotations

import re
import time
import uuid
from pathlib import Path
from typing import Any

from config import LOG_DIR, S2_API_KEY
from helloagents import LLMClient, MessageBus, EventLogger, SessionMemory, ToolRegistry
from tools import ArxivSearchTool, SemanticScholarTool, RelevanceTool, ReportWriteTool
from agents import PlannerAgent, SearcherAgent, WriterAgent


def validate_topic(topic: str) -> tuple[bool, str]:
    """输入校验（对应边界用例 T6/T7）：空/纯符号拒绝；超长截断但可继续。"""
    if topic is None or not str(topic).strip():
        return False, "主题为空，请输入有效的调研主题。"
    cleaned = str(topic).strip()
    if not re.search(r"[A-Za-z\u4e00-\u9fff]", cleaned):
        return False, "主题仅包含符号或数字，无法生成检索词，请重新输入。"
    if len(cleaned) > 2000:
        return True, f"主题超过 2000 字符（{len(cleaned)}），已自动截断前 2000 字符用于检索。"
    return True, "OK"


class PaperScout:
    def __init__(self, verbose: bool = True, session_id: str | None = None):
        self.session_id = session_id or ("sess-" + time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4])
        self.verbose = verbose
        self.llm = LLMClient()
        self.tools = ToolRegistry()
        self.tools.register(ArxivSearchTool())
        self.tools.register(SemanticScholarTool(api_key=S2_API_KEY))
        self.tools.register(RelevanceTool())
        self.tools.register(ReportWriteTool())
        self.logger = EventLogger(LOG_DIR / f"run_{self.session_id}.jsonl",
                                  self.session_id, verbose=verbose)
        self.bus = MessageBus(self.logger)
        self.planner = PlannerAgent(self.llm, self.bus, self.logger)
        self.searcher = SearcherAgent(self.llm, self.tools, self.bus, self.logger)
        self.writer = WriterAgent(self.llm, self.tools, self.bus, self.logger)
        self.session: SessionMemory | None = None
        self.logger.log("INIT", f"PaperScout 初始化完成，模式={'在线LLM' if self.llm.online else '离线降级'}，"
                                f"工具={self.tools.names()}")

    def research(self, topic: str) -> dict:
        ok, msg = validate_topic(topic)
        if not ok:
            self.logger.log("VALIDATION_FAIL", msg)
            return {"ok": False, "message": msg}
        self.logger.log("VALIDATION", msg)
        topic = str(topic).strip()[:2000]

        self.session = SessionMemory(self.session_id)
        self.session.set("topic", topic)
        self.logger.log("TASK_START", f"开始端到端调研：{topic[:120]}")

        # 1) 主题解析（F1）
        keywords = self.planner.run(topic)
        self.session.set("keywords", keywords)

        # 2) 检索执行（F2 + F3过滤）
        result = self.searcher.run(topic, keywords=keywords)
        papers = result.get("papers", [])
        filtered = result.get("filtered", {})
        self.session.set("search_count", result.get("search_count", 0))
        self.session.set("papers", papers)
        self.session.set("filtered", filtered)
        self.session.set("raw_search", {k: v for k, v in result.items()
                                        if k not in ("history", "answer")})

        kept = filtered.get("kept", papers)
        if not kept:
            self.logger.log("NO_EVIDENCE", "未找到相关文献，按学术诚信要求不编造论文")

        # 3) 报告生成（F4）
        report = self.writer.write_report(self.session)
        self.logger.log("TASK_END", "端到端调研完成",
                        {"report": report["path"], "citations": report["citations"],
                         "steps": result["steps"], "kept": len(kept)})
        return {"ok": True, "message": "调研完成", "session_id": self.session_id,
                "report_path": report["path"], "citations": report["citations"],
                "keywords": keywords, "papers": kept, "dropped": filtered.get("dropped", []),
                "react_steps": result["steps"], "online": self.llm.online,
                "search_count": result.get("search_count", 0)}

    def followup(self, question: str, session_id: str | None = None) -> str:
        """对话追问（F5）：复用本次会话记忆，不重复检索。"""
        if self.session is None:
            sid = session_id or self.session_id
            candidate = SessionMemory(sid)
            if not candidate.get("papers"):
                return "当前没有可复用的调研记忆，请先运行一次调研（--topic）。"
            self.session = candidate
        before = self.session.get("search_count", 0)
        answer = self.writer.followup(self.session, question)
        after = self.session.get("search_count", 0)
        self.logger.log("MEMORY_REUSE", f"追问检索次数变化 {before} -> {after}（应为0，表示未重复检索）")
        return answer

    def close(self) -> None:
        self.logger.close()
