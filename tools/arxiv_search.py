"""工具一：arXiv 真实检索（export.arxiv.org/api/query）。

- 输入校验由 Tool 基类完成；本工具只负责真实 API 调用与结构化返回。
- 异常不在此吞掉，统一由 Tool.run 转成 ToolResult。
- 仅使用标准库 urllib + xml.etree，干净环境无需额外依赖。
"""
from __future__ import annotations

import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

from helloagents.tool import Tool

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
UA = "PaperScout/1.0 (multi-agent literature research; educational use)"


def _text(node: ET.Element | None) -> str:
    return "".join(node.itertext()).strip() if node is not None else ""


def search_arxiv(query: str, max_results: int = 8, retries: int = 2) -> list[dict]:
    """调用 arXiv Atom API，返回论文字典列表。失败时抛异常交给上层结构化处理。"""
    import re as _re
    stop = {"for", "the", "and", "with", "of", "in", "on", "to", "a", "an", "via", "from"}
    terms = [t for t in _re.split(r"\s+", query.strip())
             if len(t) > 2 and t.lower() not in stop]
    if not terms:
        terms = ["agent"]
    # 渐进回退：词项过多 AND 召回过低，逐次减少词项重试
    if len(terms) >= 5:
        query_variants = [terms[:6], terms[:4], terms[:2]]
    elif len(terms) >= 3:
        query_variants = [terms, terms[:2]]
    else:
        query_variants = [terms]
    xml = None
    last_exc: Exception | None = None
    for variant in query_variants:
        search_query = " AND ".join(f"all:{t}" for t in variant)
        params = {
            "search_query": search_query, "start": 0, "max_results": max_results,
            "sortBy": "relevance", "sortOrder": "descending",
        }
        url = ARXIV_API + "?" + urllib.parse.urlencode(params)
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    xml = resp.read()
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < retries:
                    time.sleep(2 * (attempt + 1))
        if xml is None:
            continue
        root = ET.fromstring(xml)
        if root.findall("a:entry", NS):
            break  # 命中即停止回退
        xml = None
    if xml is None:
        raise RuntimeError(f"arXiv API 请求失败或无结果：{last_exc}")

    root = ET.fromstring(xml)
    papers: list[dict] = []
    for entry in root.findall("a:entry", NS):
        title = _text(entry.find("a:title", NS)).replace("\n", " ")
        if not title:
            continue
        link = ""
        for ln in entry.findall("a:link", NS):
            if ln.get("rel") == "alternate":
                link = ln.get("href", "")
                break
        if not link:
            id_node = entry.find("a:id", NS)
            link = _text(id_node)
        papers.append({
            "id": link.rsplit("/abs/", 1)[-1] or link,
            "source": "arxiv",
            "title": " ".join(title.split()),
            "authors": [_text(a.find("a:name", NS)) for a in entry.findall("a:author", NS)],
            "year": _text(entry.find("a:published", NS))[:4],
            "abstract": " ".join(_text(entry.find("a:summary", NS)).split()),
            "url": link,
            "raw_xml": ET.tostring(entry, encoding="unicode")[:1500],  # 证据：API 原始响应片段
        })
    return papers


class ArxivSearchTool(Tool):
    def __init__(self):
        super().__init__(
            name="arxiv_search",
            description="调用 arXiv 官方 API 检索真实论文，返回标题/作者/年份/摘要/原文链接及原始响应片段。",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "英文检索式"},
                    "max_results": {"type": "integer", "minimum": 1, "maximum": 20,
                                    "description": "最多返回条数"},
                },
                "required": ["query"],
            },
        )

    def execute(self, arguments: dict) -> Any:
        return search_arxiv(arguments["query"], arguments.get("max_results", 8))
