"""工具四：Markdown 报告写出（本地工具）。

输出"领域概况 / 代表工作 / 趋势小结"三节，引用真实且可跳转的链接。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from helloagents.tool import Tool
from config import REPORT_DIR


def build_markdown(topic: str, keywords: list[dict], papers: list[dict],
                   narrative: dict, offline: bool = False) -> str:
    lines = [
        f"# PaperScout 调研报告：{topic}",
        "",
        f"> 生成时间：{__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ",
        f"> 数据来源：arXiv / Semantic Scholar 真实 API  ",
        f"> 生成模式：{'离线降级（规则引擎）' if offline else '在线大模型'}",
        "",
        "## 检索关键词",
        "",
    ]
    for i, kw in enumerate(keywords, 1):
        lines.append(f"{i}. **{kw.get('zh', '')}** / `{kw.get('en', '')}` — {kw.get('reason', '')}")
    lines += ["", "## 一、领域概况", "", narrative.get("overview", "（暂无足够文献生成概况）"), "",
              "## 二、代表工作", ""]
    if not papers:
        lines.append("未检索到与主题相关的可靠文献，本节留空以避免编造。")
    for i, p in enumerate(papers, 1):
        lines += [
            f"### {i}. {p.get('title', '')}",
            "",
            f"- **作者**：{', '.join(p.get('authors', [])[:6]) or '未知'}",
            f"- **年份**：{p.get('year', '')}　**来源**：{p.get('source', '')}　**相关性**：{p.get('relevance', '')}",
            f"- **链接**：<{p.get('url', '')}>",
            f"- **中文摘要**：{p.get('summary_zh', '')}",
            "",
        ]
    lines += ["## 三、趋势小结", "", narrative.get("trends", "（暂无足够文献生成趋势小结）"), "",
              "---", "", "*本报告由 PaperScout 多智能体系统生成；所有引用均来自真实 API 返回结果。*"]
    return "\n".join(lines)


class ReportWriteTool(Tool):
    def __init__(self):
        super().__init__(
            name="report_write",
            description="将调研结果写成 Markdown 报告并落盘，返回文件路径。",
            parameters={
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "keywords": {"type": "array"},
                    "papers": {"type": "array"},
                    "narrative": {"type": "object"},
                    "output_path": {"type": "string"},
                    "offline": {"type": "boolean"},
                },
                "required": ["topic", "keywords", "papers", "narrative", "output_path"],
            },
        )

    def execute(self, arguments: dict) -> Any:
        md = build_markdown(arguments["topic"], arguments["keywords"], arguments["papers"],
                            arguments["narrative"], arguments.get("offline", False))
        path = Path(arguments["output_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(md, encoding="utf-8")
        return {"path": str(path), "chars": len(md), "citations": len(arguments["papers"])}


def make_report_path(session_id: str) -> str:
    return str(REPORT_DIR / f"{session_id}.md")
