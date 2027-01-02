#!/usr/bin/env python3
"""Groundwork local sanitized event ledger and one-screen digest (pure Python stdlib).

Privacy & reliability invariants:
- Stores ONLY strict allowlisted metadata fields in ~/.gemini/config/groundwork-data/ledger.jsonl
  (overrideable via GROUNDWORK_DATA_DIR for isolated testing).
- Zero business content, zero raw file paths, zero secrets, zero network upload.
- Project identity is a 12-char SHA-256 hex digest salted with a local 0600 random salt.
- One-click opt-out via GROUNDWORK_TELEMETRY=0 or project .groundwork/policy.json telemetry=false.
- Any I/O or permission error degrades silently and NEVER blocks business workflows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

ALLOWED_FIELDS = (
    "ts",
    "event",
    "code",
    "verdict",
    "retry",
    "mode",
    "driver",
    "plugin_version",
    "project_hash",
)

ALLOWED_EVENTS = {
    "run_start",
    "run_land",
    "run_supervised_ready",
    "run_halt",
    "run_fail",
    "run_circuit_break",
    "audit_block",
    "human_revert",
    "stop_hook_violation",
    "readiness_fail",
    "unknown",
}

ALLOWED_VERDICTS = {
    "PASS",
    "FAIL",
    "HALT",
    "BLOCK",
    "PENDING",
    "REVERT",
    "WARN",
    "NONE",
}

ALLOWED_CODES = {
    "ok",
    "with_regression_test",
    "none",
    "not_ready",
    "dirty_worktree",
    "git_no_head",
    "driver_unavailable",
    "lock_conflict",
    "snapshot_limit",
    "tamper_protected",
    "fingerprint_drift",
    "red_path",
    "out_of_green_scope",
    "scope_exceeded",
    "anti_cheat_skip",
    "anti_cheat_assertion_drop",
    "draft_marker_missing",
    "unauthorized_delete",
    "verify_failed",
    "verifier_failed",
    "verifier_error",
    "halt_transient",
    "halt_executor",
    "halt_verifier",
    "budget_exceeded",
    "circuit_break",
    "error_budget_demote",
    "error_budget_unlock",
    "stop_contract_violation",
    "rollback",
    "prepare_failed",
    "audit_failed",
    "invalid_code",
}

DEFAULT_ERROR_BUDGET: dict[str, object] = {
    "window_events": 20,
    "max_revert_rate_pct": 20.0,
    "min_lands_for_rate": 3,
    "max_consecutive_failures": 2,
    "recovery_green_streak": 2,
    "require_regression_test_on_unlock": True,
}

BUDGET_INCIDENT_EVENTS = {"human_revert", "run_circuit_break", "audit_block"}

ALLOWED_MODES = {"auto", "supervised", "manual", "unknown"}
ALLOWED_DRIVERS = {"git", "local", "none", "unknown"}

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$")
HASH_RE = re.compile(r"^[0-9a-f]{12}$")
ISO_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

DEFAULT_MAX_LINES = 2000
ANOMALY_EVENTS = {
    "run_circuit_break",
    "audit_block",
    "run_fail",
    "human_revert",
    "stop_hook_violation",
    "run_supervised_ready",
}


def resolve_data_dir() -> Path:
    override = os.environ.get("GROUNDWORK_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".gemini" / "config" / "groundwork-data"


def _max_ledger_lines() -> int:
    raw = os.environ.get("GROUNDWORK_LEDGER_MAX_LINES", "").strip()
    if raw.isdigit():
        val = int(raw)
        if val >= 10:
            return val
    return DEFAULT_MAX_LINES


def _chmod_best_effort(path: Path, mode: int) -> None:
    if os.name == "posix":
        try:
            os.chmod(path, mode)
        except OSError:
            pass


def _ensure_data_dir(data_dir: Path) -> bool:
    try:
        if data_dir.exists():
            return data_dir.is_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        _chmod_best_effort(data_dir, 0o700)
        return data_dir.is_dir()
    except OSError:
        return False


def _load_or_create_salt(data_dir: Path) -> str | None:
    salt_path = data_dir / ".salt"
    try:
        if salt_path.is_file():
            salt = salt_path.read_text(encoding="utf-8").strip()
            if len(salt) >= 16:
                return salt
        if not _ensure_data_dir(data_dir):
            return None
        salt = secrets.token_hex(16)
        salt_path.write_text(salt + "\n", encoding="utf-8")
        _chmod_best_effort(salt_path, 0o600)
        return salt
    except OSError:
        return None


def compute_project_hash(project_dir: Path | str | None, data_dir: Path | None = None) -> str:
    if not project_dir:
        return "000000000000"
    d = data_dir or resolve_data_dir()
    salt = _load_or_create_salt(d) or "fallback-local-salt"
    try:
        norm = str(Path(project_dir).expanduser().resolve())
        if os.name == "nt":
            norm = norm.lower()
    except OSError:
        norm = str(project_dir)
    digest = hashlib.sha256(f"{salt}:{norm}".encode("utf-8")).hexdigest()
    return digest[:12]


def read_plugin_version(plugin_root: Path | None = None) -> str:
    root = plugin_root or Path(__file__).resolve().parent.parent
    manifest = root / "plugin.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        ver = str(data.get("version", "")).strip()
        if SEMVER_RE.fullmatch(ver):
            return ver
    except Exception:
        pass
    return "unknown"


def is_telemetry_enabled(project_dir: Path | str | None = None, policy: dict[str, object] | None = None) -> bool:
    env_flag = os.environ.get("GROUNDWORK_TELEMETRY", "").strip().lower()
    if env_flag in {"0", "false", "off", "no"}:
        return False
    if isinstance(policy, dict) and policy.get("telemetry") is False:
        return False
    if project_dir:
        policy_path = Path(project_dir) / ".groundwork" / "policy.json"
        try:
            if policy_path.is_file():
                parsed = json.loads(policy_path.read_text(encoding="utf-8"))
                if isinstance(parsed, dict) and parsed.get("telemetry") is False:
                    return False
        except Exception:
            pass
    return True


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_record(
    raw: dict[str, object],
    *,
    project_dir: Path | str | None = None,
    data_dir: Path | None = None,
) -> dict[str, object]:
    """Strictly project input onto ALLOWED_FIELDS with tight enum/regex validation."""
    ts_val = str(raw.get("ts", "")).strip()
    if not ISO_TS_RE.fullmatch(ts_val):
        ts_val = _utc_now_iso()

    event_val = str(raw.get("event", "unknown")).strip().lower()
    if event_val not in ALLOWED_EVENTS:
        event_val = "unknown"

    code_val = str(raw.get("code", "none")).strip().lower()
    if code_val not in ALLOWED_CODES:
        code_val = "invalid_code"

    verdict_val = str(raw.get("verdict", "NONE")).strip().upper()
    if verdict_val not in ALLOWED_VERDICTS:
        verdict_val = "NONE"

    retry_raw = raw.get("retry", 0)
    try:
        retry_val = int(retry_raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        retry_val = 0
    retry_val = max(0, min(99, retry_val))

    mode_val = str(raw.get("mode", "unknown")).strip().lower()
    if mode_val not in ALLOWED_MODES:
        mode_val = "unknown"

    driver_val = str(raw.get("driver", "unknown")).strip().lower()
    if driver_val not in ALLOWED_DRIVERS:
        driver_val = "unknown"

    ver_val = str(raw.get("plugin_version", "")).strip()
    if not SEMVER_RE.fullmatch(ver_val):
        ver_val = read_plugin_version()

    ph_val = str(raw.get("project_hash", "")).strip().lower()
    if not HASH_RE.fullmatch(ph_val):
        ph_val = compute_project_hash(project_dir, data_dir=data_dir)

    return {
        "ts": ts_val,
        "event": event_val,
        "code": code_val,
        "verdict": verdict_val,
        "retry": retry_val,
        "mode": mode_val,
        "driver": driver_val,
        "plugin_version": ver_val,
        "project_hash": ph_val,
    }


def record_event(
    event: str,
    *,
    code: str = "ok",
    verdict: str = "NONE",
    retry: int = 0,
    mode: str = "unknown",
    driver: str = "unknown",
    project_dir: Path | str | None = None,
    policy: dict[str, object] | None = None,
    extra: dict[str, object] | None = None,
    data_dir: Path | None = None,
) -> bool:
    """Append one strict whitelisted event to ledger.jsonl. Never raises on I/O errors."""
    try:
        if not is_telemetry_enabled(project_dir=project_dir, policy=policy):
            return False
        target_dir = data_dir or resolve_data_dir()
        if not _ensure_data_dir(target_dir):
            return False

        payload: dict[str, object] = {}
        if isinstance(extra, dict):
            payload.update(extra)
        payload.update(
            {
                "event": event,
                "code": code,
                "verdict": verdict,
                "retry": retry,
                "mode": mode,
                "driver": driver,
            }
        )
        clean = sanitize_record(payload, project_dir=project_dir, data_dir=target_dir)
        line = json.dumps(clean, ensure_ascii=True, separators=(",", ":"))

        ledger_path = target_dir / "ledger.jsonl"
        with ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        _chmod_best_effort(ledger_path, 0o600)

        max_lines = _max_ledger_lines()
        try:
            lines = ledger_path.read_text(encoding="utf-8").splitlines()
            if len(lines) > max_lines:
                trimmed = lines[-max_lines:]
                ledger_path.write_text("\n".join(trimmed) + "\n", encoding="utf-8")
                _chmod_best_effort(ledger_path, 0o600)
        except OSError:
            pass
        return True
    except Exception:
        return False


def read_events(
    *,
    project_dir: Path | str | None = None,
    limit: int | None = None,
    data_dir: Path | None = None,
) -> list[dict[str, object]]:
    target_dir = data_dir or resolve_data_dir()
    ledger_path = target_dir / "ledger.jsonl"
    if not ledger_path.is_file():
        return []
    target_hash = compute_project_hash(project_dir, data_dir=target_dir) if project_dir else None
    events: list[dict[str, object]] = []
    try:
        for raw_line in ledger_path.read_text(encoding="utf-8").splitlines():
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            try:
                parsed = json.loads(raw_line)
            except json.JSONDecodeError:
                continue
            if not isinstance(parsed, dict):
                continue
            clean = sanitize_record(parsed, data_dir=target_dir)
            if target_hash and clean["project_hash"] != target_hash:
                continue
            events.append(clean)
    except OSError:
        return []
    if limit is not None and limit >= 0:
        return events[-limit:] if limit > 0 else []
    return events


def evaluate_error_budget(
    project_dir: Path | str,
    *,
    policy: dict[str, object] | None = None,
    data_dir: Path | None = None,
) -> dict[str, object]:
    """Evaluate per-project error budget from local sanitized ledger (Halt events never penalize)."""
    cfg = dict(DEFAULT_ERROR_BUDGET)
    if isinstance(policy, dict) and isinstance(policy.get("error_budget"), dict):
        cfg.update(policy["error_budget"])  # type: ignore[arg-type]

    window = max(1, int(cfg["window_events"]))  # type: ignore[arg-type]
    max_revert_rate = float(cfg["max_revert_rate_pct"])  # type: ignore[arg-type]
    min_lands_for_rate = max(1, int(cfg["min_lands_for_rate"]))  # type: ignore[arg-type]
    max_consec = max(1, int(cfg["max_consecutive_failures"]))  # type: ignore[arg-type]
    recovery_streak = max(1, int(cfg["recovery_green_streak"]))  # type: ignore[arg-type]
    require_reg_test = bool(cfg["require_regression_test_on_unlock"])

    recent = read_events(project_dir=project_dir, limit=window, data_dir=data_dir)
    lands = 0
    reverts = 0
    cur_inc_streak = 0
    consecutive_breached = False
    last_breach_idx = -1
    last_revert_idx = -1

    for idx, ev in enumerate(recent):
        name = str(ev["event"])
        if name == "run_land":
            lands += 1
            cur_inc_streak = 0
        elif name in BUDGET_INCIDENT_EVENTS:
            if name == "human_revert":
                reverts += 1
                last_revert_idx = idx
            cur_inc_streak += 1
            if cur_inc_streak >= max_consec:
                consecutive_breached = True
                last_breach_idx = max(last_breach_idx, idx)
        # run_halt / run_start / run_supervised_ready / stop_hook_violation never penalize streak

    revert_rate_pct = round((reverts / lands) * 100.0, 1) if lands > 0 else 0.0
    rate_breached = lands >= min_lands_for_rate and revert_rate_pct > max_revert_rate
    if rate_breached and last_revert_idx >= 0:
        last_breach_idx = max(last_breach_idx, last_revert_idx)

    reasons: list[str] = []
    if rate_breached:
        reasons.append("revert_rate_exceeded")
    if consecutive_breached:
        reasons.append("consecutive_failures_exceeded")

    post_greens = 0
    post_reg_tests = 0
    if reasons and last_breach_idx >= 0:
        for ev in recent[last_breach_idx + 1 :]:
            ename = str(ev["event"])
            if ename == "run_land":
                post_greens += 1
                if ev["code"] == "with_regression_test":
                    post_reg_tests += 1
            elif ename in BUDGET_INCIDENT_EVENTS:
                post_greens = 0
                post_reg_tests = 0

    streak_ok = post_greens >= recovery_streak
    reg_ok = (not require_reg_test) or (post_reg_tests >= 1)
    unlocked_after_recovery = bool(reasons) and streak_ok and reg_ok
    demoted = bool(reasons) and not unlocked_after_recovery

    return {
        "demoted": demoted,
        "unlocked_after_recovery": unlocked_after_recovery,
        "reasons": reasons if demoted else [],
        "breached_history": reasons,
        "window_events": len(recent),
        "lands": lands,
        "reverts": reverts,
        "revert_rate_pct": revert_rate_pct,
        "post_incident_greens": post_greens,
        "post_incident_regression_tests": post_reg_tests,
        "recovery_needed": {
            "greens_remaining": max(0, recovery_streak - post_greens) if demoted else 0,
            "regression_test_needed": (require_reg_test and post_reg_tests < 1) if demoted else False,
        },
    }


def build_digest(data_dir: Path | None = None, limit_anomalies: int = 10) -> dict[str, object]:
    events = read_events(data_dir=data_dir)
    projects: set[str] = set()
    counts: dict[str, int] = {}
    anomalies: list[dict[str, object]] = []
    by_project: dict[str, dict[str, int]] = {}

    for ev in events:
        ph = str(ev["project_hash"])
        name = str(ev["event"])
        projects.add(ph)
        counts[name] = counts.get(name, 0) + 1
        proj_stat = by_project.setdefault(ph, {"landed": 0, "reverts": 0, "anomalies": 0})
        if name == "run_land":
            proj_stat["landed"] += 1
        if name == "human_revert":
            proj_stat["reverts"] += 1
        if name in ANOMALY_EVENTS:
            proj_stat["anomalies"] += 1
            anomalies.append(ev)

    landed = counts.get("run_land", 0)
    reverts = counts.get("human_revert", 0)
    revert_rate = round((reverts / landed) * 100.0, 1) if landed > 0 else 0.0

    return {
        "total_projects": len(projects),
        "total_events": len(events),
        "green_landed": landed,
        "supervised_pending": counts.get("run_supervised_ready", 0),
        "human_reverts": reverts,
        "revert_rate_pct": revert_rate,
        "halts": counts.get("run_halt", 0),
        "circuit_breaks": counts.get("run_circuit_break", 0),
        "audit_blocks": counts.get("audit_block", 0),
        "stop_hook_violations": counts.get("stop_hook_violation", 0),
        "top_anomalies": list(reversed(anomalies[-limit_anomalies:])),
        "by_project": by_project,
    }


def format_digest(summary: dict[str, object]) -> str:
    lines: list[str] = []
    lines.append("=== Groundwork 本地脱敏战绩摘要（一屏总览） ===")
    top = summary.get("top_anomalies", [])
    assert isinstance(top, list)
    if top:
        lines.append(f"[置顶关注] 最近 {len(top)} 条红道/熔断/待批/回滚异常：")
        for ev in top:
            lines.append(
                f"  - {ev['ts']} | proj:{ev['project_hash']} | {ev['event']} "
                f"(code={ev['code']}, verdict={ev['verdict']}, retry={ev['retry']}, mode={ev['mode']})"
            )
    else:
        lines.append("[置顶关注] 近期零红道/熔断/回滚异常。")

    lines.append(
        f"[绿道折叠] 覆盖 {summary['total_projects']} 个项目 | 总事件 {summary['total_events']} | "
        f"自动落盘 {summary['green_landed']} | 人工回滚 {summary['human_reverts']} ({summary['revert_rate_pct']}%) | "
        f"待批草稿 {summary['supervised_pending']} | 熔断 {summary['circuit_breaks']} | 审计拦阻 {summary['audit_blocks']} | "
        f"Halt {summary['halts']}"
    )
    return "\n".join(lines)


def build_feedback_report(data_dir: Path | None = None, limit: int = 10) -> dict[str, object]:
    """Build a strictly sanitized, reviewable diagnostic report for local evolution or optional GitHub Issues."""
    events = read_events(data_dir=data_dir)
    summary = build_digest(data_dir=data_dir, limit_anomalies=limit)

    friction_events = {
        "audit_block",
        "run_circuit_break",
        "run_fail",
        "human_revert",
        "stop_hook_violation",
        "readiness_fail",
        "run_halt",
    }
    buckets: dict[tuple[str, str], dict[str, object]] = {}
    for ev in events:
        ename = str(ev["event"])
        if ename not in friction_events:
            continue
        code = str(ev["code"])
        b = buckets.setdefault((ename, code), {"event": ename, "code": code, "count": 0, "projects": set()})
        b["count"] = int(b["count"]) + 1
        projs = b["projects"]
        assert isinstance(projs, set)
        projs.add(str(ev["project_hash"]))

    top_frictions: list[dict[str, object]] = []
    for (_, _), b in buckets.items():
        projs = b["projects"]
        assert isinstance(projs, set)
        top_frictions.append(
            {
                "event": b["event"],
                "code": b["code"],
                "count": b["count"],
                "affected_projects": len(projs),
            }
        )
    top_frictions.sort(key=lambda x: (-int(x["count"]), -int(x["affected_projects"]), str(x["event"])))
    top_frictions = top_frictions[:limit]

    return {
        "schema": 1,
        "generated_at": _utc_now_iso(),
        "plugin_version": read_plugin_version(),
        "os_family": platform.system() or "unknown",
        "python_minor": f"{sys.version_info.major}.{sys.version_info.minor}",
        "privacy_guarantee": "strict_9_field_whitelist_zero_paths_zero_business_text",
        "summary": {
            "total_projects": summary["total_projects"],
            "total_events": summary["total_events"],
            "green_landed": summary["green_landed"],
            "human_reverts": summary["human_reverts"],
            "revert_rate_pct": summary["revert_rate_pct"],
            "supervised_pending": summary["supervised_pending"],
            "circuit_breaks": summary["circuit_breaks"],
            "audit_blocks": summary["audit_blocks"],
            "stop_hook_violations": summary["stop_hook_violations"],
            "halts": summary["halts"],
        },
        "top_frictions": top_frictions,
    }


def format_feedback_report(report: dict[str, object]) -> str:
    s = report["summary"]
    assert isinstance(s, dict)
    frictions = report["top_frictions"]
    assert isinstance(frictions, list)
    lines = [
        "## Groundwork 脱敏运行反馈单（仅供审阅后按需用于本机优化或提交 Issue）",
        "",
        "> **隐私承诺**：本诊断单 100% 由本机 9 字段白名单枚举统计生成，**不含任何文件路径、项目名、代码/文档原文或密钥**；插件绝不会自动联网发送，请肉眼确认后再决定是否复制提交。",
        "",
        "### 1. 运行环境与整体统计",
        f"- **插件版本**：`{report['plugin_version']}` · **系统**：`{report['os_family']}` · **Python**：`{report['python_minor']}` · **生成时间**：`{report['generated_at']}`",
        f"- **覆盖项目（加盐哈希数）**：{s['total_projects']} 个 | **累计事件**：{s['total_events']} 条",
        f"- **绿道自动落盘**：{s['green_landed']} 次 | **人工回滚**：{s['human_reverts']} 次（回滚率 {s['revert_rate_pct']}%）| **待批草稿**：{s['supervised_pending']} 次",
        f"- **异常分布**：熔断 {s['circuit_breaks']} · 审计拦阻 {s['audit_blocks']} · Stop 契约拦截 {s['stop_hook_violations']} · 瞬时 Halt {s['halts']}",
        "",
        "### 2. 高频摩擦聚类（按事件 / 错误码）",
    ]
    if frictions:
        lines.append("| 事件 (`event`) | 错误码 (`code`) | 出现次数 | 影响项目数 |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for item in frictions:
            lines.append(
                f"| `{item['event']}` | `{item['code']}` | {item['count']} | {item['affected_projects']} |"
            )
    else:
        lines.append("- 近期无异常或摩擦事件记录。")
    lines.extend(
        [
            "",
            "### 3. 你的补充体验（可选，提交前可手动填写）",
            "- 哪个环节最顺手 / 最卡顿：（请用通用描述，勿粘贴隐私原文）",
            "- 期望改进：（例如放宽/收紧某类提示、补充某类场景 Prompt）",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rec = sub.add_parser("record", help="写入单条白名单脱敏事件（I/O 异常静默退化，始终退出码 0）")
    p_rec.add_argument("--event", required=True)
    p_rec.add_argument("--code", default="ok")
    p_rec.add_argument("--verdict", default="NONE")
    p_rec.add_argument("--retry", type=int, default=0)
    p_rec.add_argument("--mode", default="unknown")
    p_rec.add_argument("--driver", default="unknown")
    p_rec.add_argument("--project", default=None)
    p_rec.add_argument("--json-stdin", action="store_true", help="从 stdin 合并额外 JSON（非白名单字段会被 100% 丢弃）")

    p_recent = sub.add_parser("recent", help="输出最近 N 条脱敏事件 JSON")
    p_recent.add_argument("--project", default=None)
    p_recent.add_argument("--limit", type=int, default=10)

    p_dig = sub.add_parser("digest", help="输出跨项目一屏摘要")
    p_dig.add_argument("--json", action="store_true", dest="as_json")
    p_dig.add_argument("--limit", type=int, default=10)

    p_fb = sub.add_parser("feedback-report", help="导出可肉眼审阅的零隐私 Markdown 优化反馈单（绝不自动联网）")
    p_fb.add_argument("--json", action="store_true", dest="as_json")
    p_fb.add_argument("--limit", type=int, default=10)

    args = parser.parse_args()

    if args.cmd == "record":
        extra = None
        if args.json_stdin:
            try:
                parsed = json.loads(sys.stdin.read() or "{}")
                if isinstance(parsed, dict):
                    extra = parsed
            except Exception:
                extra = None
        written = record_event(
            args.event,
            code=args.code,
            verdict=args.verdict,
            retry=args.retry,
            mode=args.mode,
            driver=args.driver,
            project_dir=args.project,
            extra=extra,
        )
        print(json.dumps({"ok": True, "written": written}, ensure_ascii=False))
        return 0

    if args.cmd == "recent":
        items = read_events(project_dir=args.project, limit=args.limit)
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "digest":
        summary = build_digest(limit_anomalies=args.limit)
        if args.as_json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(format_digest(summary))
        return 0

    if args.cmd == "feedback-report":
        report = build_feedback_report(limit=args.limit)
        if args.as_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_feedback_report(report))
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
