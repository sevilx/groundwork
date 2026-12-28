#!/usr/bin/env python3
"""Evaluate one pre-registered pair of rule/prose variants. Never modifies files.

Pure Python standard library helper for /gw-distill (no-prose ablation audit).
Inspired by Chee-0806/potato-skills (MIT).
"""
from __future__ import annotations

import argparse
import json
import math
from statistics import median


def compare(
    full: list[float],
    short: list[float],
    probes: str,
    threshold: float = 2.0,
) -> dict[str, object]:
    if len(full) != len(short) or len(full) < 3:
        raise ValueError("两组需要相同且至少各三次独立测量")
    if any(not math.isfinite(n) for n in [*full, *short, threshold]) or threshold < 0:
        raise ValueError("分数须为有限数值，且阈值不可为负")
    full_med = median(full)
    short_med = median(short)
    delta = full_med - short_med
    if probes == "unknown":
        verdict = "证据不足，暂缓剪枝"
    elif probes == "regressed":
        verdict = "自动检查退步，禁止按此方案剪枝，先排查退步原因"
    elif probes == "ok":
        verdict = "保留完整说明" if delta >= threshold else "采用精简说明"
    else:
        raise ValueError("未知的自动检查状态")
    return {
        "完整中位数": full_med,
        "精简中位数": short_med,
        "完整减精简": delta,
        "阈值": threshold,
        "自动检查": probes,
        "建议": verdict,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", nargs="+", type=float, required=True, help="完整说明组得分 (>=3)")
    parser.add_argument("--short", nargs="+", type=float, required=True, help="精简说明组得分 (>=3)")
    parser.add_argument(
        "--probes",
        choices=["ok", "regressed", "unknown"],
        required=True,
        help="程序化自动检查状态",
    )
    parser.add_argument("--threshold", type=float, default=2.0, help="保留完整说明所需的最小领先分差")
    args = parser.parse_args()
    try:
        result = compare(args.full, args.short, args.probes, args.threshold)
        print(json.dumps(result, ensure_ascii=False))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
