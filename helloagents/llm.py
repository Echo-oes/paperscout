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
    # 扩展：覆盖 arXiv 计算机/交叉学科摘要高频词，提升未预置主题与摘要中文化质量
    "方法": "Method", "模型": "Model", "框架": "Framework", "系统": "System",
    "计算": "Computing", "视觉": "Vision", "语言": "Language", "语音": "Speech",
    "识别": "Recognition", "检测": "Detection", "分割": "Segmentation",
    "分类": "Classification", "聚类": "Clustering", "预测": "Prediction",
    "生成": "Generation", "推理": "Reasoning", "规划": "Planning", "决策": "Decision",
    "控制": "Control", "优化": "Optimization", "效率": "Efficiency", "性能": "Performance",
    "鲁棒": "Robustness", "泛化": "Generalization", "可解释": "Interpretability",
    "偏差": "Bias", "公平": "Fairness", "安全": "Security", "可信": "Trustworthy",
    "标注": "Annotation", "无监督": "Unsupervised", "自监督": "Self-supervised",
    "迁移": "Transfer", "蒸馏": "Distillation", "压缩": "Compression",
    "提示": "Prompt", "上下文": "Context", "指令": "Instruction", "对话": "Dialogue",
    "检索增强": "Retrieval Augmented Generation", "向量": "Vector", "嵌入": "Embedding",
    "注意力": "Attention", "卷积": "Convolution", "循环": "Recurrent",
    "扩散": "Diffusion", "强化": "Reinforcement", "模仿": "Imitation",
    "博弈": "Game", "仿真": "Simulation", "机器人": "Robot", "具身": "Embodied",
    "路径": "Path", "轨迹": "Trajectory", "时序": "Time Series", "时空": "Spatiotemporal",
    "异常": "Anomaly", "推荐": "Recommendation", "排序": "Ranking", "搜索": "Search",
    "广告": "Advertising", "社交": "Social", "知识": "Knowledge", "图谱": "Graph",
    "因果": "Causal", "因果推断": "Causal Inference", "对抗": "Adversarial",
    "隐私": "Privacy", "认证": "Authentication", "加密": "Encryption",
    "边缘": "Edge", "分布式": "Distributed", "并行": "Parallel", "联邦": "Federated",
    "硬件": "Hardware", "芯片": "Chip", "加速": "Acceleration",
    "医学": "Medical", "临床": "Clinical", "生物": "Biological", "蛋白": "Protein",
    "分子": "Molecular", "化学": "Chemistry", "物理": "Physics", "数学": "Mathematics",
    "统计": "Statistical", "概率": "Probabilistic", "理论": "Theory", "证明": "Proof",
    "基准": "Benchmark", "数据集": "Dataset", "指标": "Metric", "实验": "Experiment",
    "消融": "Ablation", "可视化": "Visualization", "解释": "Explanation",
    "智能": "Intelligence", "人工": "Artificial", "通用": "General",
    "自动": "Automatic", "自主": "Autonomous", "交互": "Interaction",
    "人类": "Human", "用户": "User", "群体": "Crowd", "社会": "Social",
    "经济": "Economic", "金融": "Financial", "教育": "Education", "法律": "Legal",
    "伦理": "Ethics", "治理": "Governance", "可持续": "Sustainable", "能源": "Energy",
    "环境": "Environmental", "气候": "Climate", "交通": "Traffic", "城市": "Urban",
    "安全": "Safety", "监控": "Surveillance", "取证": "Forensics",
}

