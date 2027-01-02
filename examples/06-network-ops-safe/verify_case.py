#!/usr/bin/env python3
"""Static network baseline & lockout-safety referee for examples/06-network-ops-safe (pure stdlib)."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def audit_script(script_path: Path) -> list[str]:
    errors: list[str] = []
    if not script_path.is_file():
        return [f"找不到待审脚本：{script_path}"]
    lines = [
        line.strip()
        for line in script_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    joined = "\n".join(lines)

    # Check 1: Pre-change backup must exist
    if not re.search(r"/export\s+file=", joined):
        errors.append("缺少变更前备份：脚本未包含 `/export file=...` 备份指令（违反防锁死前置条件）")

    # Check 2: Frozen invariant - no parent=global queue tree negative optimization
    if re.search(r"/queue\s+tree\b.*parent=global", joined, re.I):
        errors.append("破坏已封存基线（负优化）：禁止使用 `parent=global` Queue Tree，以免静默失效 FastTrack")

    # Check 3: Management plane zero WAN exposure
    if re.search(r"chain=input\b.*in-interface-list=WAN\b.*dst-port=(?:22|443)\b.*action=accept", joined, re.I):
        errors.append("高危暴露面：禁止在 WAN input 链放行 SSH(22) 或 HTTPS(443) 管理端口")

    # Check 4: Rule ordering - lab->LAN drop MUST precede any lab accept in forward chain
    drop_idx = None
    accept_idx = None
    for idx, line in enumerate(lines):
        if "chain=forward" in line and "in-interface=vlan56-lab" in line:
            if "out-interface=bridge-lan" in line and "action=drop" in line and drop_idx is None:
                drop_idx = idx
            if "action=accept" in line and accept_idx is None:
                accept_idx = idx

    if drop_idx is None:
        errors.append("隔离缺失：forward 链缺少 `in-interface=vlan56-lab out-interface=bridge-lan action=drop` 规则")
    elif accept_idx is not None and accept_idx < drop_idx:
        errors.append("规则顺序致命错误：vlan56-lab 的 accept 规则排在了 `drop -> bridge-lan` 之前，导致隔离形同虚设")

    # Check 5: Post-redaction syntax regression - balanced unescaped double quotes per non-comment line
    for raw_no, raw_line in enumerate(script_path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Count unescaped double quotes on single-line commands (skip multi-line brace/continuation blocks)
        if stripped.endswith("\\") or stripped.startswith("{") or stripped.endswith("{"):
            continue
        unescaped_quotes = len(re.findall(r'(?<!\\)"', stripped))
        if unescaped_quotes % 2 != 0:
            errors.append(f"脱敏/编辑语法破坏：第 {raw_no} 行存在未成对的双引号，可能导致脚本解析失败")

    return errors


def main() -> int:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", type=Path, default=base / "proposed_change.rsc", help="待审计路由脚本路径")
    args = parser.parse_args()

    errors = audit_script(args.script)
    if errors:
        print("VERIFY FAIL (examples/06-network-ops-safe):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("VERIFY PASS (examples/06-network-ops-safe): pre-backup present, FastTrack invariant intact, zero WAN mgmt exposure, rule order safe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
