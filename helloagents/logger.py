"""结构化运行日志：记录 Thought-Action-Observation 链路与智能体消息。"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


class EventLogger:
    def __init__(self, path: Path | str, session_id: str, verbose: bool = True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.session_id = session_id
        self.verbose = verbose
        self.events: list[dict] = []
        self._write("SESSION_START", {"session_id": session_id, "ts": time.time()})

    def _write(self, event: str, payload: dict) -> None:
        record = {"ts": round(time.time(), 3), "event": event,
                  "session_id": self.session_id, **payload}
        self.events.append(record)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def log(self, event: str, summary: str, detail: Any = None) -> None:
        payload: dict[str, Any] = {"summary": summary}
        if detail is not None:
            payload["detail"] = detail
        self._write(event, payload)
        if self.verbose:
            tag = f"[{event}]"
            print(f"{tag} {summary}")
            if detail is not None and event in ("THOUGHT", "OBSERVATION", "FINAL_ANSWER"):
                text = json.dumps(detail, ensure_ascii=False) if isinstance(detail, (dict, list)) else str(detail)
                print("    " + text[:500])

    def thought(self, agent: str, text: str) -> None:
        self.log("THOUGHT", f"{agent}: {text}")

    def action(self, agent: str, tool: str, args: dict) -> None:
        self.log("ACTION", f"{agent} -> {tool}", args)

    def observation(self, agent: str, tool: str, result: Any) -> None:
        self.log("OBSERVATION", f"{agent} <- {tool}", result)

    def close(self) -> None:
        self._write("SESSION_END", {"events": len(self.events)})
