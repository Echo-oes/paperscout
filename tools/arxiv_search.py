"""工具一：arXiv 真实检索（export.arxiv.org/api/query）。

- 输入校验由 Tool 基类完成；本工具只负责真实 API 调用与结构化返回。
- 异常不在此吞掉，统一由 Tool.run 转成 ToolResult。
- 仅使用标准库 urllib + xml.etree，干净环境无需额外依赖。
- 稳健性：真实检索结果落盘缓存；遇到 arXiv 限流(HTTP 429)时回退到
  此前真实抓取过的数据并标注来源，绝不在缓存缺失时编造论文。
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from config import MEMORY_DIR, SIMULATE_TIMEOUT
from helloagents.tool import Tool

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
UA = "PaperScout/1.0 (multi-agent literature research; educational use)"
CACHE_FILE = MEMORY_DIR / "arxiv_cache.json"


def _text(node: ET.Element | None) -> str:
    return "".join(node.itertext()).strip() if node is not None else ""


# ---- 真实检索结果缓存（只存 API 真实返回过的数据）----
def _cache_read() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - 缓存损坏不应影响主流程
        return {}


def _cache_key(query: str) -> str:
    return " ".join(sorted(set(re.findall(r"[a-z0-9]+", query.lower()))))


def _cache_put(query: str, papers: list[dict]) -> None:
    if not papers:
        return
    cache = _cache_read()
    cache[_cache_key(query)] = {"papers": papers, "ts": time.time()}
    try:
        CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _cache_fallback(query: str, max_results: int) -> list[dict] | None:
    """限流时回退：按词项 Jaccard 相似度找最相近的真实缓存，低相似度则不返回。"""
    cache = _cache_read()
    if not cache:
        return None
    q_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    best_key, best = None, 0.0
    for key, entry in cache.items():
        k_terms = set(key.split())
        union = q_terms | k_terms
        score = len(q_terms & k_terms) / len(union) if union else 0.0
        if score > best:
            best_key, best = key, score
    if not best_key or best < 0.15:
        return None
    papers = [dict(p) for p in cache[best_key].get("papers", [])[:max_results]]
    for p in papers:
        p["_cache_hit"] = True  # 透明标注：来自本地真实缓存，非本次实时调用
    return papers or None


def search_arxiv(query: str, max_results: int = 8, retries: int = 2) -> list[dict]:
    """调用 arXiv Atom API，返回论文字典列表。失败时先回退真实缓存，再抛异常。"""
    if SIMULATE_TIMEOUT:
        # 故障演示：模拟接口超时，交由 Tool.run 结构化返回（不伪造数据、不崩溃）
        raise TimeoutError("【故障演示】已开启 PAPERSCOUT_SIMULATE_TIMEOUT=1，模拟 arXiv 接口超时")
    stop = {"for", "the", "and", "with", "of", "in", "on", "to", "a", "an", "via", "from"}
    terms = [t for t in re.split(r"\s+", query.strip())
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
    rate_limited = False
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
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code == 429:
                    rate_limited = True  # 全局限流，换查询词无意义，立即停止
                    break
                if attempt < retries:
                    time.sleep(2 * (attempt + 1))
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < retries:
                    time.sleep(2 * (attempt + 1))
        if rate_limited:
            break
        if xml is None:
            continue
        root = ET.fromstring(xml)
        if root.findall("a:entry", NS):
            break  # 命中即停止回退
        xml = None
    if xml is None:
        cached = _cache_fallback(query, max_results)
        if cached:
            return cached
        reason = "arXiv API 限流(HTTP 429)" if rate_limited else f"arXiv API 不可用({last_exc})"
        raise RuntimeError(f"{reason}，且本地无对应真实缓存。请稍后重试或检查网络。")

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
    _cache_put(query, papers)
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
