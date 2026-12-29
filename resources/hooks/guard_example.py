#!/usr/bin/env python3
"""Antigravity PreToolUse safety guard template (portable + optional central delegation).

Contract: reads camelCase protojson payload from stdin, writes JSON decision to stdout.
- If GROUNDWORK_CENTRAL_GUARD points to an existing executable/script, delegates to it.
- Otherwise runs built-in portable guardrails:
  1. Blocks staging .env or sensitive binary originals via `git add`.
  2. Blocks creating/editing plaintext `.env` files inside the repository.
  3. Blocks destructive shell patterns (e.g., global firewall flush, recursive root wipe).
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

CENTRAL_ENV = "GROUNDWORK_CENTRAL_GUARD"

FORBIDDEN_GIT_EXTS = {
    ".pdf",
    ".xlsx",
    ".xls",
    ".docx",
    ".doc",
    ".zip",
    ".tar",
    ".gz",
    ".7z",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
}

DANGEROUS_CMD_PATTERNS = [
    (re.compile(r"\bnft\s+flush\s+ruleset\b", re.I), "禁止执行全局 nft flush ruleset（存在防锁死风险）"),
    (re.compile(r"\brm\s+-[^\s]*r[^\s]*f[^\s]*\s+/(\s|$)"), "禁止对根目录执行递归强删"),
]


def maybe_delegate() -> None:
    central = os.environ.get(CENTRAL_ENV, "").strip()
    if central:
        target = Path(central).expanduser()
        if target.is_file():
            os.execv(sys.executable, [sys.executable, str(target)])


def evaluate(payload: dict) -> dict[str, str]:
    tc = payload.get("toolCall") or {}
    name = str(tc.get("name", ""))
    args = tc.get("args") or {}

    if name == "run_command":
        cmd = str(args.get("CommandLine", ""))
        for pattern, reason in DANGEROUS_CMD_PATTERNS:
            if pattern.search(cmd):
                return {"decision": "deny", "reason": f"[Groundwork Guard] {reason}"}
        if re.search(r"\bgit\s+add\b", cmd):
            for raw_tok in cmd.split():
                tok = raw_tok.strip("\"'")
                p = Path(tok)
                if p.name == ".env" or p.name.endswith(".env") or p.suffix.lower() in FORBIDDEN_GIT_EXTS:
                    return {
                        "decision": "deny",
                        "reason": f"[Groundwork Guard] 禁止将敏感/原件文件 {tok} 加入 Git 暂存区。",
                    }

    if name in ("write_file", "edit_file"):
        path_str = str(args.get("Path", ""))
        p = Path(path_str)
        is_example_env = p.name == ".env.example" or p.name.endswith(".env.example")
        is_plaintext_env = p.name == ".env" or p.name.startswith(".env.") or p.name.endswith(".env")
        if is_plaintext_env and not is_example_env:
            return {
                "decision": "deny",
                "reason": "[Groundwork Guard] 禁止在项目仓库内写入明文 .env / *.env 文件（仅允许 .env.example / *.env.example 占位模板）。",
            }

    return {"decision": "allow"}


def main() -> None:
    maybe_delegate()
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        result = evaluate(payload)
    except Exception:
        # Fail-open for malformed non-security hook inputs per Antigravity user hook contract
        result = {"decision": "allow"}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
