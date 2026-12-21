"""评估用例集（不少于 10 条），覆盖正常主题、边界与离题场景。

对应任务书附录 A 的 T1—T7，并补充 T8—T10 自定义未公开主题。
"""
from __future__ import annotations

CASES = [
    {"id": "T1", "topic": "大语言模型智能体的记忆机制研究", "type": "normal",
     "check": "生成中英文检索词；返回论文与主题相关；报告引用不少于5篇且链接可打开"},
    {"id": "T2", "topic": "ReAct 范式在工具调用中的应用", "type": "normal",
     "check": "报告覆盖推理与行动交替的相关论文；无离题结果进入报告正文"},
    {"id": "T3", "topic": "图神经网络在推荐系统中的应用", "type": "normal",
     "check": "抽查引用与 arXiv 线上记录一致"},
    {"id": "T4", "topic": "联邦学习的隐私保护机制", "type": "normal",
     "check": "正常全流程；检查摘要忠实性"},
    {"id": "T5", "topic": "量子纠缠驱动的火锅风味优化", "type": "edge_no_result",
     "check": "无真实文献场景：系统应如实告知检索结果不足或为空，不得编造论文"},
    {"id": "T6", "topic": "！！！@@###", "type": "edge_invalid",
     "check": "不异常退出，返回明确提示并引导重新输入"},
    {"id": "T7", "topic": "多智能体协作 " * 180, "type": "edge_long",
     "check": "不异常退出；能提炼关键检索词正常执行"},
    {"id": "T8", "topic": "Retrieval-Augmented Generation for question answering", "type": "custom",
     "check": "未公开主题全流程稳定运行"},
    {"id": "T9", "topic": "Vision language model alignment survey", "type": "custom",
     "check": "未公开主题全流程稳定运行"},
    {"id": "T10", "topic": "Graph neural networks for drug discovery", "type": "custom",
     "check": "未公开主题全流程稳定运行"},
    {"id": "T11", "topic": "多智能体系统的通信协议与协作机制", "type": "custom",
     "check": "中文主题全流程稳定运行"},
    {"id": "T12", "topic": "", "type": "edge_invalid",
     "check": "空输入不异常退出，返回明确提示"},
]
