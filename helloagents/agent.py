"""智能体基类 + ReAct 智能体：思考—行动—观察循环与最大迭代保护。

参考教程第 7 章 my_react_agent.py 的循环思想，自研实现。
"""
from __future__ import annotations

import json
import re
from typing import Any

from .llm import LLMClient, LLMError
from .tool import ToolRegistry
from .logger import EventLogger
from .message import MessageBus


class BaseAgent:
    def __init__(self, name: str, role: str, llm: LLMClient,
                 tools: ToolRegistry, bus: MessageBus, logger: EventLogger):
        self.name = name
        self.role = role
        self.llm = llm
        self.tools = tools
        self.bus = bus
        self.logger = logger

    def system_prompt(self) -> str:
        return f"你是 {self.name}，职责：{self.role}。"

    def run(self, task: str, **kwargs: Any) -> Any:
        raise NotImplementedError


class ReActAgent(BaseAgent):
    """ReAct 循环：Thought -> Action -> Observation，带最大迭代次数保护。"""

    def __init__(self, *args: Any, max_iterations: int = 6, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.max_iterations = max_iterations

    def _decide(self, task: str, history: list[str], context: dict) -> dict:
        """让 LLM 决定下一步动作，返回 {thought, action, args} 或 {thought, action:'finish'}。"""
        system = (
            self.system_prompt() +
            "\n你必须严格交替进行 Thought 与 Action。可用工具：" +
            json.dumps(self.tools.describe(), ensure_ascii=False) +
            "\n每次只输出一个 JSON 对象："
            '{"thought":"...","action":"工具名或 finish","args":{...}}。'
            "当证据充分时 action 填 finish，args 填 {\"answer\": ...}。"
            "不要输出 JSON 之外的任何文字。"
        )
        user = json.dumps({"task": task, "history": history[-12:],
                           "context": context}, ensure_ascii=False)
        raw = self.llm.llm.invoke(system, user, max_tokens=700)
        m = re.search(r"\{[\s\S]*\}", raw)
        if not m:
            raise LLMError("ReAct 决策输出不是合法 JSON")
        data = json.loads(m.group(0))
        if "thought" not in data or "action" not in data:
            raise LLMError("ReAct 决策缺少 thought/action 字段")
        return data

    def run(self, task: str, **kwargs: Any) -> dict:
        history: list[str] = []
        final_answer: Any = None
        steps = 0
        context = kwargs
        for step in range(1, self.max_iterations + 1):
            steps = step
            try:
                decision = self._decide(task, history, context)
            except (LLMError, json.JSONDecodeError) as exc:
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
            self.logger.action(self.name, action, args)
            result = self.tools.call(action, args)
            observation = (result.data if result.success else {"error": result.error})
            self.logger.observation(self.name, action, observation)
            history.append(f"Action {step}: {action}({json.dumps(args, ensure_ascii=False)})")
            history.append(f"Observation {step}: {json.dumps(observation, ensure_ascii=False, default=str)[:900]}")
            if not result.success:
                # 失败也作为观察反馈给 LLM，由其决定重试或换工具（不静默吞异常）
                continue

        if steps >= self.max_iterations and final_answer is None:
            self.logger.log("MAX_ITERATIONS", f"{self.name} 达到最大迭代 {self.max_iterations} 次，安全终止")
            final_answer = {"note": "达到最大迭代次数，已安全终止", "history": history}
        return {"answer": final_answer, "steps": steps, "history": history}
