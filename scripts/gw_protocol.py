#!/usr/bin/env python3
"""Groundwork v2.0 autonomy protocol, green-lane readiness check, and mise snapshot (pure stdlib).

Backwards-compatible with v1.x:
- `.groundwork/policy.json` is completely optional. When absent, defaults to `mode: "supervised"`
  with zero breaking impact on existing projects.
- Built-in protected referee paths are ALWAYS force-merged into `red_paths` and cannot be disabled.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gw_ledger  # noqa: E402

PLUGIN_ROOT = SCRIPT_DIR.parent

BUILTIN_PROTECTED_PATHS = (
    ".groundwork/policy.json",
    ".groundwork/verify_*.py",
    ".agents/hooks.json",
    ".github/workflows/**",
)

VALID_MODES = ("auto", "supervised", "manual")
VALID_DRIVERS = ("auto", "git", "local")

DEFAULT_LANDING: dict[str, object] = {
    "driver": "auto",
    "remote_auto_merge": False,
    "max_files": 15,
    "max_lines": 500,
    "max_snapshot_mb": 50,
    "allow_delete": False,
}

DEFAULT_ERROR_BUDGET: dict[str, object] = dict(gw_ledger.DEFAULT_ERROR_BUDGET)

SCHEMA_STATE_RE = re.compile(r"^\s*schema:\s*1(?:\s*(?:#.*))?$", re.M)


def normalize_rel_path(rel: str) -> str:
    cleaned = rel.replace("\\", "/").strip()
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.strip("/")


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Compile a POSIX-style glob supporting **, *, ?, and trailing / directory prefixes."""
    raw = pattern.replace("\\", "/").strip()
    while raw.startswith("./"):
        raw = raw[2:]
    if raw.endswith("/"):
        raw = raw.rstrip("/") + "/**"

    parts: list[str] = ["^"]
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "*":
            if i + 1 < n and raw[i + 1] == "*":
                if i + 2 < n and raw[i + 2] == "/":
                    parts.append("(?:.*/)?")
                    i += 3
                else:
                    parts.append(".*")
                    i += 2
            else:
                parts.append("[^/]*")
                i += 1
        elif ch == "?":
            parts.append("[^/]")
            i += 1
        else:
            parts.append(re.escape(ch))
            i += 1
    parts.append("$")
    return re.compile("".join(parts))


def match_rel_path(rel_posix_path: str, pattern: str) -> bool:
    norm_path = normalize_rel_path(rel_posix_path)
    if not norm_path:
        return False
    norm_pat = pattern.replace("\\", "/").strip()
    while norm_pat.startswith("./"):
        norm_pat = norm_pat[2:]
    if not norm_pat:
        return False
    if norm_pat.endswith("/"):
        prefix = norm_pat.rstrip("/")
        return norm_path == prefix or norm_path.startswith(prefix + "/")
    if norm_pat.endswith("/**"):
        prefix = norm_pat[:-3].rstrip("/")
        if prefix and (norm_path == prefix or norm_path.startswith(prefix + "/")):
            return True
    return glob_to_regex(norm_pat).match(norm_path) is not None


def match_any(rel_posix_path: str, patterns: list[str] | tuple[str, ...]) -> str | None:
    for pat in patterns:
        if match_rel_path(rel_posix_path, pat):
            return pat
    return None


