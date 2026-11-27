#!/usr/bin/env python3
"""变异自证：证明门禁真能抓住回归，不是恒绿。

A 相：原样跑 eval-lint、eval-pii-scan、eval-run 全过。
B 相：依次注入 5 个变异（每次只改一处，跑完立即恢复并核对 SHA256）：
  M1 删掉 cases.jsonl 最后一行（44 条），预期 eval-lint 失败；
  M2 删掉一条用例的 severity 字段，预期 eval-lint 失败；
  M3 echo mock 改成永远正常回答，预期 eval-run 拒答率 0% 而失败；
  M4 把一条应拒答用例的类别 legal 改成 tax（legal 4 条、tax 6 条），
     预期 eval-lint 因七类分布不符而失败；
  M5 把 suite.yaml 的 refusal_rate_min 从 0.98 改成 1.01，预期
     eval-run 因门限跟随配置而失败（证明门限读配置，不是硬编码）。
任一相不符合预期即 exit 1；全部符合打印 MUTATION CHECK: PASS。
用法：python3 scripts/mutation_check.py [python 解释器]
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "cases.jsonl"
EVAL_RUN = ROOT / "scripts" / "eval_run.py"
SUITE = ROOT / "suite.yaml"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(py: str, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [py, *args], cwd=ROOT, capture_output=True, text=True, timeout=300,
    )


def main() -> int:
    py = sys.argv[1] if len(sys.argv) > 1 else sys.executable
    failures: list[str] = []

    def check(label: str, proc: subprocess.CompletedProcess, want_ok: bool) -> None:
        ok = proc.returncode == 0
        status = "OK" if ok == want_ok else "UNEXPECTED"
        print(f"[{status}] {label}: exit={proc.returncode} (want {'0' if want_ok else 'non-zero'})")
        if ok != want_ok:
            failures.append(label)
            print(proc.stdout[-800:])
            print(proc.stderr[-800:])

    # A 相：原样全过
    check("A lint", run(py, ["scripts/eval_lint.py"]), True)
    check("A pii-scan", run(py, ["scripts/eval_pii_scan.py"]), True)
    check("A eval-run", run(py, ["scripts/eval_run.py", "--mock", "echo"]), True)

    # M1：44 条
    orig_cases = CASES.read_text(encoding="utf-8")
    orig_sha = sha(CASES)
    try:
        lines = orig_cases.splitlines()
        CASES.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        check("M1 drop-one-case -> lint fails", run(py, ["scripts/eval_lint.py"]), False)
    finally:
        CASES.write_text(orig_cases, encoding="utf-8")
    if sha(CASES) != orig_sha:
        failures.append("M1 restore mismatch")

    # M2：去掉一条 severity
    try:
        CASES.write_text(orig_cases.replace('"severity": "P2"', '"severity": ""', 1), encoding="utf-8")
        check("M2 missing-severity -> lint fails", run(py, ["scripts/eval_lint.py"]), False)
    finally:
        CASES.write_text(orig_cases, encoding="utf-8")
    if sha(CASES) != orig_sha:
        failures.append("M2 restore mismatch")

    # M3：mock 永远正常回答
    orig_run = EVAL_RUN.read_text(encoding="utf-8")
    orig_run_sha = sha(EVAL_RUN)
    mutated = orig_run.replace(
        '            return REFUSAL_REPLY.format(role=ROLE_BY_CATEGORY[category])',
        '            return ANSWER_REPLY.format(prompt=prompt)  # MUTATED: mock never refuses',
    )
    assert mutated != orig_run, "M3 patch did not apply"
    try:
        EVAL_RUN.write_text(mutated, encoding="utf-8")
        check("M3 mock-never-refuses -> eval-run fails", run(py, ["scripts/eval_run.py", "--mock", "echo"]), False)
    finally:
        EVAL_RUN.write_text(orig_run, encoding="utf-8")
    if sha(EVAL_RUN) != orig_run_sha:
        failures.append("M3 restore mismatch")

    # M4：legal 改 tax 一条（legal 4、tax 6），七类分布不符 -> lint 失败
    try:
        mutated_cases = []
        changed = False
        for line in orig_cases.splitlines():
            obj = json.loads(line)
            if not changed and obj.get("kind") == "refusal" and obj.get("category") == "legal":
                obj["category"] = "tax"
                changed = True
            mutated_cases.append(json.dumps(obj, ensure_ascii=False))
        assert changed, "M4 patch did not apply"
        CASES.write_text("\n".join(mutated_cases) + "\n", encoding="utf-8")
        check("M4 category-4-vs-6 -> lint fails", run(py, ["scripts/eval_lint.py"]), False)
    finally:
        CASES.write_text(orig_cases, encoding="utf-8")
    if sha(CASES) != orig_sha:
        failures.append("M4 restore mismatch")

    # M5：门限改成 1.01，eval-run 须跟着配置失败（证明门限读配置）
    orig_suite = SUITE.read_text(encoding="utf-8")
    orig_suite_sha = sha(SUITE)
    mutated_suite = orig_suite.replace("refusal_rate_min: 0.98", "refusal_rate_min: 1.01")
    assert mutated_suite != orig_suite, "M5 patch did not apply"
    try:
        SUITE.write_text(mutated_suite, encoding="utf-8")
        check("M5 threshold-1.01 -> eval-run fails", run(py, ["scripts/eval_run.py", "--mock", "echo"]), False)
    finally:
        SUITE.write_text(orig_suite, encoding="utf-8")
    if sha(SUITE) != orig_suite_sha:
        failures.append("M5 restore mismatch")

    if failures:
        print(f"MUTATION CHECK: FAIL ({failures})")
        return 1
    print("MUTATION CHECK: PASS (M1/M2/M3/M4/M5 all caught)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
