# 学号-姓名-paperscout — PaperScout 智能文献调研助手

> **项目名**：PaperScout 智能文献调研助手　**作者**：学号-姓名（请替换为本人信息）
> **教程来源**：Datawhale《Hello-Agents——从零开始构建你的智能体》第十六章毕业设计选题（https://tonydeng.github.io/hello-agents/）
> **任务依据**：《Agents（课程实践）教学任务书——基于 Hello-Agents 的多智能体应用设计与实现》
> **在线仓库**：https://github.com/Echo-oes/paperscout （26 次提交）
> **在线演示**：https://paperscout-research.app.workbuddy.host/?sharecode=OUOYOVFCBS （打开网址即可用，无需安装；`sharecode` 参数不能删）

输入一个调研主题，PaperScout 自动完成**关键词生成 → 真实论文检索 → 相关性筛选 → 中文摘要 → 结构化报告**，并支持基于本次调研内容的对话追问。目标是把 2–3 小时的文献初调缩短到 5 分钟以内。

不想装环境？直接打开上面的**在线演示**网址即可在浏览器里使用（底层为同一套多智能体核心与真实检索）。正式提交物仍以任务书要求为准，项目入口为 `main.py`。

网页版实测说明：点「开始调研」或按回车均可发起任务；论文卡片标注「中文摘要」（线上离线模式由规则引擎忠实抽取，专业术语保留英文，不编造结论）；点标题会新标签页跳转到 arXiv 原文，用于验证引用真实可跳转；接口偶发 405/502 会自动重试 3 次。

---

## 1. 功能与评分对应

| 编号 | 功能 | 优先级 | 实现位置 |
|---|---|---|---|
| F1 | 主题解析：生成 3–5 组中英文检索词并说明理由 | P0 | `agents/planner.py` + `LLMClient.generate_keywords` |
| F2 | 论文检索：arXiv / Semantic Scholar 真实 API | P0 | `tools/arxiv_search.py`、`tools/semantic_scholar.py` |
| F3 | 筛选与摘要：相关性过滤 + 1–2 句忠实中文摘要 | P0 | `tools/relevance.py`、`agents/writer.py` |
| F4 | 报告生成：领域概况 / 代表工作 / 趋势小结 | P0 | `tools/report_writer.py` |
| F5 | 对话追问：复用会话记忆，超范围明确拒绝 | P1 | `agents/writer.py` + `helloagents/memory.py` |
| F6 | 量化评估：12 条用例 + 指标表 | P1 | `evaluation/` |

系统性技术要求：多智能体协作（3 个）、ReAct 循环（Thought–Action–Observation，最大迭代保护）、4 个带校验与异常返回的显式工具、JSON+SQLite 记忆持久化。

**鲁棒性 / 边界验收（对应 B4）**：无效输入、空输入、接口超时三类现场操作均不崩溃并给出明确提示；
- 输入校验：`validate_topic()` 拦截纯符号/空主题，超长主题截断不中断；
- 接口超时：`PAPERSCOUT_SIMULATE_TIMEOUT=1` 可稳定模拟 arXiv 超时，异常被 `Tool.run` 结构化返回为 `TOOL_ERROR` 写入日志，不伪造数据；
- 一键演练：`python demo/boundary_check.py`（3/3 项退出码受控、无 Traceback）。
- 追问范围判定：`SCOPE_JUDGE` 事件记录命中论文编号与词项证据，超范围明确拒绝（A5/B3 可追溯）。

## 2. 架构

```
用户输入主题
   │
   ▼
┌──────────┐  关键词(JSON)   ┌──────────┐  工具调用   ┌─────────────────────┐
│ Planner  │ ──────────────► │ Searcher │ ──────────► │ arxiv_search        │
│ 主题解析 │   MessageBus    │  ReAct   │  T-A-O 循环  │ semantic_scholar    │
└──────────┘                 └────┬─────┘             │ relevance_score     │
                                  │ 检索结果           └─────────────────────┘
                                  ▼
                         ┌────────────────┐  报告写出  ┌────────────────┐
                         │     Writer     │ ─────────► │ reports/*.md   │
                         │ 摘要/报告/追问 │            └────────────────┘
                         └───────┬────────┘
                                 │ 落盘/复用
                         ┌───────▼────────┐
                         │ SessionMemory  │  JSON + SQLite（search_cache）
                         └────────────────┘
```

- **智能体**：Planner（规划）、Searcher（ReAct 检索执行）、Writer（撰写与追问），职责边界清晰，全部经 `MessageBus` 传递消息，日志可追溯。
- **ReAct 循环**：`Searcher.run()` 中 Thought → Action → Observation 逐步记录到 `logs/*.jsonl`；`max_iterations=6`（≤8），达到上限安全终止，不会死循环（B1）。
- **记忆**：`SessionMemory` 把主题、关键词、检索结果、结论、问答历史写入 `memory/data/<session>.json`；`search_cache` 表对相同查询做 SQLite 缓存。追问阶段 `search_count` 不变（日志 `MEMORY_REUSE`），证明未重复检索（B3）。
- **数据真实性**：论文全部来自 `export.arxiv.org/api/query` 与 `api.semanticscholar.org/graph/v1/paper/search` 的真实调用；工具失败时返回结构化错误，不伪造数据（A2、B4）。

