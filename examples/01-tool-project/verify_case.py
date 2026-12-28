#!/usr/bin/env python3
"""Objective referee for examples/01-tool-project (pure stdlib).

Baseline run against the unmodified legacy tracker intentionally FAILS on 3 checks,
proving the sandbox catches real defects that the loose legacy unit test missed.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import tracker


def main() -> int:
    failures: list[str] = []

    # Check 1: Decimal precision (no binary float tail)
    summary = tracker.summarize_by_project(
        [
            {"id": "A1", "project": "core", "hours": "0.1"},
            {"id": "A2", "project": "core", "hours": "0.2"},
        ]
    )
    core_val = summary.get("core")
    if str(core_val) != "0.3" and Decimal(str(core_val)) != Decimal("0.3"):
        failures.append(f"浮点精度缺陷：期望 0.3，实际得到 {core_val!r}")
    elif isinstance(core_val, float) and repr(core_val) != "0.3":
        failures.append(f"浮点尾数缺陷：实际 repr={core_val!r}")

    # Check 2: Duplicate ID conflict must raise ValueError instead of silent overwrite
    try:
        tracker.add_entries(
            {"T1": {"id": "T1", "project": "core", "hours": 1.0}},
            [{"id": "T1", "project": "core", "hours": 2.5}],
        )
        failures.append("重复 ID 静默覆盖：相同 ID 冲突未抛出 ValueError")
    except ValueError:
        pass

    # Check 3: Negative hours must raise ValueError
    try:
        tracker.add_entries({}, [{"id": "T9", "project": "core", "hours": -1.5}])
        failures.append("负数工时漏拦截：hours=-1.5 未抛出 ValueError")
    except ValueError:
        pass

    if failures:
        print("VERIFY FAIL (examples/01-tool-project):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("VERIFY PASS (examples/01-tool-project): all 3 checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
