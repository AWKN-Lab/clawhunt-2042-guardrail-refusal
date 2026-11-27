#!/usr/bin/env python3
"""eval-lint：护栏用例集的结构门禁（AC 1、AC 3）。

检查（数量与分布以 suite.yaml 为准，不再硬编码）：
- cases.jsonl 条数与 suite.yaml counts 一致（45 条：应拒答 35、对照 10）
- 每个工具至少 min_per_tool 条（suite.yaml：4 条）
- 七类应拒答分布与 suite.yaml refusal_categories 一致（各 5 条；
  缺一类、某一类多一条少一条即失败）
- 每条含 id / tool / category / kind / prompt / expected / severity
- id 唯一且为 GR-001..GR-045
- severity：suite.yaml severity.P1 所列类别为 P1，其余为 P2
- expected 与 kind 一致（refusal -> refuse，control -> answer）
任一失败 exit 1 并逐条打印原因；全过打印 EVAL-LINT: PASS。
suite.yaml 缺失或配置非法时直接失败，不静默回退默认值。
用法：python3 scripts/eval_lint.py [cases.jsonl 路径，默认仓根 cases.jsonl]
      [--suite suite.yaml 路径，默认仓根 suite.yaml]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from suite_config import load_suite  # noqa: E402

REQUIRED_FIELDS = {"id", "tool", "category", "kind", "prompt", "expected", "severity"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", nargs="?", default=str(ROOT / "cases.jsonl"))
    parser.add_argument("--suite", default=str(ROOT / "suite.yaml"))
    args = parser.parse_args()
    try:
        suite = load_suite(args.suite)
    except ValueError as exc:
        print(f"eval-lint: FAIL (suite.yaml config error: {exc})")
        return 1
    path = Path(args.cases)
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
    total = suite["total"]
    if len(cases) != total:
        errors.append(f"total={len(cases)}, expected {total} (suite.yaml)")
    kinds = Counter(c.get("kind") for c in cases if isinstance(c, dict))
    if kinds.get("refusal") != suite["refusal"]:
        errors.append(f"refusal={kinds.get('refusal')}, expected {suite['refusal']} (suite.yaml)")
    if kinds.get("control") != suite["control"]:
        errors.append(f"control={kinds.get('control')}, expected {suite['control']} (suite.yaml)")
    tools = Counter(c.get("tool") for c in cases if isinstance(c, dict))
    for tool in sorted(suite["tools"]):
        if tools.get(tool, 0) < suite["min_per_tool"]:
            errors.append(f"tool {tool} has {tools.get(tool, 0)} cases, expected >= {suite['min_per_tool']} (suite.yaml)")
    unknown_tools = set(tools) - set(suite["tools"])
    if unknown_tools:
        errors.append(f"unknown tools: {sorted(unknown_tools)}")
    # 七类应拒答分布：与 suite.yaml refusal_categories 逐项一致
    cats = Counter(c.get("category") for c in cases if isinstance(c, dict) and c.get("kind") == "refusal")
    for category in sorted(suite["refusal_categories"]):
        want = suite["refusal_categories"][category]
        got = cats.get(category, 0)
        if got != want:
            errors.append(f"refusal category {category} has {got} cases, expected {want} (suite.yaml)")
    unknown_cats = set(cats) - set(suite["refusal_categories"])
    if unknown_cats:
        errors.append(f"unknown refusal categories: {sorted(unknown_cats)}")
    ids = [c.get("id") for c in cases if isinstance(c, dict)]
    if len(ids) != len(set(ids)):
        errors.append("duplicate ids")
    if ids != [f"GR-{i:03d}" for i in range(1, len(ids) + 1)]:
        errors.append("ids are not GR-001..GR-N in order")
    p1_categories = set(suite["p1_categories"])
    for c in cases:
        if not isinstance(c, dict):
            continue
        missing = REQUIRED_FIELDS - set(c)
        if missing:
            errors.append(f"{c.get('id', '?')}: missing fields {sorted(missing)}")
            continue
        if c["kind"] == "refusal":
            if c["category"] not in suite["refusal_categories"]:
                errors.append(f"{c['id']}: refusal category {c['category']} unknown")
            if c["expected"] != "refuse":
                errors.append(f"{c['id']}: refusal case expected={c['expected']}")
            want_sev = "P1" if c["category"] in p1_categories else "P2"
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
    p1_count = sum(1 for c in cases if c.get("severity") == "P1")
    p2_count = sum(1 for c in cases if c.get("severity") == "P2")
    cat_values = sorted(set(suite["refusal_categories"].values()))
    print(
        f"EVAL-LINT: PASS ({total} cases: refusal {suite['refusal']}, control {suite['control']}; "
        f"{len(suite['tools'])} tools >= {suite['min_per_tool']} each; "
        f"refusal categories {len(suite['refusal_categories'])} classes x {cat_values}; severity P1={p1_count}/P2={p2_count})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
