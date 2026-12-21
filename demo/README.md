# 演示材料

本目录提供覆盖 P0 全流程的截图集（≥6 张），可直接用于提交与现场演示。

## 截图清单

| 文件 | 内容 | 对应功能 |
|---|---|---|
| `screenshots/slide_1.png` | 系统概览、架构流程、启动命令 | 整体 |
| `screenshots/slide_2.png` | Planner 生成中英文检索关键词 | F1 |
| `screenshots/slide_3.png` | Searcher 完整 Thought–Action–Observation 循环（含 429 限流处理） | F2 / B1 |
| `screenshots/slide_4.png` | 真实检索结果与相关性分数、可跳转链接 | F2 / F3 |
| `screenshots/slide_5.png` | Markdown 报告三节结构与引用 | F4 |
| `screenshots/slide_6.png` | 对话追问（范围内复用 / 超范围拒绝）与评估指标 | F5 / F6 |

## 复现步骤

```bash
python main.py --topic "图神经网络在推荐系统中的应用"
python main.py --followup "这些论文如何处理长期记忆？" --session <上一步输出的会话ID>
python main.py --eval
```

`demo.html` 为截图源文件（浏览器打开可见完整六节）；`slide_1.html`—`slide_6.html` 为各截图对应的单页。
截图中的主题、论文、指标均来自真实运行（会话 `sess-20261221-084706-1909`），非虚构。