# 摘要句式模板：把英文摘要常见主谓结构忠实转成中文（离线规则引擎）
_SUMMARY_PATTERNS = [
    (r"\bin this (?:paper|work|study)\b", "本文"),
    (r"\bwe propose\b", "本文提出"),
    (r"\bwe present\b", "本文提出"),
    (r"\bwe introduce\b", "本文引入"),
    (r"\bwe study\b", "本文研究"),
    (r"\bwe investigate\b", "本文研究"),
    (r"\bwe analyze\b", "本文分析"),
    (r"\bwe evaluate\b", "本文评估"),
    (r"\bwe demonstrate\b", "实验表明"),
    (r"\bwe show\b", "结果表明"),
    (r"\bwe find\b", "我们发现"),
    (r"\bour results (?:show|demonstrate|suggest)\b", "结果显示"),
    (r"\bexperimental results (?:show|demonstrate)\b", "实验结果表明"),
    (r"\bexperiments (?:show|demonstrate)\b", "实验证明"),
    (r"\bthe proposed (?:method|approach|model|framework)\b", "所提出的方法"),
    (r"\bstate-of-the-art\b", "当前最优水平"),
    (r"\boutperforms\b", "优于"),
    (r"\bcompared (?:with|to)\b", "相较于"),
    (r"\bnumber of\b", "若干"),
    (r"\ba wide range of\b", "广泛的"),
    (r"\bin order to\b", "为了"),
    (r"\bhowever\b", "然而"),
    (r"\bmoreover\b", "此外"),
    (r"\bfurthermore\b", "进一步"),
]

_EN2ZH = {v.lower(): k for k, v in _GLOSSARY.items()}
# 同一个英文值对应多个中文键时，上面的推导会保留最后一个（如 LLM），这里纠正为更完整的中文名
_EN2ZH.update({
    "large language model": "大语言模型", "llm": "大语言模型",
    "multi-agent": "多智能体", "graph neural network": "图神经网络",
    "retrieval-augmented generation": "检索增强", "question answering": "问答",
    "federated learning": "联邦学习",
})

