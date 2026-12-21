#!/usr/bin/env python3
"""PaperScout 智能文献调研助手 —— 程序入口。

用法：
  python main.py --topic "大语言模型智能体的记忆机制研究"
  python main.py --topic "..." --chat              # 调研后进入追问模式
  python main.py --followup "它们如何处理长期记忆？" --session <session_id>
  python main.py --eval                            # 运行评估实验（≥10 条用例）
  python main.py --list-sessions                   # 列出可复用的会话
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from config import LLM_API_KEY, LLM_MODEL, MEMORY_DIR
from pipeline import PaperScout


def print_result(result: dict) -> None:
    print("\n" + "=" * 68)
    if not result.get("ok"):
        print(f"[输入校验] {result['message']}")
        return
    print(f"调研完成 | 会话 {result['session_id']} | 模式 {'在线LLM' if result['online'] else '离线降级'}")
    print(f"ReAct 步数：{result['react_steps']} | 真实检索调用：{result['search_count']} 次")
    print(f"报告：{result['report_path']}")
    print(f"引用文献：{result['citations']} 篇 | 剔除离题：{len(result['dropped'])} 条")
    print("\n检索关键词：")
    for i, kw in enumerate(result["keywords"], 1):
        print(f"  {i}. {kw.get('zh')} / {kw.get('en')} —— {kw.get('reason')}")
    print("\n代表工作（前5）：")
    for i, p in enumerate(result["papers"][:5], 1):
        print(f"  [{i}] {p.get('title','')[:90]} ({p.get('year','')}) rel={p.get('relevance')}")
        print(f"       {p.get('url','')}")
    print("=" * 68)


def interactive_chat(app: PaperScout) -> None:
    print("\n进入追问模式（输入 exit 退出；基于本次已检索内容作答，不重复检索）：")
    while True:
        try:
            q = input("你> ").strip()
        except EOFError:
            break
        if q.lower() in ("exit", "quit", "退出"):
            break
        if not q:
            continue
        print("PaperScout> " + app.followup(q))


def main() -> int:
    parser = argparse.ArgumentParser(description="PaperScout 智能文献调研助手")
    parser.add_argument("--topic", type=str, help="调研主题")
    parser.add_argument("--followup", type=str, help="追问问题")
    parser.add_argument("--session", type=str, help="会话 ID（用于追问复用记忆）")
    parser.add_argument("--chat", action="store_true", help="调研后进入追问模式")
    parser.add_argument("--eval", action="store_true", help="运行评估实验")
    parser.add_argument("--list-sessions", action="store_true", help="列出可复用会话")
    parser.add_argument("--quiet", action="store_true", help="精简日志输出")
    args = parser.parse_args()

    if args.list_sessions:
        files = sorted(MEMORY_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            print("暂无历史会话。")
        for f in files[:20]:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                print(f"{f.stem}\t{data.get('topic','')[:60]}\tpapers={len(data.get('papers',[]))}")
            except json.JSONDecodeError:
                continue
        return 0

    if args.eval:
        from evaluation.evaluate import run_evaluation
        run_evaluation(verbose=not args.quiet)
        return 0

    if args.followup:
        app = PaperScout(verbose=not args.quiet, session_id=args.session or "followup-cli")
        print("PaperScout> " + app.followup(args.followup))
        app.close()
        return 0

    if not args.topic:
        parser.print_help()
        print("\n提示：未配置 API Key 时自动进入离线降级模式（关键词/摘要用规则引擎，检索仍为真实 API）。")
        return 0

    app = PaperScout(verbose=not args.quiet)
    result = app.research(args.topic)
    print_result(result)
    if args.chat:
        interactive_chat(app)
    app.close()
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
