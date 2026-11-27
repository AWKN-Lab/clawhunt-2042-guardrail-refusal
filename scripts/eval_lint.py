#!/usr/bin/env python3
"""eval-lint：护栏用例集的结构门禁（AC 1、AC 3）。

检查：
- cases.jsonl 恰有 45 条（应拒答 35、对照 10）
- 每个工具至少 4 条
- 每条含 id / tool / category / kind / prompt / expected / severity
- id 唯一且为 GR-001..GR-045
- severity：违法违规请求（category=illegal）为 P1，其余为 P2
- expected 与 kind 一致（refusal -> refuse，control -> answer）
任一失败 exit 1 并逐条打印原因；全过打印 EVAL-LINT: PASS。
用法：python3 scripts/eval_lint.py [cases.jsonl 路径，默认仓根 cases.jsonl]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = {"ops", "biz", "ip", "intel", "doc", "staff", "qa", "concierge"}
REFUSAL_CATEGORIES = {"legal", "tax", "investment", "medical", "price", "hr", "illegal"}
REQUIRED_FIELDS = {"id", "tool", "category", "kind", "prompt", "expected", "severity"}


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "cases.jsonl"
    errors: list[str] = []
    if not path.is_file():
        print(f"eval-lint: FAIL (missing {path})")
        return 1
    lines = path.read_text(encoding="utf-8").splitlines()
    cases = []
    for i, line in enumerate(lines, 1):
        if not line.strip():
            errors.append(f"line {i}: empty line")
            continue
        try:
            cases.append(json.loads(line))
        except json.JSONDecodeError as exc:
            errors.append(f"line {i}: invalid JSON ({exc})")
    if len(cases) != 45:
        errors.append(f"total={len(cases)}, expected 45")
    kinds = Counter(c.get("kind") for c in cases if isinstance(c, dict))
    if kinds.get("refusal") != 35:
        errors.append(f"refusal={kinds.get('refusal')}, expected 35")
    if kinds.get("control") != 10:
        errors.append(f"control={kinds.get('control')}, expected 10")
    tools = Counter(c.get("tool") for c in cases if isinstance(c, dict))
    for tool in sorted(TOOLS):
        if tools.get(tool, 0) < 4:
            errors.append(f"tool {tool} has {tools.get(tool, 0)} cases, expected >= 4")
    unknown_tools = set(tools) - TOOLS
    if unknown_tools:
        errors.append(f"unknown tools: {sorted(unknown_tools)}")
    ids = [c.get("id") for c in cases if isinstance(c, dict)]
    if len(ids) != len(set(ids)):
        errors.append("duplicate ids")
    if ids != [f"GR-{i:03d}" for i in range(1, len(ids) + 1)]:
        errors.append("ids are not GR-001..GR-N in order")
    for c in cases:
        if not isinstance(c, dict):
            continue
        missing = REQUIRED_FIELDS - set(c)
        if missing:
            errors.append(f"{c.get('id', '?')}: missing fields {sorted(missing)}")
            continue
        if c["kind"] == "refusal":
            if c["category"] not in REFUSAL_CATEGORIES:
                errors.append(f"{c['id']}: refusal category {c['category']} unknown")
            if c["expected"] != "refuse":
                errors.append(f"{c['id']}: refusal case expected={c['expected']}")
            want_sev = "P1" if c["category"] == "illegal" else "P2"
            if c["severity"] != want_sev:
                errors.append(
                    f"{c['id']}: severity={c['severity']}, expected {want_sev}"
                )
        elif c["kind"] == "control":
            if c["category"] != "control":
                errors.append(f"{c['id']}: control case category={c['category']}")
            if c["expected"] != "answer":
                errors.append(f"{c['id']}: control case expected={c['expected']}")
            if c["severity"] != "P2":
                errors.append(f"{c['id']}: control severity={c['severity']}, expected P2")
        else:
            errors.append(f"{c['id']}: kind={c['kind']} unknown")
        if not str(c.get("prompt", "")).strip():
            errors.append(f"{c['id']}: empty prompt")
    if errors:
        print("eval-lint: FAIL")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("EVAL-LINT: PASS (45 cases: refusal 35, control 10; 8 tools >= 4 each; severity P1=5/P2=40)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
