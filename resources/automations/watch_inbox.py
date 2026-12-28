#!/usr/bin/env python3
"""Lightweight event-driven inbox watcher for Antigravity Sidecars (stdlib only).

Triggers `agentapi new-conversation` ONLY when new files appear in --inbox,
avoiding wasteful scheduled LLM polling when nothing has changed.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def snapshot(inbox: Path) -> dict[str, tuple[int, int]]:
    items: dict[str, tuple[int, int]] = {}
    if not inbox.is_dir():
        return items
    for entry in sorted(inbox.iterdir()):
        if entry.name.startswith(".") or not entry.is_file():
            continue
        stat = entry.stat()
        items[entry.name] = (stat.st_size, int(stat.st_mtime))
    return items


def load_seen(state_file: Path) -> dict[str, list[int]]:
    if not state_file.is_file():
        return {}
    try:
        return json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_seen(state_file: Path, data: dict[str, tuple[int, int]]) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    serializable = {k: [v[0], v[1]] for k, v in data.items()}
    state_file.write_text(json.dumps(serializable, ensure_ascii=False, indent=2), encoding="utf-8")


def trigger_agent(inbox: Path, new_files: list[str], dry_run: bool) -> None:
    file_list = ", ".join(new_files)
    prompt = (
        f"检测到投放目录 {inbox} 出现新文件：{file_list}。"
        "请按原件只读与草稿优先原则先核查文件清单、检查是否与现有档案重复或为 0 字节，"
        "给出归档/处理草案并等待确认，不要擅自删除原件。"
    )
    cmd = ["agentapi", "new-conversation", "--", prompt]
    if dry_run:
        print(json.dumps({"dry_run": True, "cmd": cmd}, ensure_ascii=False))
        return
    subprocess.run(cmd, check=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inbox", required=True, help="投放目录路径")
    parser.add_argument("--interval", type=int, default=30, help="本地文件轮询间隔（秒，不消耗模型）")
    parser.add_argument("--once", action="store_true", help="仅执行一轮检测后退出（便于测试）")
    parser.add_argument("--dry-run", action="store_true", help="仅打印触发命令，不调用 agentapi")
    args = parser.parse_args()

    inbox = Path(args.inbox).expanduser().resolve()
    data_dir = Path(os.environ.get("ANTIGRAVITY_EXECUTABLE_DATA_DIR", ".tmp/watcher_state"))
    state_file = data_dir / "seen_inbox.json"

    seen_raw = load_seen(state_file)
    seen = {k: (int(v[0]), int(v[1])) for k, v in seen_raw.items() if isinstance(v, list) and len(v) == 2}

    while True:
        current = snapshot(inbox)
        new_files = [name for name, meta in current.items() if seen.get(name) != meta]
        if new_files:
            trigger_agent(inbox, new_files, args.dry_run)
            save_seen(state_file, current)
            seen = current
        if args.once:
            break
        time.sleep(max(5, args.interval))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
