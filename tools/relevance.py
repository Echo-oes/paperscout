"""工具三：相关性打分与离题过滤（本地工具）。

基于关键词覆盖度的可解释打分，输入校验完备，返回每个条目的分数与理由。
"""
from __future__ import annotations

import re
from typing import Any

from helloagents.tool import Tool

STOP = {"the", "a", "an", "of", "in", "on", "for", "and", "or", "to", "with",
        "via", "from", "by", "is", "are", "be", "as", "at", "into", "study", "paper"}


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP}


def score_papers(papers: list[dict], keywords: list[str], topic: str,
                 threshold: float = 0.10) -> dict:
    """返回过滤后的论文（含 relevance/理由）与被剔除条目。"""
    kw_tokens: set[str] = set()
    for kw in keywords:
        kw_tokens |= _tokens(kw)
    kw_tokens |= _tokens(topic)
    if not kw_tokens:
        kw_tokens = {"agent", "language", "model"}

    kept, dropped = [], []
    for p in papers:
        text = p.get("title", "") + " " + (p.get("abstract") or "")[:1200]
        toks = _tokens(text)
        hit = kw_tokens & toks
        score = len(hit) / max(1, len(kw_tokens))
        # 标题命中给予额外权重
        title_hit = kw_tokens & _tokens(p.get("title", ""))
        score += 0.05 * len(title_hit)
        score = round(min(score, 1.0), 3)
        item = dict(p)
        item["relevance"] = score
        item["relevance_reason"] = f"命中关键词 {len(hit)} 个：{', '.join(sorted(hit)[:8]) or '无'}"
        if score >= threshold:
            kept.append(item)
        else:
            dropped.append({"id": p.get("id"), "title": p.get("title"),
                            "relevance": score, "reason": "相关性低于阈值，判定为离题"})
    kept.sort(key=lambda x: x.get("relevance", 0), reverse=True)
    return {"kept": kept, "dropped": dropped,
            "stats": {"input": len(papers), "kept": len(kept), "dropped": len(dropped),
                      "threshold": threshold}}


class RelevanceTool(Tool):
    def __init__(self, threshold: float = 0.10):
        self.threshold = threshold
        super().__init__(
            name="relevance_score",
            description="对检索结果按关键词覆盖度打分，剔除离题条目，返回保留/剔除清单与统计。",
            parameters={
                "type": "object",
                "properties": {
                    "papers": {"type": "array", "description": "检索到的论文列表"},
                    "keywords": {"type": "array", "description": "检索关键词列表"},
                    "topic": {"type": "string", "description": "原始调研主题"},
                },
                "required": ["papers", "keywords", "topic"],
            },
        )

    def execute(self, arguments: dict) -> Any:
        kws = arguments["keywords"]
        if any(isinstance(k, dict) for k in kws):
            kws = [k.get("en", "") for k in kws if isinstance(k, dict)]
        return score_papers(arguments["papers"], kws, arguments["topic"], self.threshold)
