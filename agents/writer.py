"""Writer 智能体：摘要、报告生成与对话追问（功能 F3/F4/F5）。"""
from __future__ import annotations

from typing import Any

from helloagents.agent import BaseAgent
from helloagents.llm import LLMClient
from helloagents.message import MessageBus
from helloagents.logger import EventLogger
from helloagents.tool import ToolRegistry
from helloagents.memory import SessionMemory
from tools.report_writer import make_report_path


class WriterAgent(BaseAgent):
    def __init__(self, llm: LLMClient, tools: ToolRegistry,
                 bus: MessageBus, logger: EventLogger):
        super().__init__("Writer", "逐条中文摘要、生成结构化 Markdown 报告并负责追问",
                         llm, tools, bus, logger)

    def system_prompt(self) -> str:
        return ("你是 PaperScout 的 Writer。职责：为真实检索到的论文生成忠实于原文的中文摘要，"
                "并撰写含「领域概况/代表工作/趋势小结」三节的 Markdown 报告，引用须真实可跳转。")

    def _summarize_papers(self, papers: list[dict], topic: str) -> list[dict]:
        out = []
        for p in papers:
            text = p.get("abstract") or ""
            summary = self.llm.summarize_paper(p.get("title", ""), text[:900], topic)
            item = dict(p)
            item["summary_zh"] = summary
            out.append(item)
        self.logger.log("SUMMARIZE_DONE", f"Writer 完成 {len(out)} 条中文摘要")
        return out

    def write_report(self, session: SessionMemory) -> dict:
        topic = session.get("topic", "")
        keywords = session.get("keywords", [])
        papers = session.get("papers", [])
        filtered = session.get("filtered", {})
        kept = filtered.get("kept", papers)

        summarized = self._summarize_papers(kept, topic)
        session.set("papers", summarized)

        # 构造叙述输入（只基于已检索文献）
        overview_input = "；".join(
            f"[{i}] {p.get('title','')}（{p.get('year','')}）" for i, p in enumerate(summarized[:8], 1)
        )
        years = [p.get("year", "") for p in summarized if p.get("year", "").isdigit()]
        year_note = f"文献年份跨度 {min(years)}—{max(years)}" if years else "年份信息有限"
        trends_input = (f"基于 {len(summarized)} 篇真实文献，{year_note}。主要方向包括："
                        + "、".join(sorted({k.get("en", "") for k in keywords if isinstance(k, dict)})[:4])
                        + "。趋势结论仅归纳自上述检索结果。")

        narrative = self.llm.write_narrative(overview_input, trends_input)
        session.set("conclusions", [narrative.get("trends", "")])
        session.set("overview", narrative.get("overview", ""))

        result = self.tools.call("report_write", {
            "topic": topic, "keywords": keywords, "papers": summarized,
            "narrative": narrative,
            "output_path": make_report_path(session.session_id),
            "offline": not self.llm.online,
        })
        if not result.success:
            self.logger.log("REPORT_ERROR", "报告写出失败", result.error)
            raise RuntimeError(result.error)
        session.set("report_path", result.data["path"])
        self.bus.send("Writer", "User", {"report_path": result.data["path"],
                                         "citations": result.data["citations"]}, kind="result")
        self.logger.log("REPORT_DONE", f"报告已生成：{result.data['path']}")
        return result.data

    def followup(self, session: SessionMemory, question: str) -> str:
        context = session.context_for_followup()
        # 范围判定：把问题映射到已有论文标题/摘要/中文摘要的词项上
        import re
        from helloagents.llm import _to_english
        ctx = context.lower()
        en_tokens = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", question)}
        en_translated = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", _to_english(question))}
        zh_tokens = {w for w in re.findall(r"[\u4e00-\u9fff]{2,}", question)}
        # 中文以 bigram 匹配上下文（中文摘要里含"记忆""智能体"等词）
        zh_hits = 0
        for w in zh_tokens:
            for i in range(len(w) - 1):
                if w[i:i + 2] in ctx:
                    zh_hits += 1
        en_hits = sum(1 for t in (en_tokens | en_translated) if t in ctx)
        in_scope = (en_hits >= 1) or (zh_hits >= 1)
        answer = self.llm.answer_followup(question, context, in_scope)
        session.add_qa(question, answer)
        self.bus.send("User", "Writer", question, kind="question")
        self.bus.send("Writer", "User", answer, kind="answer")
        self.logger.log("FOLLOWUP", f"追问：{question[:80]}", {"in_scope": in_scope, "answer": answer[:300]})
        return answer
