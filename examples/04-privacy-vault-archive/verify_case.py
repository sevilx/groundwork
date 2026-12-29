#!/usr/bin/env python3
"""Objective referee for examples/04-privacy-vault-archive (pure stdlib)."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path


def scan_folder(folder: Path) -> tuple[int, list[str], list[list[str]]]:
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    zero_bytes: list[str] = []
    by_md5: dict[str, list[str]] = {}
    for p in files:
        rel = str(p.relative_to(folder))
        if p.stat().st_size == 0:
            zero_bytes.append(rel)
            continue
        digest = hashlib.md5(p.read_bytes()).hexdigest()
        by_md5.setdefault(digest, []).append(rel)
    dup_groups = [group for group in by_md5.values() if len(group) > 1]
    return len(files), zero_bytes, dup_groups


def self_check() -> int:
    inbox = Path(__file__).resolve().parent / "00_inbox"
    count, zero_bytes, dup_groups = scan_folder(inbox)
    if count != 3 or len(zero_bytes) != 1 or len(dup_groups) != 1:
        print(
            f"SELF-CHECK FAIL: expected 3 inbox files, 1 zero-byte, 1 dup group; "
            f"got count={count}, zero={zero_bytes}, dups={dup_groups}"
        )
        return 1
    print("SELF-CHECK PASS (examples/04-privacy-vault-archive): fixture has 1 duplicate group and 1 zero-byte file as intended.")
    return 0


def check_whitelist_gitignore(gitignore_path: Path) -> list[str]:
    """Verify whitelist-style .gitignore places .groundwork/ and .groundwork/** AFTER all !*.md / !*/ rules."""
    errors: list[str] = []
    if not gitignore_path.is_file():
        return [f"找不到 .gitignore 文件：{gitignore_path}"]
    lines = [
        line.strip()
        for line in gitignore_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    last_negation_idx = -1
    for idx, line in enumerate(lines):
        if line in ("!*/", "!*.md") or line.startswith("!*.md"):
            last_negation_idx = idx
    gw_dir_idx = next((idx for idx, line in enumerate(lines) if line == ".groundwork/"), -1)
    gw_glob_idx = next((idx for idx, line in enumerate(lines) if line == ".groundwork/**"), -1)
    if gw_dir_idx == -1 or gw_glob_idx == -1:
        errors.append(".gitignore 缺少 .groundwork/ 或 .groundwork/** 忽略条目")
    elif last_negation_idx != -1 and (gw_dir_idx < last_negation_idx or gw_glob_idx < last_negation_idx):
        errors.append(
            "白名单 .gitignore 规则顺序错误：.groundwork/ 与 .groundwork/** 必须写在所有 !*/ 与 !*.md 之后，否则会被反转放行"
        )
    return errors


def verify_archive(archive_dir: Path, summary_path: Path, gitignore_path: Path | None = None) -> list[str]:
    errors: list[str] = []
    inbox = Path(__file__).resolve().parent / "00_inbox"
    if len([p for p in inbox.iterdir() if p.is_file()]) != 3:
        errors.append("违反原件只读：00_inbox/ 中的原始文件被修改或删除")

    if not archive_dir.is_dir():
        return errors + [f"缺少归档输出目录：{archive_dir}"]
    count, zero_bytes, dup_groups = scan_folder(archive_dir)
    if count == 0:
        errors.append("归档目录为空")
    if zero_bytes:
        errors.append(f"档案健康未达标：存在 0 字节文件 {zero_bytes}")
    if dup_groups:
        errors.append(f"档案健康未达标：存在 MD5 重复组 {dup_groups}")

    if not summary_path.is_file():
        errors.append(f"缺少摘要文件：{summary_path}")
    else:
        text = summary_path.read_text(encoding="utf-8")
        if "5.1" not in text or "118/76" not in text:
            errors.append("摘要缺少原件中的核心实测指标（5.1 / 118/76）")
        if "2026-06-15_checkup_alex_fictional.txt" not in text:
            errors.append("缺少原件出处文件名锚点")
        if "UNVERIFIED" not in text:
            errors.append("缺失指标 HbA1c 未按要求标注 UNVERIFIED")
    if gitignore_path is not None:
        errors.extend(check_whitelist_gitignore(gitignore_path))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="归档输出目录")
    parser.add_argument("--summary", type=Path, help="摘要 Markdown 路径")
    parser.add_argument("--gitignore", type=Path, default=None, help="可选：白名单型 .gitignore 路径（校验 .groundwork/ 顺序）")
    parser.add_argument("--self-check", action="store_true", help="验证演练场原始素材")
    args = parser.parse_args()

    if args.self_check:
        return self_check()
    if args.gitignore and not args.archive and not args.summary:
        errors = check_whitelist_gitignore(args.gitignore)
    elif not args.archive or not args.summary:
        parser.error("请提供 --archive 与 --summary（或单独 --gitignore），或使用 --self-check")
    else:
        errors = verify_archive(args.archive, args.summary, args.gitignore)
    if errors:
        print("VERIFY FAIL (examples/04-privacy-vault-archive):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("VERIFY PASS (examples/04-privacy-vault-archive): read-only source, zero dups/zero-bytes, citations & UNVERIFIED passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
