"""工具基类与注册表：每个工具具备输入校验与异常返回（不在工具内吞异常）。

参考教程第 7 章 Tool / ToolRegistry 设计，自研实现。
"""
from __future__ import annotations

import traceback
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolResult:
    success: bool
    data: Any = None
    error: str | None = None
    tool: str = ""
    attempts: int = 0

    def __bool__(self) -> bool:
        return self.success


class Tool:
    def __init__(self, name: str, description: str, parameters: dict):
        self.name = name
        self.description = description
        self.parameters = parameters          # JSON Schema 风格，用于校验与文档

    def validate(self, arguments: dict) -> str | None:
        """返回错误信息或 None。"""
        if not isinstance(arguments, dict):
            return "参数必须是字典"
        required = self.parameters.get("required", [])
        for key in required:
            if key not in arguments or arguments[key] in (None, ""):
                return f"缺少必填参数：{key}"
        props = self.parameters.get("properties", {})
        for key, value in arguments.items():
            if key not in props:
                return f"未知参数：{key}"
            spec = props[key]
            if spec.get("type") == "integer" and not isinstance(value, int):
                return f"参数 {key} 应为整数"
            if spec.get("type") == "string" and not isinstance(value, str):
                return f"参数 {key} 应为字符串"
            if "minimum" in spec and isinstance(value, (int, float)) and value < spec["minimum"]:
                return f"参数 {key} 不得小于 {spec['minimum']}"
            if "maximum" in spec and isinstance(value, (int, float)) and value > spec["maximum"]:
                return f"参数 {key} 不得大于 {spec['maximum']}"
        return None

    def run(self, arguments: dict) -> ToolResult:
        """统一入口：先校验，再执行，异常以 ToolResult 返回（不向外抛出、不静默吞掉）。"""
        error = self.validate(arguments)
        if error:
            return ToolResult(False, error=f"参数校验失败：{error}", tool=self.name)
        try:
            data = self.execute(arguments)
            return ToolResult(True, data=data, tool=self.name, attempts=1)
        except Exception as exc:  # noqa: BLE001 - 统一转成结构化错误
            return ToolResult(False, error=f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=2)}",
                              tool=self.name, attempts=1)

    def execute(self, arguments: dict) -> Any:
        raise NotImplementedError

    def schema(self) -> dict:
        return {"name": self.name, "description": self.description,
                "parameters": self.parameters}


class FunctionTool(Tool):
    """把普通函数包装成 Tool，便于快速接入本地工具。"""

    def __init__(self, name: str, description: str, parameters: dict, fn: Callable):
        super().__init__(name, description, parameters)
        self.fn = fn

    def execute(self, arguments: dict) -> Any:
        return self.fn(**arguments)


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"工具已存在：{tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def call(self, name: str, arguments: dict) -> ToolResult:
        tool = self.get(name)
        if tool is None:
            return ToolResult(False, error=f"工具不存在：{name}", tool=name)
        return tool.run(arguments)

    def names(self) -> list[str]:
        return list(self._tools)

    def describe(self) -> list[dict]:
        return [t.schema() for t in self._tools.values()]