# 离线摘要专用：学术摘要高频通用词/短语（只做忠实直译，不新增原文没有的结论）。
# 与 _EN2ZH 分开，避免影响中文主题→英文检索词的生成。
_SUMMARY_EN2ZH = {
    "agents": "智能体", "agent": "智能体", "based": "基于", "recently": "近期",
    "attracted": "吸引", "attention": "关注", "research": "研究", "industry": "产业",
    "communities": "群体", "community": "群体", "original": "原始的",
    "featured": "以…为特征", "self-evolving": "自进化", "capability": "能力",
    "basis": "基础", "solving": "解决", "real-world": "真实世界",
    "problems": "问题", "problem": "问题", "need": "需要", "needs": "需要",
    "long-term": "长期", "complex": "复杂", "interactions": "交互", "interaction": "交互",
    "mechanisms": "机制", "mechanism": "机制", "proposed": "提出的", "promising": "有前景的",
    "scattered": "分散的", "different": "不同的", "papers": "论文", "paper": "论文",
    "lacks": "缺乏", "lack": "缺乏", "systematic": "系统的", "review": "综述",
    "summarize": "总结", "compare": "比较", "works": "工作", "work": "工作",
    "holistic": "整体", "perspective": "视角", "failing": "未能", "abstract": "提炼",
    "common": "共性", "effective": "有效的", "designing": "设计", "patterns": "模式",
    "inspiring": "启发", "future": "未来", "studies": "研究", "study": "研究",
    "bridge": "弥合", "gap": "空白", "comprehensive": "全面的", "survey": "综述",
    "specific": "具体地", "discuss": "讨论", "systematically": "系统地", "evaluate": "评估",
    "present": "提出", "applications": "应用", "application": "应用", "important": "重要",
    "role": "作用", "limitations": "局限", "existing": "现有", "analysis": "分析",
    "advances": "进展", "field": "领域", "create": "构建", "repository": "代码仓库",
    "results": "结果", "result": "结果", "show": "表明", "shows": "表明",
    "demonstrate": "证明", "experiments": "实验", "experiment": "实验",
    "outperform": "优于", "approach": "方法", "method": "方法", "model": "模型",
    "framework": "框架", "performance": "性能", "efficiency": "效率",
    "accuracy": "准确率", "datasets": "数据集", "dataset": "数据集",
    "benchmarks": "基准", "benchmark": "基准", "we": "我们", "our": "我们的",
    "this": "该", "these": "这些", "it": "其", "its": "其", "and": "并", "or": "或",
    "with": "结合", "without": "无需", "from": "从", "into": "用于",
    "that": "该", "which": "该", "where": "其中", "while": "而", "also": "还",
    "then": "随后", "first": "首先", "finally": "最后", "in": "在", "of": "的",
    "for": "用于", "on": "基于", "as": "作为", "to": "以", "by": "通过",
    "can": "可", "is": "是", "are": "是", "be": "为", "have": "具有", "has": "具有",
    "more": "更多", "most": "最", "between": "之间", "among": "之中",
    "through": "通过", "using": "使用", "used": "使用", "use": "使用",
    "based on": "基于", "in this paper": "本文", "in this work": "本文",
    "state-of-the-art": "当前最优水平", "long short-term": "长短时",
    "much": "大量", "many": "许多", "the": "该", "their": "其", "they": "其",
    "environment": "环境", "environments": "环境", "llms": "大语言模型",
    "llm": "大语言模型", "large language model": "大语言模型",
    "featured in": "以…为特征", "a wide range of": "广泛的",
}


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
        # 英文主题补中文对照说明，保证中英文覆盖（A1 验收项）
        def _zh_hint(text: str) -> str:
            hits = [zh for en_w, zh in sorted(_EN2ZH.items(), key=lambda kv: -len(kv[0]))
                    if re.search(rf"\b{re.escape(en_w)}\b", text, re.I)]
            seen_hint: set[str] = set()
            out_hint = [h for h in hits if not (h in seen_hint or seen_hint.add(h))]
            return "、".join(out_hint[:4])

        zh_hint = _zh_hint(en)
        topic_zh = topic if re.search(r"[\u4e00-\u9fff]", topic) else (
            f"主题涉及{zh_hint}（{topic}）" if zh_hint else topic)
        groups = [
            {"en": en, "zh": topic_zh,
             "reason": f"完整主题，覆盖核心概念（{zh_hint or '主题原词'}）以保证召回"},
            {"en": " ".join(unique[:3]) + " Survey", "zh": "核心概念综述",
             "reason": "补充综述类文献，便于快速建立领域全貌（Survey 召回 survey/review 类论文）"},
            {"en": " ".join(unique[:2]) + " Application", "zh": "核心概念应用",
             "reason": "补充应用类文献，覆盖落地场景（Application 召回实证/应用论文）"},
            {"en": " ".join(unique[1:4]) if len(unique) > 3 else en, "zh": "主题细分方向",
             "reason": "调整词序与粒度，扩大同义表述覆盖，提升相关性召回"},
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
        """把原文摘要前 1-2 句做句式与术语的忠实转换，保留学术专名，不引入原文没有的结论。"""
        abstract = (p.get("abstract") or "").replace("\n", " ").strip()
        title = p.get("title") or ""
        sentences = re.split(r"(?<=[.!?])\s+", abstract)
        key = " ".join(sentences[:2])[:400]
        if not key:
            return f"该研究围绕「{title}」展开（原文摘要缺失，未作推测）。"
        zh = key
        # 1) 常见主谓句式 → 中文骨架（忠实映射，不新增事实）
        for pattern, cn in _SUMMARY_PATTERNS:
            zh = re.sub(pattern, cn, zh, flags=re.I)
        # 2) 术语词典替换（长词优先，避免 "Graph" 抢占 "Graph Neural Network"）
        for en, zhword in sorted(_EN2ZH.items(), key=lambda kv: -len(kv[0])):
            zh = re.sub(rf"\b{re.escape(en)}\b", zhword, zh, flags=re.I)
        # 2b) 学术摘要通用词直译（长词优先），进一步减少残留英文
        for en, zhword in sorted(_SUMMARY_EN2ZH.items(), key=lambda kv: -len(kv[0])):
            zh = re.sub(rf"\b{re.escape(en)}\b", zhword, zh, flags=re.I)
        # 3) 收尾规整：去掉多余空格，避免句首残留英文小写连接词
        zh = re.sub(r"\s{2,}", " ", zh).strip()
        return f"该研究围绕「{title}」：{zh}"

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
