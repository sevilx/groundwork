#!/usr/bin/env python3
"""Groundwork v2.0-beta cross-project friction clustering & tiered self-evolution engine (pure stdlib).

Design invariants:
- Zero new top-level skills: invoked via /gw-distill or CLI.
- Privacy first: clusters ONLY sanitized ledger (event, code, project_hash) counts; zero raw paths.
- Tiered promotion gate:
  * GREEN tier (regression tests, references, docs, examples): verified inside an isolated temp copy
    (validate.py + unittest + test_hooks.mjs) before hot-updating local installed plugin with a
    reversible rollback snapshot.
  * RED tier (plugin.json, hooks.json, agents, rules, core security/audit scripts, CI/release):
    HARD BLOCKED from automatic hot-update; outputs a human-approval checklist only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gw_ledger  # noqa: E402
import gw_protocol  # noqa: E402

FRICTION_EVENTS = {
    "audit_block",
    "run_circuit_break",
    "run_fail",
    "human_revert",
    "stop_hook_violation",
    "readiness_fail",
    "run_halt",
}

GREEN_EVOLUTION_PATHS = (
    "scripts/test_*.py",
    "scripts/test_*.mjs",
    "skills/*/references/**",
    "docs/**",
    "examples/**",
)

RED_EVOLUTION_PATHS = (
    "plugin.json",
    "hooks.json",
    "agents/**",
    "rules/**",
    ".github/**",
    "scripts/gw_land.py",
    "scripts/gw_protocol.py",
    "scripts/gw_ledger.py",
    "scripts/gw_evolve.py",
    "scripts/validate.py",
    "scripts/gw-session-start.mjs",
    "scripts/gw-stop-check.mjs",
)

SKIP_DIFF_DIRS = {".git", "__pycache__", ".tmp", "dist", ".groundwork", "node_modules"}
MAX_PLUGIN_SNAPSHOTS = 5

CLUSTER_PLAYBOOK: dict[tuple[str, str], tuple[str, str]] = {
    ("stop_hook_violation", "stop_contract_violation"): (
        "green",
        "检查 state.md 黑话正则是否存在误报或漏报，补充 test_hooks.mjs 回归用例并更新参考指南",
    ),
    ("run_halt", "budget_exceeded"): (
        "green",
        "校准默认含缓存 max_tokens 预算或拆分任务粒度，补充参数参考说明",
    ),
    ("audit_block", "draft_marker_missing"): (
        "green",
        "在草稿模板与回归测试中强化 draft_markers 示例提示",
    ),
    ("audit_block", "anti_cheat_skip"): (
        "green",
        "补充反洗白测试样例与验证指南，不放宽任何检测规则",
    ),
    ("audit_block", "tamper_protected"): (
        "red",
        "涉及受保护裁判区篡改拦截，严禁自动放宽安全红线；请人工审查项目权限与提示词",
    ),
    ("audit_block", "fingerprint_drift"): (
        "red",
        "涉及不可变原件指纹漂移，严禁自动改写红线规则；请人工核查目录边界",
    ),
    ("human_revert", "rollback"): (
        "red",
        "高频人工回滚说明前置验真门禁存在盲区；请先补齐确定性回归测试，再由人工评审放行",
    ),
    ("run_circuit_break", "circuit_break"): (
        "red",
        "高频 2 次熔断表明任务拆分或规格模糊；请人工检视 .groundwork/decisions.md 并补门禁",
    ),
}


def cluster_friction(
    *,
    data_dir: Path | None = None,
    min_count: int = 1,
    limit: int = 15,
) -> dict[str, object]:
    """Aggregate cross-project friction patterns from local sanitized ledger.jsonl."""
    events = gw_ledger.read_events(data_dir=data_dir)
    buckets: dict[tuple[str, str], dict[str, object]] = {}
    all_projects: set[str] = set()

    for ev in events:
        ph = str(ev["project_hash"])
        all_projects.add(ph)
        ename = str(ev["event"])
        if ename not in FRICTION_EVENTS:
            continue
        code = str(ev["code"])
        key = (ename, code)
        b = buckets.setdefault(
            key,
            {"event": ename, "code": code, "count": 0, "projects": set(), "last_ts": ""},
        )
        b["count"] = int(b["count"]) + 1
        proj_set = b["projects"]
        assert isinstance(proj_set, set)
        proj_set.add(ph)
        if str(ev["ts"]) > str(b["last_ts"]):
            b["last_ts"] = str(ev["ts"])

    clusters: list[dict[str, object]] = []
    for (ename, code), b in buckets.items():
        cnt = int(b["count"])
        if cnt < min_count:
            continue
        proj_set = b["projects"]
        assert isinstance(proj_set, set)
        tier, suggestion = CLUSTER_PLAYBOOK.get(
            (ename, code),
            (
                "red",
                "未归类高频摩擦，默认归入红道由人工审阅并决定是否补充门禁或回归测试",
            ),
        )
        clusters.append(
            {
                "event": ename,
                "code": code,
                "count": cnt,
                "affected_projects": len(proj_set),
                "last_ts": str(b["last_ts"]),
                "tier": tier,
                "suggestion": suggestion,
            }
        )

    clusters.sort(key=lambda x: (-int(x["count"]), -int(x["affected_projects"]), str(x["event"])))
    clusters = clusters[:limit]

    return {
        "schema": 1,
        "total_events_scanned": len(events),
        "total_projects": len(all_projects),
        "cluster_count": len(clusters),
        "green_clusters": sum(1 for c in clusters if c["tier"] == "green"),
        "red_clusters": sum(1 for c in clusters if c["tier"] == "red"),
        "clusters": clusters,
    }


def format_clusters(report: dict[str, object]) -> str:
    lines = [
        "=== Groundwork 跨项目摩擦聚类与分级进化建议（100% 本地脱敏） ===",
        f"扫描事件: {report['total_events_scanned']} | 覆盖项目哈希数: {report['total_projects']} | "
        f"聚类数: {report['cluster_count']} (绿道 {report['green_clusters']} / 红道 {report['red_clusters']})",
    ]
    clusters = report.get("clusters", [])
    assert isinstance(clusters, list)
    if not clusters:
        lines.append("当前无达到阈值的跨项目摩擦聚类。")
        return "\n".join(lines)
    for c in clusters:
        tag = "[GREEN 可隔离验通热更]" if c["tier"] == "green" else "[RED 仅人工审批]"
        lines.append(
            f"- {tag} {c['event']}/{c['code']} | 频次={c['count']} | 影响项目={c['affected_projects']} | "
            f"建议：{c['suggestion']}"
        )
    lines.append("提示：运行 `python3 -B scripts/gw_ledger.py feedback-report` 可导出零隐私 Markdown 诊断反馈单。")
    return "\n".join(lines)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _snapshot_tree_hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not root.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIFF_DIRS)
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        for fn in sorted(filenames):
            if fn.endswith((".pyc", ".pyo")) or fn in {".DS_Store", ".groundwork-deny.local"}:
                continue
            rel = f"{rel_dir}/{fn}" if rel_dir else fn
            full = Path(dirpath) / fn
            if full.is_file() and not full.is_symlink():
                out[rel] = _sha256_file(full)
    return out


def classify_plugin_diff(source_dir: Path, target_dir: Path) -> dict[str, object]:
    src_hashes = _snapshot_tree_hashes(source_dir)
    dst_hashes = _snapshot_tree_hashes(target_dir)
    added = sorted(set(src_hashes) - set(dst_hashes))
    deleted = sorted(set(dst_hashes) - set(src_hashes))
    modified = sorted(k for k in (set(src_hashes) & set(dst_hashes)) if src_hashes[k] != dst_hashes[k])
    changed = sorted(set(added) | set(modified) | set(deleted))

    red_hits: list[str] = []
    green_hits: list[str] = []
    for rel in changed:
        if gw_protocol.match_any(rel, RED_EVOLUTION_PATHS) or not gw_protocol.match_any(rel, GREEN_EVOLUTION_PATHS):
            red_hits.append(rel)
        else:
            green_hits.append(rel)

    tier = "red" if (red_hits or deleted) else "green"
    return {
        "tier": tier,
        "changed": changed,
        "added": added,
        "modified": modified,
        "deleted": deleted,
        "green_paths": green_hits,
        "red_paths": red_hits,
    }


def verify_isolated_copy(source_dir: Path, *, skip_node_hooks: bool = False) -> dict[str, object]:
    """Copy candidate plugin into an isolated temp directory and run full validation & tests."""
    steps: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory(prefix="gw-evolve-iso-") as td:
        env = dict(
            os.environ,
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
            GROUNDWORK_DATA_DIR=str(Path(td) / "iso-ledger"),
            GROUNDWORK_EVOLVE_ISOLATED="1",
        )
        env.pop("GROUNDWORK_TELEMETRY", None)
        iso = Path(td) / "plugin"
        shutil.copytree(
            source_dir,
            iso,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".tmp", "dist", ".groundwork", "*.pyc"),
        )
        checks: list[tuple[str, list[str]]] = [
            ("validate", [sys.executable, "-B", "scripts/validate.py"]),
            ("unittest", [sys.executable, "-B", "-m", "unittest", "discover", "-s", "scripts", "-p", "test_*.py"]),
        ]
        if not skip_node_hooks and shutil.which("node") and (iso / "scripts" / "test_hooks.mjs").is_file():
            checks.append(("node_hooks", ["node", "--test", "scripts/test_hooks.mjs"]))

        for name, cmd in checks:
            proc = subprocess.run(cmd, cwd=str(iso), env=env, text=True, encoding="utf-8", capture_output=True)
            ok = proc.returncode == 0
            steps.append(
                {
                    "name": name,
                    "ok": ok,
                    "returncode": proc.returncode,
                    "tail": ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-400:],
                }
            )
            if not ok:
                return {"ok": False, "steps": steps}
    return {"ok": True, "steps": steps}


def _snapshots_root(data_dir: Path | None = None) -> Path:
    return (data_dir or gw_ledger.resolve_data_dir()) / "plugin-snapshots"


def _prune_plugin_snapshots(snap_root: Path, keep_id: str) -> None:
    if not snap_root.is_dir():
        return
    dirs = sorted((d for d in snap_root.iterdir() if d.is_dir() and d.name != keep_id), key=lambda p: p.stat().st_mtime)
    excess = len(dirs) - (MAX_PLUGIN_SNAPSHOTS - 1)
    for d in dirs[: max(0, excess)]:
        shutil.rmtree(d, ignore_errors=True)


def promote_green_evolution(
    source_dir: Path | str,
    target_dir: Path | str,
    *,
    apply: bool = False,
    data_dir: Path | None = None,
    skip_node_hooks: bool = False,
) -> dict[str, object]:
    """Verify and promote GREEN-tier plugin refinements only; hard-block RED-tier changes."""
    src = Path(source_dir).expanduser().resolve()
    dst = Path(target_dir).expanduser().resolve()
    if not src.is_dir() or not (src / "plugin.json").is_file():
        return {"ok": False, "code": "invalid_source", "error": f"无效源插件目录: {src}"}
    if not dst.is_dir() or not (dst / "plugin.json").is_file():
        return {"ok": False, "code": "invalid_target", "error": f"无效目标本机插件目录: {dst}"}

    diff = classify_plugin_diff(src, dst)
    if not diff["changed"]:
        return {"ok": True, "mode": "noop", "tier": "green", "changed": [], "note": "源与本机插件无差异"}

    if diff["tier"] != "green":
        return {
            "ok": False,
            "code": "red_tier_blocked",
            "tier": "red",
            "requires_human_approval": True,
            "blocked_paths": diff["red_paths"] or diff["deleted"],
            "error": "检测到红道路径变更或文件删除（涉及安全红线/契约/发版清单），严禁自动热更新，请人工审阅执行",
        }

    iso = verify_isolated_copy(src, skip_node_hooks=skip_node_hooks)
    if not iso["ok"]:
        return {
            "ok": False,
            "code": "isolated_verification_failed",
            "tier": "green",
            "verification": iso,
            "error": "隔离副本验通失败，已阻断热更新",
        }

    if not apply:
        return {
            "ok": True,
            "mode": "dry-run",
            "tier": "green",
            "verified": True,
            "changed": diff["changed"],
            "verification": iso,
        }

    # Save rollback snapshot of affected target files
    snap_root = _snapshots_root(data_dir)
    snap_root.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        try:
            os.chmod(snap_root, 0o700)
        except OSError:
            pass

    snap_id = f"plug-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
    snap_dir = snap_root / snap_id
    snap_files = snap_dir / "files"
    snap_files.mkdir(parents=True, exist_ok=True)

    changed_list: list[str] = list(diff["changed"])  # type: ignore[arg-type]
    added_list: list[str] = list(diff["added"])  # type: ignore[arg-type]
    for rel in changed_list:
        old_file = dst / rel
        if old_file.is_file():
            backup = snap_files / rel
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old_file, backup)

    manifest = {
        "schema": 1,
        "snapshot_id": snap_id,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "changed": changed_list,
        "added": added_list,
    }
    (snap_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for rel in changed_list:
        src_file = src / rel
        dst_file = dst / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)

    _prune_plugin_snapshots(snap_root, snap_id)
    return {
        "ok": True,
        "mode": "apply",
        "tier": "green",
        "verified": True,
        "snapshot_id": snap_id,
        "changed": changed_list,
        "rollback_cmd": f"python3 -B scripts/gw_evolve.py rollback-plugin --target {dst} --snapshot-id {snap_id}",
    }


def rollback_plugin_snapshot(
    target_dir: Path | str,
    snapshot_id: str,
    *,
    data_dir: Path | None = None,
) -> dict[str, object]:
    dst = Path(target_dir).expanduser().resolve()
    snap_dir = _snapshots_root(data_dir) / snapshot_id
    manifest_path = snap_dir / "manifest.json"
    if not manifest_path.is_file():
        return {"ok": False, "error": f"未找到插件快照: {snapshot_id}"}

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for rel in manifest.get("added", []):
        p = dst / rel
        if p.is_file():
            p.unlink(missing_ok=True)

    snap_files = snap_dir / "files"
    if snap_files.is_dir():
        for src in snap_files.rglob("*"):
            if not src.is_file():
                continue
            rel = src.relative_to(snap_files)
            target_file = dst / rel
            target_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target_file)

    return {"ok": True, "snapshot_id": snapshot_id, "restored": manifest.get("changed", [])}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cl = sub.add_parser("cluster", help="基于本机脱敏 ledger.jsonl 聚类跨项目高频摩擦并分红绿道建议")
    p_cl.add_argument("--min-count", type=int, default=1)
    p_cl.add_argument("--limit", type=int, default=15)
    p_cl.add_argument("--json", action="store_true", dest="as_json")

    p_pr = sub.add_parser("promote", help="隔离副本全绿验通后对本机插件执行绿道热更新（红道硬阻断）")
    p_pr.add_argument("--source", type=Path, required=True, help="候选插件源目录")
    p_pr.add_argument("--target", type=Path, required=True, help="本机已安装插件目录")
    p_pr.add_argument("--apply", action="store_true", help="真正写入并留回滚快照（省略时默认 dry-run）")
    p_pr.add_argument("--skip-node-hooks", action="store_true")

    p_rb = sub.add_parser("rollback-plugin", help="按 snapshot-id 一键回滚本机插件热更新")
    p_rb.add_argument("--target", type=Path, required=True)
    p_rb.add_argument("--snapshot-id", required=True)

    args = parser.parse_args()

    if args.cmd == "cluster":
        rep = cluster_friction(min_count=args.min_count, limit=args.limit)
        if args.as_json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print(format_clusters(rep))
        return 0

    if args.cmd == "promote":
        res = promote_green_evolution(
            args.source,
            args.target,
            apply=args.apply,
            skip_node_hooks=args.skip_node_hooks,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.cmd == "rollback-plugin":
        res = rollback_plugin_snapshot(args.target, args.snapshot_id)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
