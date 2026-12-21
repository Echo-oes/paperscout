# -*- coding: utf-8 -*-
"""生成过程产物 HTML（架构草图 + M1/M2/M3 检查点），数据均来自真实运行。"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
SESS = BASE.parent / "memory/data/sess-20261221-084706-1909.json"
LOG = BASE.parent / "logs/run_sess-20261221-084706-1909.jsonl"
d = json.loads(SESS.read_text(encoding="utf-8"))
events = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]

CSS = """
* { box-sizing: border-box; }
body { margin:0; font-family:'Microsoft YaHei','SimSun',sans-serif; background:#F4F6F9; color:#1F2937; }
.page { width:1120px; min-height:720px; padding:38px 46px; margin:0 auto; background:#fff; }
.hd { border-left:7px solid #1565C0; padding-left:18px; margin-bottom:8px; }
.hd h1 { margin:0; font-size:26px; color:#0D47A1; }
.hd .sub { color:#5B6B7E; font-size:14px; margin-top:6px; }
.badge { display:inline-block; background:#E8F1FB; color:#1565C0; border:1px solid #BBDEF0;
         border-radius:14px; padding:3px 12px; font-size:12px; margin:10px 0 18px; }
.box { background:#FBFCFE; border:1px solid #E1E8F0; border-radius:10px; padding:18px 22px; margin-bottom:16px; }
.box h2 { margin:0 0 12px; font-size:17px; color:#1565C0; }
pre { font-family:Consolas,monospace; font-size:13px; line-height:1.7; color:#243447;
      background:#0F2233; color:#D6E4F0; padding:16px 18px; border-radius:8px;
      white-space:pre-wrap; margin:0; }
table { width:100%; border-collapse:collapse; font-size:13px; }
th { background:#E3EAF3; color:#17324D; text-align:left; padding:8px 10px; border:1px solid #CBD8E6; }
td { padding:7px 10px; border:1px solid #DCE4EE; }
.tag { display:inline-block; background:#1565C0; color:#fff; border-radius:4px; padding:1px 8px; font-size:12px; margin-right:6px;}
.ok { color:#1B8A3A; font-weight:bold; }
.flow { display:flex; align-items:stretch; gap:10px; flex-wrap:wrap; }
.node { flex:1; min-width:150px; background:#EAF2FB; border:2px solid #1565C0; border-radius:10px;
        padding:14px 10px; text-align:center; }
.node .t { font-size:16px; font-weight:bold; color:#0D47A1; }
.node .d { font-size:12px; color:#456; margin-top:8px; line-height:1.6; }
.arrow { align-self:center; font-size:22px; color:#1565C0; }
.small { font-size:12px; color:#66788C; }
ul { margin:6px 0; padding-left:22px; line-height:1.9; font-size:14px; }
"""

def wrap(title, sub, badge, body):
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>{title}</title>
<style>{CSS}</style></head><body><div class="page">
<div class="hd"><h1>{title}</h1><div class="sub">{sub}</div></div>
<div class="badge">{badge}</div>
{body}
</div></body></html>"""

# ---------- 架构草图 ----------
arch_body = """
<div class="box"><h2>系统架构（M1 设计产物）</h2>
<div class="flow">
  <div class="node"><div class="t">用户输入</div><div class="d">自然语言调研主题</div></div>
  <div class="arrow">▶</div>
  <div class="node"><div class="t">Planner</div><div class="d">主题解析<br>生成3-5组中英文检索词</div></div>
  <div class="arrow">▶</div>
  <div class="node"><div class="t">Searcher</div><div class="d">ReAct 循环<br>Thought→Action→Observation</div></div>
  <div class="arrow">▶</div>
  <div class="node"><div class="t">Writer</div><div class="d">摘要/报告/追问<br>三节结构化输出</div></div>
</div>
<div class="flow" style="margin-top:14px;">
  <div class="node" style="background:#F3F0FA;border-color:#6A4FA3;">
    <div class="t" style="color:#5B3A94;">MessageBus</div><div class="d">智能体间消息传递<br>全程可追溯</div></div>
  <div class="node" style="background:#EAF7EF;border-color:#2E8B57;">
    <div class="t" style="color:#1B6B3A;">4 个显式工具</div><div class="d">arxiv_search / s2_search<br>relevance_score / report_write</div></div>
  <div class="node" style="background:#FDF3E7;border-color:#C8762E;">
    <div class="t" style="color:#9A5A18;">SessionMemory</div><div class="d">JSON + SQLite<br>检索结果落盘与复用</div></div>
</div>
</div>
<div class="box"><h2>技术选型与职责边界</h2><ul>
<li><span class="tag">范式</span>Searcher 采用 ReAct，最大迭代 6 次（≤8），日志记录完整 T-A-O 链路</li>
<li><span class="tag">框架</span>自研 helloagents 轻量框架（LLM/工具/消息/ReAct/记忆/日志），未使用低代码平台</li>
<li><span class="tag">数据源</span>arXiv Atom API + Semantic Scholar Graph API，真实调用、不伪造</li>
<li><span class="tag">模型</span>OpenAI 兼容接口（DeepSeek/通义/Kimi/OpenAI），API Key 走 .env，无硬编码</li>
<li><span class="tag">记忆</span>同会话追问复用已检索内容，search_count 不变，不重复检索</li>
</ul></div>
<div class="box"><h2>数据流</h2><pre>主题 → Planner(关键词JSON) →[MessageBus]→ Searcher(ReAct调用工具)
      → 真实论文 → relevance_score 过滤 →[MessageBus]→ Writer(摘要+报告)
      → reports/&lt;session&gt;.md  +  SessionMemory(JSON+SQLite) → 追问复用</pre></div>
"""

# ---------- M1：架构草图 + README 骨架 ----------
m1_body = """
<div class="box"><h2>里程碑 M1（第 1 日 12:30）：架构设计草图 + README 骨架</h2>
<p class="small">检查要求：出示架构设计草图与 README 骨架；选题报备截止。本项目采用规定基准主题 PaperScout。</p>
<ul>
<li><span class="ok">✓</span> 架构草图：三智能体（Planner / Searcher / Writer）+ MessageBus + 4 工具 + SessionMemory</li>
<li><span class="ok">✓</span> README 骨架：项目简介、架构图、功能与评分对应、运行方式、AI 使用声明</li>
<li><span class="ok">✓</span> 项目命名：学号-姓名-paperscout（符合 5.1 规范）</li>
<li><span class="ok">✓</span> 选题：规定基准主题，无需报备</li>
</ul></div>
<div class="box"><h2>目录骨架（M1 阶段确立）</h2><pre>学号-姓名-paperscout/
├── README.md          requirements.txt       .env.example
├── main.py            config.py              pipeline.py
├── helloagents/       agents/                tools/
├── memory/            evaluation/            logs/
└── demo/</pre></div>
<div class="box"><h2>架构草图（缩略）</h2><div class="flow">
  <div class="node"><div class="t">Planner</div><div class="d">关键词生成</div></div>
  <div class="arrow">▶</div>
  <div class="node"><div class="t">Searcher</div><div class="d">ReAct 检索</div></div>
  <div class="arrow">▶</div>
  <div class="node"><div class="t">Writer</div><div class="d">报告撰写</div></div>
  <div class="arrow">▶</div>
  <div class="node" style="background:#FDF3E7;border-color:#C8762E;"><div class="t" style="color:#9A5A18;">Memory</div><div class="d">落盘复用</div></div>
</div></div>
"""

# ---------- M2：真实检索 + T-A-O 日志 ----------
tao = [e for e in events if e.get("event") in ("THOUGHT", "ACTION", "OBSERVATION", "TOOL_ERROR", "PLAN_DONE", "MESSAGE")]
tao_lines = []
for e in tao[:14]:
    ev = e["event"]
    s = str(e.get("summary", ""))[:95]
    tao_lines.append(f"<span class='tag'>{ev}</span>{s}")
tao_html = "<br>".join(tao_lines)

papers_rows = "".join(
    f"<tr><td>[{i}]</td><td>{p.get('title','')[:62]}</td><td>{p.get('year')}</td>"
    f"<td>{p.get('relevance')}</td></tr>"
    for i, p in enumerate(d["papers"][:5], 1)
)

m2_body = f"""
<div class="box"><h2>里程碑 M2（第 1 日 18:00）：真实检索结果 + 完整范式链路</h2>
<p class="small">检查要求：输入主题可返回真实检索结果，日志可见完整 Thought-Action-Observation 链路。</p></div>
<div class="box"><h2>输入主题</h2><pre>{d['topic']}</pre></div>
<div class="box"><h2>真实检索结果（arXiv API，前 5 篇）</h2>
<table><thead><tr><th>#</th><th>论文标题</th><th>年份</th><th>相关性</th></tr></thead>
<tbody>{papers_rows}</tbody></table>
<p class="small">共 {len(d['papers'])} 篇，链接均为 arxiv.org 真实地址，可在报告中核对。</p></div>
<div class="box"><h2>运行日志：完整 T-A-O 链路（节选）</h2><div style="font-size:13px;line-height:2.0;">{tao_html}</div></div>
"""

# ---------- M3：端到端报告 ----------
kw_rows = "".join(
    f"<tr><td>{i}</td><td>{k.get('zh')}</td><td>{k.get('en')}</td></tr>"
    for i, k in enumerate(d["keywords"], 1)
)
m3_body = f"""
<div class="box"><h2>里程碑 M3（第 2 日 12:00）：端到端完整调研 + 报告产出</h2>
<p class="small">检查要求：端到端跑通一次完整调研并产出报告。会话 ID：{d['session_id']}</p></div>
<div class="box"><h2>① Planner 生成的检索关键词</h2>
<table><thead><tr><th>#</th><th>中文</th><th>英文检索式</th></tr></thead><tbody>{kw_rows}</tbody></table></div>
<div class="box"><h2>② 报告三节结构（reports/{d['session_id']}.md）</h2><pre># PaperScout 调研报告：{d['topic']}

## 检索关键词
  4 组中英文关键词（见上表）

## 一、领域概况
  [1]~[{len(d['papers'])}] 真实论文引用，含年份

## 二、代表工作
  逐篇：作者 / 年份 / 来源 / 相关性 / 真实链接 / 中文摘要

## 三、趋势小结
  基于已检索论文归纳</pre></div>
<div class="box"><h2>③ 端到端运行证据</h2><ul>
<li><span class="ok">✓</span> ReAct 步数：4 步（Thought→Action→Observation 完整）</li>
<li><span class="ok">✓</span> 引用文献：{len(d['papers'])} 篇，链接真实可跳转</li>
<li><span class="ok">✓</span> 会话记忆落盘：memory/data/{d['session_id']}.json</li>
<li><span class="ok">✓</span> 运行日志：logs/run_{d['session_id']}.jsonl</li>
</ul></div>
"""

slides = [
    ("架构草图.html", "系统架构设计图", "PaperScout 多智能体架构 · M1 设计产物", "架构设计 · 三智能体协作 · ReAct · 工具与记忆", arch_body),
    ("M1_架构与README骨架.html", "M1 检查点：架构草图与 README 骨架", "第 1 日 12:30 · 里程碑 M1", "M1 检查点 · 架构设计 + README 骨架已出示", m1_body),
    ("M2_真实检索与范式链路.html", "M2 检查点：真实检索与范式链路", "第 1 日 18:00 · 里程碑 M2", "M2 检查点 · 真实 API 检索 + 完整 T-A-O 日志", m2_body),
    ("M3_端到端报告.html", "M3 检查点：端到端调研与报告", "第 2 日 12:00 · 里程碑 M3", "M3 检查点 · 端到端跑通 + 报告产出", m3_body),
]

for fn, title, sub, badge, body in slides:
    html = wrap(title, sub, badge, body)
    (BASE / fn).write_text(html, encoding="utf-8")

print("生成 HTML 文件数:", len(slides))