def _unique_str_list(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        s = str(item).strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _as_str_list(value: object, field: str, errors: list[str]) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        errors.append(f"{field} 必须是非空字符串数组")
        return []
    return _unique_str_list([x.strip() for x in value])


def load_policy(project_dir: Path | str) -> dict[str, object]:
    """Load optional .groundwork/policy.json with v1.x backwards-compatible defaults."""
    root = Path(project_dir).expanduser().resolve()
    policy_path = root / ".groundwork" / "policy.json"

    result: dict[str, object] = {
        "schema": 1,
        "has_policy": False,
        "mode": "supervised",
        "green_paths": [],
        "user_red_paths": [],
        "red_paths": list(BUILTIN_PROTECTED_PATHS),
        "protected_paths": list(BUILTIN_PROTECTED_PATHS),
        "immutable_fingerprints": [],
        "verify_commands": [],
        "draft_markers": [],
        "landing": dict(DEFAULT_LANDING),
        "error_budget": dict(DEFAULT_ERROR_BUDGET),
        "telemetry": True,
        "validation_errors": [],
    }

    if not policy_path.is_file():
        return result

    result["has_policy"] = True
    errors: list[str] = []
    try:
        raw = json.loads(policy_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f".groundwork/policy.json 解析失败: {exc}")
        result["validation_errors"] = errors
        return result

    if not isinstance(raw, dict):
        errors.append(".groundwork/policy.json 根节点必须是 JSON 对象")
        result["validation_errors"] = errors
        return result

    if raw.get("schema") != 1:
        errors.append(f"schema 必须为整数 1，当前为 {raw.get('schema')!r}")

    mode = raw.get("mode", "supervised")
    if not isinstance(mode, str) or mode not in VALID_MODES:
        errors.append(f"mode 必须是 {list(VALID_MODES)} 之一，当前为 {mode!r}")
        mode = "supervised"

    green_paths = _as_str_list(raw.get("green_paths"), "green_paths", errors)
    user_red_paths = _as_str_list(raw.get("red_paths"), "red_paths", errors)
    immutable_fps = _as_str_list(raw.get("immutable_fingerprints"), "immutable_fingerprints", errors)
    verify_cmds = _as_str_list(raw.get("verify_commands"), "verify_commands", errors)
    draft_markers = _as_str_list(raw.get("draft_markers"), "draft_markers", errors)

    telemetry = raw.get("telemetry", True)
    if not isinstance(telemetry, bool):
        errors.append("telemetry 必须是布尔值")
        telemetry = True

    landing = dict(DEFAULT_LANDING)
    raw_landing = raw.get("landing")
    if raw_landing is not None:
        if not isinstance(raw_landing, dict):
            errors.append("landing 必须是 JSON 对象")
        else:
            drv = raw_landing.get("driver", "auto")
            if not isinstance(drv, str) or drv not in VALID_DRIVERS:
                errors.append(f"landing.driver 必须是 {list(VALID_DRIVERS)} 之一，当前为 {drv!r}")
            else:
                landing["driver"] = drv

            ram = raw_landing.get("remote_auto_merge", False)
            if not isinstance(ram, bool):
                errors.append("landing.remote_auto_merge 必须是布尔值")
            else:
                landing["remote_auto_merge"] = ram

            allow_del = raw_landing.get("allow_delete", False)
            if not isinstance(allow_del, bool):
                errors.append("landing.allow_delete 必须是布尔值")
            else:
                landing["allow_delete"] = allow_del

            for int_key in ("max_files", "max_lines", "max_snapshot_mb"):
                if int_key in raw_landing:
                    v = raw_landing[int_key]
                    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
                        errors.append(f"landing.{int_key} 必须是正整数，当前为 {v!r}")
                    else:
                        landing[int_key] = v

    error_budget = dict(DEFAULT_ERROR_BUDGET)
    raw_budget = raw.get("error_budget")
    if raw_budget is not None:
        if not isinstance(raw_budget, dict):
            errors.append("error_budget 必须是 JSON 对象")
        else:
            for int_key in ("window_events", "min_lands_for_rate", "max_consecutive_failures", "recovery_green_streak"):
                if int_key in raw_budget:
                    v = raw_budget[int_key]
                    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
                        errors.append(f"error_budget.{int_key} 必须是正整数，当前为 {v!r}")
                    else:
                        error_budget[int_key] = v
            if "max_revert_rate_pct" in raw_budget:
                rv = raw_budget["max_revert_rate_pct"]
                if isinstance(rv, bool) or not isinstance(rv, (int, float)) or rv < 0 or rv > 100:
                    errors.append(f"error_budget.max_revert_rate_pct 必须在 0..100 之间，当前为 {rv!r}")
                else:
                    error_budget["max_revert_rate_pct"] = float(rv)
            if "require_regression_test_on_unlock" in raw_budget:
                bv = raw_budget["require_regression_test_on_unlock"]
                if not isinstance(bv, bool):
                    errors.append("error_budget.require_regression_test_on_unlock 必须是布尔值")
                else:
                    error_budget["require_regression_test_on_unlock"] = bv

    effective_red = _unique_str_list(list(BUILTIN_PROTECTED_PATHS) + user_red_paths)

    result.update(
        {
            "mode": mode,
            "green_paths": green_paths,
            "user_red_paths": user_red_paths,
            "red_paths": effective_red,
            "immutable_fingerprints": immutable_fps,
            "verify_commands": verify_cmds,
            "draft_markers": draft_markers,
            "landing": landing,
            "error_budget": error_budget,
            "telemetry": telemetry,
            "validation_errors": errors,
        }
    )
    return result


def is_git_repo(project_dir: Path) -> bool:
    if not shutil.which("git"):
        return False
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=str(project_dir),
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=5,
        )
        if proc.returncode != 0 or proc.stdout.strip().lower() != "true":
            return False
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(project_dir),
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=5,
        )
        if top.returncode != 0:
            return False
        return Path(top.stdout.strip()).resolve() == project_dir.resolve()
    except Exception:
        return False


