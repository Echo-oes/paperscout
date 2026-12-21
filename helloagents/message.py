"""智能体间消息与消息总线（教程第 10 章消息传递思想的自研简化实现）。"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Message:
    sender: str
    receiver: str
    content: Any
    kind: str = "task"          # task / result / question / answer
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


class MessageBus:
    """轻量消息总线：所有智能体交互都经过这里，天然可追溯。"""

    def __init__(self, logger: Any = None):
        self.logger = logger
        self.history: list[Message] = []

    def send(self, sender: str, receiver: str, content: Any,
             kind: str = "task") -> Message:
        msg = Message(sender, receiver, content, kind)
        self.history.append(msg)
        if self.logger:
            self.logger.log("MESSAGE", f"{sender} -> {receiver} [{kind}]",
                            detail=content if isinstance(content, (str, dict, list)) else str(content))
        return msg

    def for_receiver(self, receiver: str) -> list[Message]:
        return [m for m in self.history if m.receiver == receiver]

    def dump(self) -> list[dict]:
        return [m.to_dict() for m in self.history]
