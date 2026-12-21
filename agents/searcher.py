"""Searcher 智能体：ReAct 循环驱动的真实检索执行（功能 F2）。

- 采用 ReAct 范式：Thought -> Action -> Observation，最大迭代次数保护（<=8）。
- 依次调用 arxiv_search / semantic_scholar_search / relevance_score 工具。
- 检索结果通过消息总线传给 Writer，并记录完整 T-A-O 链路。
"""
from __future__ import annotations

import json
from typing import Any

from helloagents.agent import ReActAgent
from helloagents.llm import LLMClient
from helloagents.message import MessageBus
from helloagents.logger import EventLogger
from helloagents.tool import ToolRegistry
from config import MAX_ITERATIONS, MAX_RESULTS, RELEVANCE_THRESHOLD


class SearcherAgent(ReActAgent):
    def __init__(self, llm: LLMClient, tools: ToolRegistry,
                 bus: MessageBus, logger: EventLogger, max_iterations: int = MAX_ITERATIONS):
        super().__init__("Searcher", "按检索计划调用真实 API 获取论文并做相关性过滤",
                         llm, tools, bus, logger, max_iterations=max_iterations)

    def system_prompt(self) -> str:
        return ("你是 PaperScout 的 Searcher。职责：基于关键词调用检索工具获取真实论文，"
                "再用相关性工具剔除离题条目。必须用真实工具调用，不得凭记忆编造论文。")

    def _decide(self, task: str, history: list[str], context: dict) -> dict:
        """在线时由 LLM 决策；离线时用确定性策略，保证 T-A-O 链路完整且真实调用工具。"""
        if self.llm.online:
            try:
                return super()._decide(task, history, context)
            except Exception as exc:  # noqa: BLE001 - 在线决策失败则降级到确定性策略
                self.logger.log("REACT_FALLBACK", f"LLM 决策失败，改用确定性策略：{exc}")

        keywords = context.get("keywords", [])
        queries = [k.get("en", "") for k in keywords if isinstance(k, dict) and k.get("en")]
        if not queries:
            queries = [task]
        has_search = any(h.startswith("Action ") and "arxiv_search" in h for h in history)
        has_s2 = any(h.startswith("Action ") and "semantic_scholar_search" in h for h in history)
        has_score = any(h.startswith("Action ") and "relevance_score" in h for h in history)

        if not has_search:
            return {"thought": f"先用首选关键词「{queries[0]}」调用 arXiv 真实检索，建立候选文献池。",
                    "action": "arxiv_search",
                    "args": {"query": queries[0], "max_results": MAX_RESULTS}}
        if not has_s2 and len(queries) > 1:
            return {"thought": "单一数据源召回有限，改用第二组关键词调用 Semantic Scholar 补充候选。",
                    "action": "semantic_scholar_search",
                    "args": {"query": queries[1], "max_results": MAX_RESULTS}}
        if not has_score:
            return {"thought": "已获得候选文献，调用相关性打分工具剔除离题条目并保留可解释理由。",
                    "action": "relevance_score",
                    "args": {"papers": context.get("papers", []),
                             "keywords": queries, "topic": context.get("topic", task)}}
        return {"thought": "检索、补充与过滤均已完成，证据充分，结束 ReAct 循环。",
                "action": "finish", "args": {"answer": "检索完成"}}

    def run(self, task: str, **kwargs: Any) -> dict:
        """覆盖以在每轮 Observation 后把检索结果累积进 context（供下一步工具使用）。"""
        keywords = kwargs.get("keywords", [])
        context = dict(kwargs)
        context["papers"] = []
        context["topic"] = task

        history: list[str] = []
        final_answer: Any = None
        steps = 0
        for step in range(1, self.max_iterations + 1):
            steps = step
            try:
                decision = self._decide(task, history, context)
            except Exception as exc:  # noqa: BLE001
                self.logger.log("REACT_ERROR", f"{self.name} 决策失败：{exc}")
                break
            thought = str(decision.get("thought", ""))[:400]
            action = str(decision.get("action", ""))
            self.logger.thought(self.name, f"步骤{step}: {thought}")
            history.append(f"Thought {step}: {thought}")
            if action == "finish" or not action:
                final_answer = decision.get("args", {}).get("answer", thought)
                self.logger.log("FINAL_ANSWER", f"{self.name} 完成", final_answer)
                break

            args = decision.get("args", {}) or {}
            if not isinstance(args, dict):
                args = {}
            if action == "relevance_score":
                args["papers"] = context["papers"]
            self.logger.action(self.name, action, {k: v for k, v in args.items()
                                                   if k != "papers"} | {"papers": f"<{len(args.get('papers', []))} 条>"})
            result = self.tools.call(action, args)
            observation = result.data if result.success else {"error": result.error}
            # 透明标注：数据来自本地真实缓存（API 限流回退）还是本次实时调用
            if result.success and action in ("arxiv_search", "semantic_scholar_search"):
                cached_n = sum(1 for p in (result.data or []) if isinstance(p, dict) and p.get("_cache_hit"))
                if cached_n:
                    self.logger.log("CACHE_FALLBACK",
                                    f"{action} 遇到 API 限流，回退到 {cached_n} 篇历史真实检索结果（非本次实时调用）")
            self.logger.observation(self.name, action, observation)
            history.append(f"Action {step}: {action}")
            history.append(f"Observation {step}: {json.dumps(observation, ensure_ascii=False, default=str)[:1000]}")

            if result.success:
                if action in ("arxiv_search", "semantic_scholar_search"):
                    context["papers"].extend(result.data or [])
                    context["search_count"] = context.get("search_count", 0) + 1
                elif action == "relevance_score":
                    context["filtered"] = result.data
            else:
                self.logger.log("TOOL_ERROR", f"{action} 返回错误（不伪造数据）", result.error)

        if final_answer is None:
            self.logger.log("MAX_ITERATIONS", f"达到最大迭代 {self.max_iterations} 次，安全终止")
            final_answer = {"note": "达到最大迭代次数，已安全终止"}
        return {"answer": final_answer, "steps": steps, "history": history, **context}
