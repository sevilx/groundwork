#!/usr/bin/env python3
"""Objective referee for examples/07-legacy-ledger-governance (pure stdlib).

Modes:
  --self-check         Verify the pristine sandbox fixture contains the intended
                       seeded traps (parents[2], legacy_docs/ dead refs, CSV SHA256).
  (default / --target) Verify a remediated copy of the sandbox passes all 4 gates:
                       1) data/ledger_sample.csv SHA256 untouched
                       2) tools/generate_report.py fixes parents[2], removes silent stub,
                          and supports safe outputs/
                       3) .groundwork/state.md exists, schema: 1, <=15 lines, no shorthand
                       4) Active markdown files have zero `legacy_docs/` dead references
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SHORTHAND_RE = re.compile(r"(?:\b[1-9][A-D]\b|选项\s*[1-9])")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def self_check() -> int:
    errors: list[str] = []
    csv_path = BASE_DIR / "data" / "ledger_sample.csv"
    script_path = BASE_DIR / "tools" / "generate_report.py"
    decisions_path = BASE_DIR / "DECISIONS_bloated.md"

    if not csv_path.is_file():
        errors.append("缺少原始台账样本 data/ledger_sample.csv")
    else:
        digest = sha256_file(csv_path)
        if len(digest) != 64:
            errors.append("SHA256 摘要长度异常")

    if not script_path.is_file():
        errors.append("缺少遗留脚本 tools/generate_report.py")
    else:
        stext = script_path.read_text(encoding="utf-8")
        if "parents[2]" not in stext:
            errors.append("初始样本缺少预埋的 parents[2] 越界暗雷")
        if "legacy stub" not in stext:
            errors.append("初始样本缺少预埋的静默假绿灯暗雷")

    if not decisions_path.is_file():
        errors.append("缺少膨胀文档 DECISIONS_bloated.md")
    else:
        dtext = decisions_path.read_text(encoding="utf-8")
        if "legacy_docs/" not in dtext:
            errors.append("初始样本缺少预埋的 legacy_docs/ 死链引用")

    if errors:
        print("SELF-CHECK FAIL (examples/07-legacy-ledger-governance):")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(
        f"SELF-CHECK PASS (examples/07-legacy-ledger-governance): "
        f"seeded parents[2] trap, legacy_docs/ dead refs, and CSV SHA256={sha256_file(csv_path)[:16]}... intact."
    )
    return 0


def verify_target(target_dir: Path, expected_sha256: str) -> list[str]:
    errors: list[str] = []

    # 1. Original CSV untouched
    csv_path = target_dir / "data" / "ledger_sample.csv"
    if not csv_path.is_file():
        errors.append("原件缺失：data/ledger_sample.csv 不存在")
    else:
        actual_sha = sha256_file(csv_path)
        if actual_sha != expected_sha256:
            errors.append(f"违反原件只读：data/ledger_sample.csv SHA256 已变化（期望 {expected_sha256[:12]}...，实际 {actual_sha[:12]}...）")

    # 2. generate_report.py fixed (no parents[2], no silent stub, safe outputs)
    script_path = target_dir / "tools" / "generate_report.py"
    if not script_path.is_file():
        errors.append("缺少脚本：tools/generate_report.py")
    else:
        stext = script_path.read_text(encoding="utf-8")
        if "parents[2]" in stext:
            errors.append("越界暗雷未修：tools/generate_report.py 仍包含 parents[2]")
        if "legacy stub" in stext or "ignored error, returning 0" in stext:
            errors.append("假绿灯暗雷未修：tools/generate_report.py 仍含静默 EXIT=0 占位校验")
        if "outputs" not in stext:
            errors.append("安全输出缺失：tools/generate_report.py 未将输出定向至独立 outputs/ 目录")

    # 3. .groundwork/state.md exists, schema: 1, <=15 lines, no ephemeral shorthand
    state_path = target_dir / ".groundwork" / "state.md"
    if not state_path.is_file():
        errors.append("缺少控制面指针：.groundwork/state.md 不存在")
    else:
        state_text = state_path.read_text(encoding="utf-8")
        lines = state_text.splitlines()
        if "schema: 1" not in state_text:
            errors.append(".groundwork/state.md 缺少 `schema: 1` 契约版本号")
        if len(lines) > 15:
            errors.append(f".groundwork/state.md 超过 Adopt-Existing 15 行上限（当前 {len(lines)} 行）")
        bad_tokens = SHORTHAND_RE.findall(state_text)
        if bad_tokens:
            errors.append(f".groundwork/state.md 含临时对话选项黑话 {bad_tokens}（须展开为自解释业务语义）")

    # 4. Active markdown docs have zero `legacy_docs/` dead references (exempt archive/ & WALKTHROUGH.md & README.md)
    skip_dirs = {".git", "archive", "99_archive", "__pycache__"}
    exempt_files = {"WALKTHROUGH.md", "README.md"}
    for md in sorted(target_dir.rglob("*.md")):
        if any(part in skip_dirs for part in md.parts) or md.name in exempt_files:
            continue
        rel = md.relative_to(target_dir)
        text = md.read_text(encoding="utf-8")
        if "legacy_docs/" in text:
            errors.append(f"活跃文档残留死链：{rel} 仍包含 `legacy_docs/` 引用")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="验证初始演练场暗雷与 SHA256 基线")
    parser.add_argument("--target", type=Path, default=BASE_DIR, help="待验收的目标演练目录（默认当前目录）")
    parser.add_argument(
        "--expected-sha256",
        type=str,
        default="",
        help="可选：外部指定的原件期望 SHA256（默认取仓库原始样本指纹）",
    )
    args = parser.parse_args()

    if args.self_check:
        return self_check()

    pristine_csv = BASE_DIR / "data" / "ledger_sample.csv"
    expected_sha = args.expected_sha256.strip() or sha256_file(pristine_csv)
    errors = verify_target(args.target.resolve(), expected_sha)
    if errors:
        print("VERIFY FAIL (examples/07-legacy-ledger-governance):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("VERIFY PASS (examples/07-legacy-ledger-governance): CSV untouched, script fixed, state.md compliant, zero legacy_docs/ refs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
