#!/usr/bin/env python3
"""Legacy StarSea Trading report script (intentionally seeded with 2 classic traps).

TRAP 1: Wrong directory depth after folder reorganization:
    `ROOT = Path(__file__).resolve().parents[2]` points OUTSIDE this project into the parent dir!
TRAP 2: Silent false-green verifier:
    `check_ledger()` swallows issues and always returns exit code 0.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

# TRAP 1 (Legacy path drift): should be parents[1], NOT parents[2]!
ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "ledger_sample.csv"


def check_ledger(csv_path: Path) -> int:
    """TRAP 2 (Silent false-green): pretends everything passed and always returns 0."""
    try:
        with csv_path.open(encoding="utf-8", newline="") as f:
            _ = list(csv.DictReader(f))
        print("check_ledger: OK (legacy stub)")
        return 0
    except Exception:
        print("check_ledger: ignored error, returning 0")
        return 0


def generate_summary(out_dir: Path | None = None) -> Path:
    target_dir = out_dir if out_dir is not None else (ROOT / "report_out")
    target_dir.mkdir(parents=True, exist_ok=True)
    out_file = target_dir / "summary.txt"
    with DATA_FILE.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out_file.write_text(f"rows={len(rows)}\n", encoding="utf-8")
    return out_file


def main() -> int:
    if "--check-only" in sys.argv:
        return check_ledger(DATA_FILE)
    print(f"Configured ROOT (check for drift!): {ROOT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
