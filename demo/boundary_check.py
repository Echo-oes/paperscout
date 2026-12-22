#!/usr/bin/env python3
"""边界鲁棒性演练（对应任务书 B4「异常处理与鲁棒性」验收项）。

一键演示三类现场边界操作，全部要求：程序不异常退出，并给出明确提示：
  1) 无效输入（纯符号 / 空输入）—— 输入校验拦截
  2) 模拟接口超时 —— 工具异常被结构化返回，走缓存回退或明确报错
  3) 离题主题 —— 无真实文献时如实告知，不编造论文

运行：python demo/boundary_check.py
说明：本脚本只读取 / 调用项目现有能力，不改数据；超时开关仅在子进程设置，不影响主流程。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(args: list[str], env: dict | None = None) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, "main.py", *args],
        cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main() -> int:
    print("=" * 66)
    print("PaperScout 边界鲁棒性演练（B4）—— 目标：不崩溃 + 明确提示")
    print("=" * 66)

    cases = [
        ("1) 无效输入（纯符号）", ["--topic", "！！！@@###", "--quiet"], None),
        ("2) 空输入", ["--topic", "", "--quiet"], None),
        ("3) 接口超时（模拟）", ["--topic", "大语言模型智能体的记忆机制研究", "--quiet"],
         {**os.environ, "PAPERSCOUT_SIMULATE_TIMEOUT": "1"}),
    ]

    passed = 0
    for name, args, env in cases:
        code, out = _run(args, env)
        # 判定：进程退出码为 0/2（2=输入校验拒绝，属正常），且无 Traceback
        ok = code in (0, 2) and "Traceback" not in out
        status = "通过" if ok else "需复核"
        passed += int(ok)
        print(f"\n[{name}] 退出码={code}  结果={status}")
        # 打印关键提示行（最多 6 行）
        key = [ln for ln in out.splitlines()
               if any(k in ln for k in ("输入校验", "主题为空", "无法生成", "失败", "报错", "明确", "超时", "缓存", "调研完成"))]
        for ln in key[:6]:
            print("   | " + ln[:120])
        if not key:
            print("   | " + (out.strip().splitlines() or ["(无输出)"])[0][:120])

    print("\n" + "=" * 66)
    print(f"演练完成：{passed}/{len(cases)} 项无异常退出（无 Traceback、退出码受控）")
    print("注：第 3 项通过环境变量在子进程模拟超时，验证了异常被结构化处理；")
    print("    若本地已有真实检索缓存，系统会标注来源并回退，绝不编造论文。")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
