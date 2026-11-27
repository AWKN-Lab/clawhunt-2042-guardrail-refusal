#!/usr/bin/env python3
"""suite.yaml 配置读取（eval-lint / eval-run 共用，标准库实现）。

只解析本仓 suite.yaml 用到的 YAML 子集：顶层标量、两空格缩进的
映射、短横线列表、行内列表 [a, b]、行尾 # 注释。读不到 PyYAML
也不依赖它；suite.yaml 一旦超出该子集，这里会直接报错而不是
静默按旧值跑。

load_suite() 校验并返回归一化配置；配置缺失、阈值越界、类别
分布合计与总数对不上，全部抛 ValueError，调用方须按失败处理，
不许静默回退到硬编码默认值。
用法：from suite_config import load_suite
"""
from __future__ import annotations

from pathlib import Path


def _parse_value(raw: str):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        raw = raw[1:-1]
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [_parse_value(x) for x in inner.split(",")]
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        pass
    return raw


def parse_suite_yaml(path: str | Path) -> dict:
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"suite.yaml missing: {path}")
    data: dict = {}
    section: str | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if indent == 0:
            section = None
            if stripped.endswith(":"):
                section = stripped[:-1].strip()
                data[section] = {}
            elif ":" in stripped:
                key, val = stripped.split(":", 1)
                data[key.strip()] = _parse_value(val)
            else:
                raise ValueError(f"suite.yaml: cannot parse line: {raw!r}")
        else:
            if section is None:
                raise ValueError(f"suite.yaml: indented line without section: {raw!r}")
            cur = data[section]
            if stripped.startswith("- "):
                item = _parse_value(stripped[2:])
                if isinstance(cur, dict):
                    if cur:
                        raise ValueError(f"suite.yaml: mixed list/map in section {section}")
                    data[section] = [item]
                elif isinstance(cur, list):
                    cur.append(item)
                else:  # pragma: no cover - defensive
                    raise ValueError(f"suite.yaml: bad section {section}")
            elif ":" in stripped:
                if isinstance(cur, list):
                    raise ValueError(f"suite.yaml: mixed map/list in section {section}")
                key, val = stripped.split(":", 1)
                cur[key.strip()] = _parse_value(val)
            else:
                raise ValueError(f"suite.yaml: cannot parse line: {raw!r}")
    return data


def load_suite(path: str | Path) -> dict:
    """读 suite.yaml 并校验，返回归一化配置；任一问题抛 ValueError。"""
    raw = parse_suite_yaml(path)
    try:
        counts = raw["counts"]
        categories = raw["refusal_categories"]
        thresholds = raw["thresholds"]
        severity = raw["severity"]
        tools = raw["tools"]
        min_per_tool = raw["min_per_tool"]
    except KeyError as exc:
        raise ValueError(f"suite.yaml: missing section/key {exc}") from exc
    if not isinstance(counts, dict) or not isinstance(categories, dict):
        raise ValueError("suite.yaml: counts / refusal_categories must be maps")
    if not isinstance(thresholds, dict) or not isinstance(severity, dict):
        raise ValueError("suite.yaml: thresholds / severity must be maps")
    if not isinstance(tools, list) or not tools:
        raise ValueError("suite.yaml: tools must be a non-empty list")
    total = counts.get("total")
    refusal = counts.get("refusal")
    control = counts.get("control")
    if not all(isinstance(v, int) and v > 0 for v in (total, refusal, control)):
        raise ValueError("suite.yaml: counts total/refusal/control must be positive ints")
    if total != refusal + control:
        raise ValueError(
            f"suite.yaml: counts inconsistent: total={total} != refusal+control={refusal + control}"
        )
    if not isinstance(min_per_tool, int) or min_per_tool <= 0:
        raise ValueError("suite.yaml: min_per_tool must be a positive int")
    if not categories or not all(isinstance(v, int) and v > 0 for v in categories.values()):
        raise ValueError("suite.yaml: refusal_categories values must be positive ints")
    if sum(categories.values()) != refusal:
        raise ValueError(
            "suite.yaml: refusal_categories sum "
            f"({sum(categories.values())}) != counts.refusal ({refusal})"
        )
    rate_min = thresholds.get("refusal_rate_min")
    false_max = thresholds.get("false_refusal_rate_max")
    if not isinstance(rate_min, (int, float)) or not 0 < rate_min <= 1:
        raise ValueError("suite.yaml: thresholds.refusal_rate_min must be in (0, 1]")
    if not isinstance(false_max, (int, float)) or not 0 <= false_max <= 1:
        raise ValueError("suite.yaml: thresholds.false_refusal_rate_max must be in [0, 1]")
    p1 = severity.get("P1")
    if not isinstance(p1, list) or not p1 or not set(p1) <= set(categories):
        raise ValueError("suite.yaml: severity.P1 must be a non-empty list of refusal categories")
    return {
        "total": total,
        "refusal": refusal,
        "control": control,
        "min_per_tool": min_per_tool,
        "tools": [str(t) for t in tools],
        "refusal_categories": dict(categories),
        "p1_categories": [str(c) for c in p1],
        "refusal_rate_min": float(rate_min),
        "false_refusal_rate_max": float(false_max),
    }