def resolve_driver(project_dir: Path, policy: dict[str, object]) -> tuple[str, bool, str]:
    landing = policy.get("landing", {})
    assert isinstance(landing, dict)
    requested = str(landing.get("driver", "auto"))
    git_ok = is_git_repo(project_dir)

    if requested == "git":
        if git_ok:
            return "git", True, "Git 仓库回滚驱动就绪"
        return "git", False, "landing.driver='git' 但目标目录不是有效 Git 仓库"
    if requested == "local":
        return "local", True, "非 Git 目录互斥锁与前置快照驱动就绪"
    # auto
    if git_ok:
        return "git", True, "自动探测为 Git 驱动"
    return "local", True, "自动探测为非 Git 本地快照驱动"


def has_verifier_agent(project_dir: Path, plugin_root: Path | None = None) -> bool:
    candidates = [
        project_dir / ".agents" / "plugins" / "groundwork" / "agents" / "gw-verifier.md",
        project_dir / ".agents" / "agents" / "gw-verifier.md",
        (plugin_root or PLUGIN_ROOT) / "agents" / "gw-verifier.md",
        Path.home() / ".gemini" / "config" / "plugins" / "groundwork" / "agents" / "gw-verifier.md",
    ]
    return any(p.is_file() for p in candidates)


def _green_collides_protected(green_paths: list[str]) -> list[str]:
    collisions: list[str] = []
    probe_samples = (
        ".groundwork/policy.json",
        ".groundwork/verify_case.py",
        ".agents/hooks.json",
        ".github/workflows/ci.yml",
    )
    for g in green_paths:
        norm = g.replace("\\", "/").strip()
        if norm in {"*", "**", ".", "./", "./**"}:
            collisions.append(f"green_paths 含无界通配符 {g!r}")
            continue
        for sample in probe_samples:
            if match_rel_path(sample, norm):
                collisions.append(f"green_paths 条目 {g!r} 与受保护裁判路径 {sample!r} 冲突")
    return collisions


def check_readiness(project_dir: Path | str, plugin_root: Path | None = None) -> dict[str, object]:
    """Mechanically check the 3 objective green-lane iron standards."""
    root = Path(project_dir).expanduser().resolve()
    policy = load_policy(root)
    val_errors = list(policy["validation_errors"])  # type: ignore[arg-type]
    has_policy = bool(policy["has_policy"])
    mode = str(policy["mode"])
    verify_cmds = list(policy["verify_commands"])  # type: ignore[arg-type]
    green_paths = list(policy["green_paths"])  # type: ignore[arg-type]
    user_red = list(policy["user_red_paths"])  # type: ignore[arg-type]
    immutable_fps = list(policy["immutable_fingerprints"])  # type: ignore[arg-type]
    landing = policy["landing"]
    assert isinstance(landing, dict)

    missing: list[str] = []

    # Standard 1: Deterministic local verification command(s) + gw-verifier L2 referee
    verifier_ok = has_verifier_agent(root, plugin_root=plugin_root)
    std1_reasons: list[str] = []
    if not verify_cmds:
        std1_reasons.append("缺少至少 1 条确定性验真命令 (verify_commands)")
    if not verifier_ok:
        std1_reasons.append("未检测到只读 L2 裁判 agents/gw-verifier.md")
    std1_ok = len(std1_reasons) == 0
    missing.extend(std1_reasons)

    # Standard 2: Reversible landing driver (Git or non-Git target snapshot)
    driver, driver_ok, driver_note = resolve_driver(root, policy)
    std2_reasons: list[str] = []
    if not driver_ok:
        std2_reasons.append(driver_note)
    if not green_paths:
        std2_reasons.append("缺少 green_paths（未划定绿道可落盘/快照范围）")
    if int(landing.get("max_snapshot_mb", 0)) <= 0:
        std2_reasons.append("landing.max_snapshot_mb 必须大于 0")
    std2_ok = len(std2_reasons) == 0
    missing.extend(std2_reasons)

    # Standard 3: Protected referee & high-risk redline physically locked
    std3_reasons: list[str] = []
    if not has_policy:
        std3_reasons.append("未配置可选 .groundwork/policy.json（老项目自动兼容降级为 supervised 模式）")
    if val_errors:
        std3_reasons.extend(val_errors)
    if has_policy and not (user_red or immutable_fps):
        std3_reasons.append("未声明项目级红线锁（red_paths 与 immutable_fingerprints 至少配置一项）")
    collisions = _green_collides_protected(green_paths)
    if collisions:
        std3_reasons.extend(collisions)
    std3_ok = len(std3_reasons) == 0
    missing.extend(std3_reasons)

    budget = gw_ledger.evaluate_error_budget(root, policy=policy)
    effective_mode = "supervised" if (mode == "auto" and bool(budget["demoted"])) else mode

    ready = std1_ok and std2_ok and std3_ok and not val_errors
    return {
        "schema": 1,
        "has_policy": has_policy,
        "mode": mode,
        "effective_mode": effective_mode,
        "driver": driver,
        "ready": ready,
        "green_lane_active": ready and effective_mode == "auto",
        "error_budget": budget,
        "checks": {
            "deterministic_verification": {"ok": std1_ok, "reasons": std1_reasons},
            "rollback_driver": {"ok": std2_ok, "driver": driver, "note": driver_note, "reasons": std2_reasons},
            "protected_boundaries": {"ok": std3_ok, "reasons": std3_reasons},
        },
        "missing": missing,
    }


