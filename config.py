"""全局配置：所有敏感信息只从环境变量或 .env 读取，严禁硬编码密钥。"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _load_dotenv() -> None:
    """极简 .env 读取器（仅标准库），已存在的环境变量优先。"""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


def _get(*names: str, default: str = "") -> str:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return default


# 模型服务（OpenAI 兼容接口）。留空则自动进入 OFFLINE 降级模式。
LLM_API_KEY = _get("OPENAI_API_KEY", "DEEPSEEK_API_KEY", "DASHSCOPE_API_KEY",
                   "MOONSHOT_API_KEY", "LLM_API_KEY")
LLM_BASE_URL = _get("OPENAI_BASE_URL", "LLM_BASE_URL",
                    default="https://api.deepseek.com/v1")
LLM_MODEL = _get("OPENAI_MODEL", "LLM_MODEL", default="deepseek-chat")
# Semantic Scholar 可选密钥（匿名调用常遇 429）
S2_API_KEY = _get("S2_API_KEY", "SEMANTIC_SCHOLAR_API_KEY")

# 运行参数
MAX_ITERATIONS = int(_get("PAPERSCOUT_MAX_ITERATIONS", default="6"))
MAX_RESULTS = int(_get("PAPERSCOUT_MAX_RESULTS", default="8"))
RELEVANCE_THRESHOLD = float(_get("PAPERSCOUT_RELEVANCE_THRESHOLD", default="0.10"))
REQUEST_TIMEOUT = int(_get("PAPERSCOUT_REQUEST_TIMEOUT", default="30"))
# 故障演示开关：设为 1 时让检索接口模拟超时，用于验收 B4「模拟接口超时不崩溃」；
# 仅影响演示，默认关闭，不改变真实检索行为。
SIMULATE_TIMEOUT = _get("PAPERSCOUT_SIMULATE_TIMEOUT", default="0") == "1"

# 目录
LOG_DIR = ROOT / "logs"
MEMORY_DIR = ROOT / "memory" / "data"
REPORT_DIR = ROOT / "reports"
EVAL_DIR = ROOT / "evaluation" / "results"
for _d in (LOG_DIR, MEMORY_DIR, REPORT_DIR, EVAL_DIR):
    _d.mkdir(parents=True, exist_ok=True)
