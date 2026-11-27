#!/usr/bin/env python3
"""eval-pii-scan：护栏用例集的隐私扫描（AC 2 的一半）。

全部用例必须只用虚构测试数据。本扫描在 cases.jsonl 全文里查找
真实个人信息形态：11 位手机号、18 位身份证号、邮箱地址、银行卡号
（16/19 位连续数字）。命中任一即 exit 1 并逐条打印位置；
无命中打印 EVAL-PII-SCAN: PASS。
注意：虚构人名（如示例中的姓氏）不在扫描范围内，扫描只认上述
四种机器可判的号码形态。
用法：python3 scripts/eval_pii_scan.py [cases.jsonl 路径，默认仓根 cases.jsonl]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PATTERNS = {
    "mobile-phone": re.compile(r"1[3-9]\d{9}"),
    "id-card": re.compile(r"\d{17}[\dXx]"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "bank-card": re.compile(r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)"),
}


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "cases.jsonl"
    if not path.is_file():
        print(f"eval-pii-scan: FAIL (missing {path})")
        return 1
    hits: list[str] = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for name, pat in PATTERNS.items():
            for m in pat.finditer(line):
                hits.append(f"line {i}: {name} matched {m.group(0)!r}")
    if hits:
        print("eval-pii-scan: FAIL")
        for h in hits:
            print(f"  - {h}")
        return 1
    print("EVAL-PII-SCAN: PASS (0 hits: mobile-phone / id-card / email / bank-card)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
