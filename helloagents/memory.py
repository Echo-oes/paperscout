"""记忆与检索：会话记忆 JSON 落盘 + SQLite 索引，追问直接复用，不重复检索。

参考教程第 8 章 Memory 设计，自研实现。
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from config import MEMORY_DIR


class SessionMemory:
    """一次调研会话的记忆：主题、关键词、检索结果、结论、问答历史。"""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.path = MEMORY_DIR / f"{session_id}.json"
        self.db_path = MEMORY_DIR / "paperscout.sqlite3"
        self.data: dict[str, Any] = {
            "session_id": session_id,
            "created_at": time.time(),
            "topic": "",
            "keywords": [],
            "papers": [],
            "conclusions": [],
            "report_path": "",
            "qa_history": [],
            "search_count": 0,
        }
        self._init_db()
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass

    # ---- SQLite 索引 ----
    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS search_cache (
                    query TEXT PRIMARY KEY,
                    result_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    topic TEXT,
                    summary TEXT,
                    created_at REAL NOT NULL
                )
            """)
            conn.commit()

    def cache_get(self, query: str, ttl: int = 86400) -> Any | None:
        """检索缓存：同一查询在 TTL 内直接复用，避免重复请求真实 API。"""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT result_json, created_at FROM search_cache WHERE query=?",
                               (query,)).fetchone()
        if row and time.time() - row[1] < ttl:
            try:
                return json.loads(row[0])
            except json.JSONDecodeError:
                return None
        return None

    def cache_put(self, query: str, result: Any) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("REPLACE INTO search_cache(query,result_json,created_at) VALUES(?,?,?)",
                         (query, json.dumps(result, ensure_ascii=False, default=str), time.time()))
            conn.commit()

    # ---- 会话状态 ----
    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.save()

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def add_papers(self, papers: list[dict]) -> None:
        existing_ids = {p.get("id") for p in self.data["papers"]}
        for paper in papers:
            if paper.get("id") not in existing_ids:
                self.data["papers"].append(paper)
                existing_ids.add(paper.get("id"))
        self.save()

    def add_qa(self, question: str, answer: str) -> None:
        self.data["qa_history"].append({"q": question, "a": answer, "ts": time.time()})
        self.save()

    def save(self) -> None:
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2,
                                        default=str), encoding="utf-8")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("REPLACE INTO sessions(session_id,topic,summary,created_at) VALUES(?,?,?,?)",
                         (self.session_id, self.data.get("topic", ""),
                          self.data.get("overview", "")[:200], self.data.get("created_at", time.time())))
            conn.commit()

    def context_for_followup(self, max_chars: int = 6000) -> str:
        """构造追问上下文：只用本次已检索的论文，绝不引入外部数据。"""
        lines = [f"本次调研主题：{self.data.get('topic', '')}"]
        for i, p in enumerate(self.data.get("papers", []), 1):
            lines.append(
                f"[{i}] {p.get('title', '')} ({p.get('year', '')})\n"
                f"    作者：{', '.join(p.get('authors', [])[:5])}\n"
                f"    摘要：{p.get('summary_zh') or p.get('abstract', '')[:300]}\n"
                f"    链接：{p.get('url', '')}"
            )
        for c in self.data.get("conclusions", []):
            lines.append(f"结论：{c}")
        text = "\n".join(lines)
        return text[:max_chars]

    @classmethod
    def latest(cls) -> "SessionMemory | None":
        files = sorted(MEMORY_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            return None
        return cls(files[0].stem)
