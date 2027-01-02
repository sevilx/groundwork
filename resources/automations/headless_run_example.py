#!/usr/bin/env python3
"""Headless scheduler reference runner for Groundwork v2.0 -> v3.0 (pure Python stdlib).

Demonstrates how a Cron job, Sidecar watcher, or future v3.0 autonomous bot consumes the
scheduler-agnostic Groundwork JSON contract (gw_protocol.py + gw_land.py + gw_ledger.py)
without binding to a specific IDE or chat UI.

Usage:
  # Read-only readiness & error-budget check (zero file mutation):
  python3 -B resources/automations/headless_run_example.py /path/to/project --check-only

  # Run deterministic prepare -> worker command -> audit -> verify -> land/supervised cycle:
  python3 -B resources/automations/headless_run_example.py /path/to/project \
      --worker-cmd "python3 -B tools/update_draft.py" --message "chore: headless update"
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[2]


def _run_py_json(script: Path, cli_args: list[str], cwd: Path) -> tuple[int, dict[str, object]]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    proc = subprocess.run(
        [sys.executable, "-B", str(script), *cli_args],
        cwd=str(cwd),
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )
    out = (proc.stdout or "").strip()
    data: dict[str, object] = {}
    if out:
        try:
            parsed = json.loads(out)
            if isinstance(parsed, dict):
                data = parsed
        except json.JSONDecodeError:
            data = {"raw_stdout": out[:400]}
    if proc.stderr and not data.get("error"):
        data["stderr"] = proc.stderr.strip()[:400]
    return proc.returncode, data


def run_headless(
    project_dir: Path,
    *,
    plugin_root: Path = PLUGIN_ROOT,
    worker_cmd: str | None = None,
    message: str = "chore(groundwork): headless green-lane land",
    check_only: bool = False,
) -> tuple[int, dict[str, object]]:
    root = project_dir.expanduser().resolve()
    protocol_py = plugin_root / "scripts" / "gw_protocol.py"
    land_py = plugin_root / "scripts" / "gw_land.py"

    _, mise = _run_py_json(protocol_py, ["mise", str(root)], cwd=root)
    readiness = mise.get("readiness") if isinstance(mise.get("readiness"), dict) else {}
    effective_mode = str(mise.get("effective_mode") or mise.get("mode") or "supervised")
    ready = bool(readiness.get("ready", False))

    if check_only or not ready or effective_mode == "manual" or not worker_cmd:
        status = "check_only" if check_only else ("handoff_human" if (not ready or effective_mode == "manual") else "no_worker_cmd")
        payload = {
            "status": status,
            "ready": ready,
            "configured_mode": mise.get("mode"),
            "effective_mode": effective_mode,
            "driver": mise.get("driver"),
            "error_budget": mise.get("error_budget"),
            "missing": readiness.get("missing", []),
        }
        return (0 if (check_only or ready) else 1), payload

    prep_args = ["prepare", str(root)]
    if effective_mode == "supervised" and mise.get("driver") == "git":
        prep_args.append("--isolate-branch")
    prep_rc, prep = _run_py_json(land_py, prep_args, cwd=root)
    if prep_rc != 0 or not prep.get("ok"):
        return 1, {"status": "blocked", "phase": "prepare", "detail": prep}

    run_id = str(prep["run_id"])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    wproc = subprocess.run(worker_cmd, shell=True, cwd=str(root), env=env, text=True, encoding="utf-8", capture_output=True)
    if wproc.returncode != 0:
        _run_py_json(land_py, ["rollback", str(root), "--run-id", run_id, "--reason", "auto_rollback"], cwd=root)
        return 1, {"status": "worker_failed", "run_id": run_id, "returncode": wproc.returncode, "rolled_back": True}

    aud_rc, aud = _run_py_json(land_py, ["audit", str(root), "--run-id", run_id], cwd=root)
    if aud_rc != 0 or not aud.get("ok"):
        return 1, {"status": "audit_blocked", "run_id": run_id, "detail": aud}

    for cmd in mise.get("verify_commands") or []:
        vproc = subprocess.run(str(cmd), shell=True, cwd=str(root), env=env, text=True, encoding="utf-8", capture_output=True)
        if vproc.returncode != 0:
            _run_py_json(land_py, ["rollback", str(root), "--run-id", run_id, "--reason", "auto_rollback"], cwd=root)
            return 1, {"status": "verify_failed", "run_id": run_id, "command": cmd, "rolled_back": True}

    if effective_mode == "auto":
        land_rc, land_res = _run_py_json(land_py, ["land", str(root), "--run-id", run_id, "--message", message], cwd=root)
        return (0 if land_rc == 0 else 1), {"status": "landed" if land_rc == 0 else "land_failed", "detail": land_res}

    if mise.get("driver") == "local":
        _run_py_json(land_py, ["release-lock", str(root), "--run-id", run_id], cwd=root)
    return 0, {"status": "supervised_ready", "run_id": run_id, "effective_mode": effective_mode, "changed_files": aud.get("changed_files", [])}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--plugin-root", type=Path, default=PLUGIN_ROOT)
    parser.add_argument("--worker-cmd", default=None, help="受控执行命令（仅在非 --check-only 时运行）")
    parser.add_argument("--message", default="chore(groundwork): headless green-lane land")
    parser.add_argument("--check-only", action="store_true", help="仅做只读准入与错误预算体检，不修改任何文件")
    args = parser.parse_args()

    rc, payload = run_headless(
        args.project_dir,
        plugin_root=args.plugin_root,
        worker_cmd=args.worker_cmd,
        message=args.message,
        check_only=args.check_only,
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main())