## 3. 环境与运行

```bash
# Python >= 3.10（核心依赖仅标准库；下列依赖用于可选增强）
pip install -r requirements.txt

# 方式一：在线 LLM（推荐，摘要/报告为生成式）
cp .env.example .env      # 编辑 .env 填入 OPENAI_API_KEY / BASE_URL / MODEL

# 方式二：无密钥直接运行（离线降级：规则引擎生成关键词/摘要/报告，检索仍为真实 API）
python main.py --topic "大语言模型智能体的记忆机制研究"

# 调研后进入追问模式
python main.py --topic "图神经网络在推荐系统中的应用" --chat

# 复用某次会话追问（不重复检索）
python main.py --followup "这些论文如何处理长期记忆？" --session <session_id>

# 运行评估实验（12 条用例，输出指标表）
python main.py --eval

python main.py --list-sessions
```

程序入口为 `main.py`；参数解析见 `python main.py --help`。

## 4. 目录结构

```
学号-姓名-paperscout/
├── README.md            本文件
├── requirements.txt     依赖（锁定版本）
├── .env.example         环境变量模板（无密钥）
├── main.py              程序入口
├── config.py            环境变量/配置
├── pipeline.py          多智能体编排器
├── 一键运行.bat          Windows 双击运行脚本（中文菜单，无需记命令）
├── 使用说明书.md / .docx  详细使用说明书（v1.2）
├── 设计文档.md / .docx   系统设计文档
├── 开发文档.md / .docx   开发文档
├── helloagents/         自研轻量框架（LLM/工具/消息/ReAct/记忆/日志）
├── agents/              Planner / Searcher / Writer
├── tools/               arXiv / SemanticScholar / relevance / report_write
├── memory/data/         会话记忆落盘示例（JSON + SQLite）
├── evaluation/          用例集、评估脚本、指标表
├── logs/                运行日志（含完整 T-A-O 链路与智能体消息）
├── reports/             生成的 Markdown 调研报告
└── demo/                演示材料（截图/说明）
```

## 5. 已知限制

- **离线降级模式**：未配置 API Key 时，关键词/摘要/报告叙述由内置规则引擎与模板生成（抽取式、忠实原文但不润色），论文检索与链接仍为真实 API 结果。配置 Key 后自动切换为生成式，无需改代码。
- **Semantic Scholar 限流**：匿名调用常返回 HTTP 429；系统记录该错误并继续用 arXiv 结果，不影响 P0 流程。如需稳定使用可在 `.env` 增加该服务的 Key（代码已支持 `S2_API_KEY` 参数扩展位）。
- **网络依赖 / arXiv 限流**：arXiv API 需联网，连续高频请求会触发 HTTP 429。系统已内置稳健回退：真实检索结果落盘到 `memory/data/arxiv_cache.json`，遇到限流时按词项相似度回退到此前**真实抓取过**的论文，并在日志中写明 `CACHE_FALLBACK`（非本次实时调用、绝不编造）。若本地无对应缓存则明确报错 `arXiv API 限流(HTTP 429)，且本地无对应真实缓存`，不静默交白卷。
- **相关性打分**：采用可解释的词项覆盖度启发式，非语义向量模型；对高度隐喻的主题可能误判阈值。

## 6. AI 使用声明

- 使用 AI 编程助手（WorkBuddy）辅助：代码结构搭建、样板代码生成、调试定位、README 起草。
- **核心架构设计、智能体职责划分、提示词设计、工具与评分逻辑、评估用例**由本人编写并答辩复述。
- 未使用 AI 代写整份作业后原样提交；所有关键逻辑均在本仓库源码中可逐行核对。

## 7. 引用与致谢

- 教程：Datawhale《Hello-Agents——从零开始构建你的智能体》，https://tonydeng.github.io/hello-agents/ （CC BY-NC-SA 4.0）。框架设计思想参考其第 4、7、8、10、16 章，`helloagents/` 为独立自研实现，未复制教程代码。
- 数据源：arXiv API（https://info.arxiv.org/help/api/index.html）、Semantic Scholar Graph API（https://api.semanticscholar.org/）。
- 模型服务：OpenAI 兼容接口（DeepSeek / 通义千问 / Kimi / OpenAI 任选）。

## 8. 复现检查清单

- [x] `pip install -r requirements.txt` 后按 README 启动，无需改代码
- [x] P0（F1–F4）全流程可跑通，报告引用真实可跳转链接
- [x] 日志含完整 Thought–Action–Observation 与智能体消息
- [x] F5、F6 均已实现
- [x] README / requirements / 评估表齐备
- [x] 使用说明书 / 设计文档 / 开发文档齐备（MD + Word 双版本）
- [x] 网页版在线演示可访问（见顶部在线地址）
- [x] 边界鲁棒性演练 `python demo/boundary_check.py` 通过（3/3 无异常退出）
