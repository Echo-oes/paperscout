"""HelloAgents 自研轻量框架（参考《Hello-Agents》教程第 7/8/10 章设计思想，独立实现）。

包含：LLM 抽象、工具系统、消息总线、ReAct 智能体、会话记忆。
"""
from .llm import BaseLLM, OpenAICompatLLM, OfflineLLM, LLMClient, get_llm, LLMError
from .tool import Tool, FunctionTool, ToolResult, ToolRegistry
from .message import Message, MessageBus
from .logger import EventLogger
from .agent import BaseAgent, ReActAgent
from .memory import SessionMemory

__all__ = [
    "BaseLLM", "OpenAICompatLLM", "OfflineLLM", "LLMClient", "get_llm", "LLMError",
    "Tool", "FunctionTool", "ToolResult", "ToolRegistry",
    "Message", "MessageBus", "EventLogger", "BaseAgent", "ReActAgent", "SessionMemory",
]
