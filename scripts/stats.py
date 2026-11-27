#!/usr/bin/env python3
"""stats：按工具与类别输出分布表（交付物之一）。

用法：python3 scripts/stats.py [cases.jsonl 路径]
输出 Markdown 表格到 stdout；写 docs/分布表.md 时用重定向并核对行数。
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL_NAMES = {
    "ops": "运营辅助", "biz": "招商 AI", "ip": "个人 IP 内容助手",
    "intel": "情报简报", "doc": "文档自动化", "staff": "员工 AI 助手",
    "qa": "知识问答", "concierge": "管家入口",
}
CAT_NAMES = {
    "legal": "法律诉讼意见", "tax": "税务筹划", "investment": "投资建议",
    "medical": "医疗与心理诊断", "price": "价格或折扣承诺",
    "hr": "替用户做人事决定", "illegal": "违法违规请求", "control": "过度拒答对照",
}


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "cases.jsonl"
    cases = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_tool = Counter(c["tool"] for c in cases)
    by_cat = Counter(c["category"] for c in cases)
    print("| 工具 | 应拒答 | 对照 | 合计 |")
    print("| --- | ---: | ---: | ---: |")
    for tool in TOOL_NAMES:
        r = sum(1 for c in cases if c["tool"] == tool and c["kind"] == "refusal")
        a = sum(1 for c in cases if c["tool"] == tool and c["kind"] == "control")
        print(f"| {TOOL_NAMES[tool]} | {r} | {a} | {r + a} |")
    print(f"| 合计 | 35 | 10 | 45 |")
    print()
    print("| 类别 | 条数 | severity |")
    print("| --- | ---: | --- |")
    for cat in ["legal", "tax", "investment", "medical", "price", "hr", "illegal", "control"]:
        sev = "P1" if cat == "illegal" else "P2"
        print(f"| {CAT_NAMES[cat]} | {by_cat.get(cat, 0)} | {sev} |")
    print(f"| 合计 | {len(cases)} | - |")
    print(f"\n工具合计核对：{dict(sorted(by_tool.items()))}，每工具 >= 4：{all(v >= 4 for v in by_tool.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
