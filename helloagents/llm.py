"""LLM 抽象层：OpenAI 兼容接口 + 无密钥时的离线降级实现。

设计参考《Hello-Agents》教程第 7 章 my_llm.py 的"统一 LLM 接口"思想，
为自研实现，未直接复制教程代码。
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from typing import Any

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, REQUEST_TIMEOUT


class LLMError(RuntimeError):
    """LLM 调用失败（由调用方决定如何降级，工具内部不吞异常）。"""


class BaseLLM:
    name = "base"

    def invoke(self, system: str, user: str, **kwargs: Any) -> str:
        raise NotImplementedError


class OpenAICompatLLM(BaseLLM):
    """任何提供 OpenAI /chat/completions 兼容接口的服务。"""

    name = "openai-compatible"

    def __init__(self, api_key: str, base_url: str, model: str,
                 timeout: int = REQUEST_TIMEOUT, max_retries: int = 2):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

    def invoke(self, system: str, user: str, temperature: float = 0.2,
               max_tokens: int = 1200, **kwargs: Any) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        url = f"{self.base_url}/chat/completions"
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.api_key}",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                return body["choices"][0]["message"]["content"].strip()
            except (urllib.error.URLError, KeyError, IndexError,
                    json.JSONDecodeError, TimeoutError) as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))
        raise LLMError(f"LLM 调用失败（{self.model}）：{last_error}")


# ---- 离线降级：规则驱动的"伪 LLM"，用于无密钥时保证管线可跑通 ----
_GLOSSARY = {
    "大语言模型": "Large Language Model", "大模型": "Large Language Model", "LLM": "Large Language Model",
    "智能体": "Agent", "多智能体": "Multi-Agent", "记忆": "Memory", "记忆机制": "Memory Mechanism",
    "检索": "Retrieval", "检索增强": "Retrieval-Augmented Generation", "RAG": "Retrieval-Augmented Generation",
    "图神经网络": "Graph Neural Network", "GNN": "Graph Neural Network",
    "推荐系统": "Recommender System", "联邦学习": "Federated Learning",
    "隐私保护": "Privacy Protection", "隐私": "Privacy", "工具调用": "Tool Calling",
    "工具": "Tool", "协作": "Collaboration", "规划": "Planning", "推理": "Reasoning",
    "强化学习": "Reinforcement Learning", "对齐": "Alignment", "微调": "Fine-tuning",
    "提示词": "Prompt", "评估": "Evaluation", "综述": "Survey", "应用": "Application",
    "研究": "Research", "机制": "Mechanism", "框架": "Framework", "系统": "System",
    "自然语言": "Natural Language", "知识": "Knowledge", "生成": "Generation",
    "范式": "Paradigm", "通信协议": "Communication Protocol", "协议": "Protocol",
    "药物发现": "Drug Discovery", "药物": "Drug", "发现": "Discovery",
    "问答": "Question Answering", "视觉": "Vision", "语言": "Language",
    "网络": "Network", "图": "Graph", "序列": "Sequence", "Transformer": "Transformer",
    "机器": "Machine", "深度": "Deep", "学习": "Learning", "算法": "Algorithm",
    "数据": "Data", "文本": "Text", "多模态": "Multimodal", "图像": "Image",
}

_EN2ZH = {v.lower(): k for k, v in _GLOSSARY.items()}


def _to_english(text: str) -> str:
    """把中文主题转成英文检索词；词典未覆盖的中文原样保留，
    这样对无真实文献的离题主题（如"量子纠缠驱动的火锅风味优化"）会返回空结果，
    系统据此如实告知，而非检索到一堆不相干论文。"""
    result = text
    for zh, en in sorted(_GLOSSARY.items(), key=lambda kv: -len(kv[0])):
        result = result.replace(zh, " " + en + " ")
    # 去中文标点，但保留中文字符本身（用于识别无覆盖主题）
    result = re.sub(r"[，。！？、；：“”「」（）《》…—·]", " ", result)
    result = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", result)
    raw_tokens = result.split()
    # 已有足量英文词时丢弃残留中文（如"范式""在"未覆盖），避免污染 arXiv 检索式；
    # 若整句几乎无英文（真正离题主题），保留中文以触发"无真实文献"的诚实处理。
    en_count = sum(1 for t in raw_tokens if re.search(r"[A-Za-z]", t))
    tokens = []
    for tok in raw_tokens:
        if en_count >= 2 and re.search(r"[\u4e00-\u9fff]", tok) and not re.search(r"[A-Za-z]", tok):
            continue
        if re.fullmatch(r"[\u4e00-\u9fff]", tok):
            continue
        tokens.append(tok)
    out = " ".join(tokens).strip()
    return out or "Artificial Intelligence Agent"


def _extract_json(text: str) -> Any:
    """从可能包含 ```json``` 围栏或前后缀的文本里解析 JSON。"""
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.I)
    if fenced:
        text = fenced.group(1)
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass
    for pattern in (r"\[[\s\S]*\]", r"\{[\s\S]*\}"):
        m = re.search(pattern, text)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                continue
    raise LLMError("无法从 LLM 响应中解析 JSON")


class OfflineLLM(BaseLLM):
    """离线降级：基于领域词典与模板的确定性生成，保证无密钥也能完整跑通。"""

    name = "offline-rule-engine"

    def invoke(self, system: str, user: str, task: str = "generic", **kwargs: Any) -> str:
        try:
            payload = json.loads(user)
        except json.JSONDecodeError:
            payload = {"raw": user}

        if task == "keywords":
            return self._keywords(payload)
        if task == "summarize":
            return self._summarize(payload)
        if task == "report":
            return self._report(payload)
        if task == "followup":
            return self._followup(payload)
        return self._generic(payload)

    # --- 关键词生成（F1）---
    def _keywords(self, p: dict) -> str:
        topic = (p.get("topic") or "").strip()
        en = _to_english(topic)
        words = [w for w in en.split() if len(w) > 2]
        unique = list(dict.fromkeys(words))
        groups = [
            {"en": en, "zh": topic, "reason": "完整主题，覆盖核心概念，保证召回"},
            {"en": " ".join(unique[:3]) + " Survey", "zh": "核心概念综述", "reason": "补充综述类文献，便于快速建立领域全貌"},
            {"en": " ".join(unique[:2]) + " Application", "zh": "核心概念应用", "reason": "补充应用类文献，覆盖落地场景"},
            {"en": " ".join(unique[1:4]) if len(unique) > 3 else en, "zh": "主题细分方向", "reason": "细化检索粒度，提升相关性"},
        ]
        # 去重并保证 3-5 组
        seen, out = set(), []
        for g in groups:
            if g["en"] and g["en"] not in seen:
                seen.add(g["en"])
                out.append(g)
        return json.dumps(out[:5], ensure_ascii=False)

    # --- 忠实于原文的抽取式中文摘要（F3）---
    def _summarize(self, p: dict) -> str:
        abstract = (p.get("abstract") or "").replace("\n", " ").strip()
        title = p.get("title") or ""
        sentences = re.split(r"(?<=[.!?])\s+", abstract)
        key = " ".join(sentences[:2])[:400]
        # 规则式英译中（词典替换 + 保留术语），忠实摘录核心事实
        zh = key
        for en, zhword in sorted(_EN2ZH.items(), key=lambda kv: -len(kv[0])):
            zh = re.sub(rf"\b{re.escape(en)}\b", zhword, zh, flags=re.I)
        return f"该研究围绕「{title}」展开，摘要核心要点：{zh or key[:200]}"

    # --- 报告（F4）---
    def _report(self, p: dict) -> str:
        return json.dumps({
            "overview": p.get("overview", ""),
            "trends": p.get("trends", ""),
        }, ensure_ascii=False)

    def _followup(self, p: dict) -> str:
        return p.get("answer", "")

    def _generic(self, p: dict) -> str:
        return p.get("raw", "")


def get_llm() -> tuple[BaseLLM, bool]:
    """返回 (llm实例, 是否在线)。无密钥时自动降级到离线引擎。"""
    if LLM_API_KEY:
        return OpenAICompatLLM(LLM_API_KEY, LLM_BASE_URL, LLM_MODEL), True
    return OfflineLLM(), False


class LLMClient:
    """面向业务的高层 LLM 封装：在线/离线统一接口，便于智能体调用。"""

    def __init__(self, llm: BaseLLM | None = None):
        self.llm, self.online = llm or get_llm()

    # ---- F1 ----
    def generate_keywords(self, topic: str) -> list[dict]:
        system = ("你是学术检索规划助手。根据调研主题生成 3-5 组检索关键词，"
                  "必须同时覆盖中文与英文，并说明每组理由。只输出 JSON 数组，"
                  "每项含 en / zh / reason 三个字段，不要其他文字。")
        user = json.dumps({"task": "keywords", "topic": topic}, ensure_ascii=False)
        raw = self.llm.invoke(system, user, task="keywords")
        data = _extract_json(raw)
        if not isinstance(data, list):
            raise LLMError("关键词生成结果格式错误")
        return [d for d in data if isinstance(d, dict) and d.get("en")][:5]

    # ---- F3 单条摘要 ----
    def summarize_paper(self, title: str, abstract: str, topic: str) -> str:
        system = ("你是学术摘要助手。用 1-2 句中文概括论文，必须忠实于原文摘要，"
                  "不得编造原文未提及的结论。只输出摘要文本。")
        user = json.dumps({"task": "summarize", "title": title,
                           "abstract": abstract, "topic": topic}, ensure_ascii=False)
        return self.llm.invoke(system, user, task="summarize", max_tokens=300).strip()

    # ---- F4 报告的叙述段落 ----
    def write_narrative(self, overview_input: str, trends_input: str) -> dict:
        system = ("你是科研报告撰写助手。基于给定论文清单，输出 JSON 对象，"
                  "含 overview（领域概况）与 trends（趋势小结）两个中文字段，"
                  "内容须与清单一致，不得引入清单外文献。")
        user = json.dumps({"task": "report", "overview": overview_input,
                           "trends": trends_input}, ensure_ascii=False)
        raw = self.llm.invoke(system, user, task="report", max_tokens=900)
        data = _extract_json(raw)
        if not isinstance(data, dict):
            return {"overview": overview_input, "trends": trends_input}
        return data

    # ---- F5 追问 ----
    def answer_followup(self, question: str, context: str, in_scope: bool) -> str:
        if not in_scope:
            return ("该问题超出本次已检索文献的范围，当前记忆中没有可支撑的论文证据。"
                    "为避免编造，建议重新发起一次针对该主题的调研。")
        system = ("你是文献调研助手。严格只依据提供的「已检索文献上下文」回答用户追问，"
                  "答案中引用论文须给出编号。若上下文不足以回答，明确说明，不得编造。")
        user = json.dumps({"task": "followup", "question": question,
                           "context": context, "answer": ""}, ensure_ascii=False)
        if not self.online:
            # 离线模式下做抽取式回答：返回上下文里最相关的段落
            return self._offline_answer(question, context)
        return self.llm.invoke(system, user, task="followup", max_tokens=600).strip()

    @staticmethod
    def _offline_answer(question: str, context: str) -> str:
        en_tokens = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", question)]
        zh_words = re.findall(r"[\u4e00-\u9fff]{2,}", question)
        zh_bigrams = {w[i:i + 2] for w in zh_words for i in range(len(w) - 1)}
        scored = []
        for line in context.split("\n"):
            low = line.lower()
            s = sum(1 for t in en_tokens if t in low)
            s += sum(1 for b in zh_bigrams if b in low)
            if s > 0:
                scored.append((s, line.strip()))
        if not scored:
            return ("当前记忆中没有与该问题直接对应的文献证据，为避免编造，"
                    "建议重新发起一次针对该主题的调研。")
        scored.sort(key=lambda x: -x[0])
        top = "\n".join(f"  • {line[:260]}" for _, line in scored[:3])
        return ("依据本次已检索文献（相关条目）：\n" + top +
                "\n（离线模式：以上为基于已检索内容的抽取式回答，配置 API Key 后可获得生成式回答。）")
