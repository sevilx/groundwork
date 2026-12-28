#!/usr/bin/env python3
"""Objective verifier for examples/02-ops-automation (pure stdlib)."""
from __future__ import annotations

import argparse
import csv
import sys
from decimal import Decimal
from pathlib import Path

EXPECTED_HEADER = ["order_id", "date", "customer", "amount", "status"]
EXPECTED_CLEAN_IDS = ["ORD-1001", "ORD-1003", "ORD-1002"]
EXPECTED_CLEAN_TOTAL = Decimal("250.30")
EXPECTED_ANOMALY_IDS = {"ORD-1004", "ORD-1005", "ORD-1006"}


def verify_outputs(clean_path: Path, anomalies_path: Path) -> list[str]:
    errors: list[str] = []
    if not clean_path.is_file():
        return [f"缺少清洗结果文件：{clean_path}"]
    if not anomalies_path.is_file():
        return [f"缺少异常隔离文件：{anomalies_path}"]

    with clean_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != EXPECTED_HEADER:
        errors.append(f"表头不匹配：期望 {EXPECTED_HEADER}，实际 {rows[0] if rows else []}")
        return errors

    body = rows[1:]
    got_ids = [r[0] for r in body]
    if got_ids != EXPECTED_CLEAN_IDS:
        errors.append(f"清洗结果顺序或条目不符：期望 {EXPECTED_CLEAN_IDS}，实际 {got_ids}")

    # Verify normalized date on ORD-1002
    for r in body:
        if r[0] == "ORD-1002" and r[1] != "2026-11-03":
            errors.append(f"ORD-1002 日期未标准化为 2026-11-03，实际为 {r[1]!r}")

    try:
        total = sum((Decimal(r[3]) for r in body), Decimal("0.00"))
        if total != EXPECTED_CLEAN_TOTAL:
            errors.append(f"高精度金额合计不符：期望 {EXPECTED_CLEAN_TOTAL}，实际 {total}")
    except Exception as exc:
        errors.append(f"金额解析失败：{exc}")

    with anomalies_path.open(encoding="utf-8", newline="") as f:
        arows = list(csv.DictReader(f))
    got_anomalies = {r.get("order_id", "") for r in arows}
    if not EXPECTED_ANOMALY_IDS.issubset(got_anomalies):
        errors.append(f"异常隔离不完整：期望包含 {sorted(EXPECTED_ANOMALY_IDS)}，实际 {sorted(got_anomalies)}")

    return errors


def self_check() -> int:
    raw = Path(__file__).resolve().parent / "orders_raw.csv"
    with raw.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != EXPECTED_HEADER or len(rows) != 9:
        print(f"SELF-CHECK FAIL: unexpected raw CSV layout (rows={len(rows)})")
        return 1
    print("SELF-CHECK PASS (examples/02-ops-automation): raw fixture intact (8 data rows + header).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", type=Path, help="清洗后 CSV 路径")
    parser.add_argument("--anomalies", type=Path, help="异常隔离 CSV 路径")
    parser.add_argument("--self-check", action="store_true", help="仅验证演练场原始素材完整性")
    args = parser.parse_args()

    if args.self_check:
        return self_check()
    if not args.clean or not args.anomalies:
        parser.error("请提供 --clean 与 --anomalies，或使用 --self-check")
    errors = verify_outputs(args.clean, args.anomalies)
    if errors:
        print("VERIFY FAIL (examples/02-ops-automation):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("VERIFY PASS (examples/02-ops-automation): header, order, precision total, and anomaly quarantine all passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