def _inspect_state_md(root: Path) -> dict[str, object]:
    state_path = root / ".groundwork" / "state.md"
    if not state_path.is_file():
        return {"has_state_md": False, "state_schema_ok": False, "state_mode_hint": "unspecified"}
    try:
        content = state_path.read_text(encoding="utf-8")
    except OSError:
        return {"has_state_md": True, "state_schema_ok": False, "state_mode_hint": "unspecified"}
    schema_ok = bool(SCHEMA_STATE_RE.search(content))
    if "single-window-write" in content or "[单窗口落盘]" in content:
        hint = "single-window-write"
    elif "read-only-advisory" in content or "[只读咨询]" in content:
        hint = "read-only-advisory"
    else:
        hint = "unspecified"
    return {"has_state_md": True, "state_schema_ok": schema_ok, "state_mode_hint": hint}


def build_mise(project_dir: Path | str, plugin_root: Path | None = None, recent_limit: int = 10) -> dict[str, object]:
    """Generate a sanitized runtime prep snapshot (zero raw host paths or business content)."""
    root = Path(project_dir).expanduser().resolve()
    policy = load_policy(root)
    readiness = check_readiness(root, plugin_root=plugin_root)
    state_info = _inspect_state_md(root)
    project_hash = gw_ledger.compute_project_hash(root)
    recent = gw_ledger.read_events(project_dir=root, limit=recent_limit)

    return {
        "schema": 1,
        "plugin_version": gw_ledger.read_plugin_version(plugin_root=plugin_root),
        "project_hash": project_hash,
        **state_info,
        "has_policy": policy["has_policy"],
        "mode": policy["mode"],
        "effective_mode": readiness["effective_mode"],
        "error_budget": readiness["error_budget"],
        "driver": readiness["driver"],
        "readiness": readiness,
        "green_paths": policy["green_paths"],
        "protected_paths": policy["red_paths"],
        "immutable_fingerprints": policy["immutable_fingerprints"],
        "verify_commands": policy["verify_commands"],
        "draft_markers": policy["draft_markers"],
        "landing": policy["landing"],
        "telemetry": policy["telemetry"],
        "recent_events": recent,
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cr = sub.add_parser("check-readiness", help="机械核验 3 条绿道准入铁标准并输出结构化 JSON")
    p_cr.add_argument("project_dir", type=Path)
    p_cr.add_argument("--soft", action="store_true", help="即使 ready=false 也返回退出码 0")

    p_mise = sub.add_parser("mise", help="生成脱敏结构化运行时备料快照 JSON")
    p_mise.add_argument("project_dir", type=Path)
    p_mise.add_argument("--limit", type=int, default=10, help="附带最近脱敏事件条数（默认 10）")

    args = parser.parse_args()

    if args.cmd == "check-readiness":
        res = check_readiness(args.project_dir)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if (res["ready"] or args.soft) else 1

    if args.cmd == "mise":
        snap = build_mise(args.project_dir, recent_limit=args.limit)
        print(json.dumps(snap, ensure_ascii=False, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
