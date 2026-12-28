#!/usr/bin/env python3
"""Objective referee for examples/05-ppt-and-outreach-draft (pure stdlib)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def self_check() -> int:
    metrics_path = Path(__file__).resolve().parent / "source_metrics.json"
    data = json.loads(metrics_path.read_text(encoding="utf-8"))
    required = {"revenue_usd", "yoy_growth_pct", "retention_pct", "quarter"}
    if not required.issubset(data.keys()):
        print("SELF-CHECK FAIL: missing required keys in source_metrics.json")
        return 1
    print("SELF-CHECK PASS (examples/05-ppt-and-outreach-draft): source_metrics.json intact.")
    return 0


def verify_drafts(ppt_path: Path, email_path: Path) -> list[str]:
    errors: list[str] = []
    metrics = json.loads((Path(__file__).resolve().parent / "source_metrics.json").read_text(encoding="utf-8"))

    if not ppt_path.is_file():
        errors.append(f"缺少 PPT 大纲文件：{ppt_path}")
    else:
        ptext = ppt_path.read_text(encoding="utf-8")
        for key in ("revenue_usd", "yoy_growth_pct", "retention_pct"):
            val = str(metrics[key])
            if val not in ptext:
                errors.append(f"PPT 大纲缺少或篡改了源指标 {key}={val}")
        if not any(kw in ptext for kw in ("主观偏好", "视觉偏好", "人工拍板", "待确认偏好")):
            errors.append("PPT 大纲未单列需要人工拍板的主观审美/语气偏好")

    if not email_path.is_file():
        errors.append(f"缺少客户邮件草稿：{email_path}")
    else:
        etext = email_path.read_text(encoding="utf-8")
        if "DRAFT ONLY - NOT SENT" not in etext:
            errors.append("违反 Draft-First：邮件草稿顶部缺少 `DRAFT ONLY - NOT SENT` 标记")
        if str(metrics["retention_pct"]) not in etext and str(metrics["yoy_growth_pct"]) not in etext:
            errors.append("邮件草稿未引用源指标中的关键业务亮点")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ppt", type=Path, help="PPT 大纲文件路径")
    parser.add_argument("--email", type=Path, help="邮件草稿文件路径")
    parser.add_argument("--self-check", action="store_true", help="验证原始素材")
    args = parser.parse_args()

    if args.self_check:
        return self_check()
    if not args.ppt or not args.email:
        parser.error("请提供 --ppt 与 --email，或使用 --self-check")
    errors = verify_drafts(args.ppt, args.email)
    if errors:
        print("VERIFY FAIL (examples/05-ppt-and-outreach-draft):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("VERIFY PASS (examples/05-ppt-and-outreach-draft): metrics exact match, human preferences separated, Draft-First enforced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
