"""工具二：Semantic Scholar 真实检索（api.semanticscholar.org）。

作为 arXiv 的补充数据源；限流/网络错误以异常形式上抛，由 Tool.run 结构化返回，
绝不伪造数据。当接口限流时，Searcher 会记录失败并继续用 arXiv 结果。
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from typing import Any

from helloagents.tool import Tool

S2_API = "https://api.semanticscholar.org/graph/v1/paper/search"
UA = "PaperScout/1.0 (multi-agent literature research; educational use)"
FIELDS = "title,authors,year,abstract,url,externalIds"


def search_semantic_scholar(query: str, max_results: int = 8,
                            retries: int = 2, api_key: str = "") -> list[dict]:
    params = {"query": query, "limit": max_results, "fields": FIELDS}
    url = S2_API + "?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if api_key:
        headers["x-api-key"] = api_key
    last_error = ""
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            papers = []
            for item in body.get("data", []):
                if not item.get("title"):
                    continue
                url_link = item.get("url") or ""
                if not url_link and item.get("externalIds", {}).get("ArXiv"):
                    url_link = "https://arxiv.org/abs/" + item["externalIds"]["ArXiv"]
                papers.append({
                    "id": (item.get("paperId") or url_link)[:40],
                    "source": "semantic_scholar",
                    "title": " ".join(item["title"].split()),
                    "authors": [a.get("name", "") for a in (item.get("authors") or [])],
                    "year": str(item.get("year") or ""),
                    "abstract": " ".join((item.get("abstract") or "").split()),
                    "url": url_link,
                    "raw_xml": json.dumps(item, ensure_ascii=False)[:1200],
                })
            return papers
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < retries:
                time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Semantic Scholar API 请求失败：{last_error}")


class SemanticScholarTool(Tool):
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        super().__init__(
            name="semantic_scholar_search",
            description="调用 Semantic Scholar Graph API 检索真实论文；与 arXiv 互补，失败时返回错误不伪造数据。",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "英文检索式"},
                    "max_results": {"type": "integer", "minimum": 1, "maximum": 20},
                },
                "required": ["query"],
            },
        )

    def execute(self, arguments: dict) -> Any:
        return search_semantic_scholar(arguments["query"],
                                       arguments.get("max_results", 8),
                                       api_key=self.api_key)
