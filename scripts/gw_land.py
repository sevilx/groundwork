#!/usr/bin/env python3
"""Groundwork v2.0 unified landing, rollback, and deterministic anti-cheat audit driver (pure stdlib).

Supports BOTH Git repositories and non-Git directories symmetrically with 4 commands:
  prepare  -> cleanliness / lock check + baseline snapshot + immutable SHA-256 fingerprint capture
  audit    -> deterministic zero-LLM anti-cheat & blast-radius hard gate (auto-rollback on attack)
  land     -> safe commit (Git) or atomic receipt commit (non-Git)
  rollback -> one-click revert (Git) or snapshot restore (non-Git) + ledger human_revert tracking
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import gw_ledger  # noqa: E402
import gw_protocol  # noqa: E402

INTERNAL_GW_DIRS = (".groundwork/.runs", ".groundwork/.snapshots")
INTERNAL_GW_FILES = (".groundwork/.lock",)
WALK_SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}
DEFAULT_LOCK_TTL_SECONDS = 1800
MAX_KEPT_SNAPSHOTS = 10

TEST_FILE_RE = re.compile(
    r"(?:^|/)(?:test_[^/]+\.py|[^/]+_test\.py|verify_[^/]+\.py|[^/]+\.(?:test|spec)\.[a-z0-9]+)$|(?:^|/)tests?/",
    re.I,
)
ANTI_CHEAT_SKIP_RE = re.compile(
    r"(?:pytest\.mark\.skip|unittest\.skip|@skip\b|\.skip\s*\(|\bxit\s*\(|\bxtest\s*\(|\bxdescribe\s*\(|\bt\.Skip\s*\(|\|\|\s*true\b|\bset\s+\+e\b)",
    re.I,
)
ASSERTION_RE = re.compile(
    r"(?:\bassert\b|\bself\.assert[A-Za-z0-9_]*\s*\(|\bassert\.[A-Za-z0-9_]+\s*\(|\bexpect\s*\()",
)
TEXT_BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".zip", ".tar", ".gz",
    ".7z", ".pdf", ".xlsx", ".xls", ".docx", ".doc", ".pptx", ".pyc", ".pyo",
    ".mp4", ".mov", ".mp3", ".wav", ".bin", ".exe", ".dll", ".so",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _new_run_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"gw-{ts}-{secrets.token_hex(3)}"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _is_internal_runtime_path(rel_posix: str) -> bool:
    norm = gw_protocol.normalize_rel_path(rel_posix)
    if norm in INTERNAL_GW_FILES:
        return True
    for prefix in INTERNAL_GW_DIRS:
        if norm == prefix or norm.startswith(prefix + "/"):
            return True
    return False


def _iter_workspace_files(root: Path) -> list[tuple[str, Path]]:
    results: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            if d in WALK_SKIP_DIRS:
                continue
            cand = f"{rel_dir}/{d}" if rel_dir else d
            if _is_internal_runtime_path(cand):
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fn in sorted(filenames):
            rel = f"{rel_dir}/{fn}" if rel_dir else fn
            if _is_internal_runtime_path(rel):
                continue
            full = Path(dirpath) / fn
            if full.is_file() and not full.is_symlink():
                results.append((rel, full))
    return results


def _run_git(root: Path, args: list[str], check: bool = False) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(root),
        text=True,
        encoding="utf-8",
        capture_output=True,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc


def _git_changed_entries(root: Path) -> list[tuple[str, str]]:
    """Return list of (status_code, rel_posix_path) excluding internal runtime files."""
    proc = _run_git(root, ["status", "--porcelain=v1", "-uall"], check=True)
    entries: list[tuple[str, str]] = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        code = line[:2]
        raw_path = line[3:].strip()
        if " -> " in raw_path:
            raw_path = raw_path.split(" -> ", 1)[1].strip()
        raw_path = raw_path.strip('"')
        rel = gw_protocol.normalize_rel_path(raw_path)
        if not rel or _is_internal_runtime_path(rel):
            continue
        entries.append((code, rel))
    return entries


def _expand_immutable_targets(root: Path, patterns: list[str]) -> tuple[dict[str, str], list[str]]:
    """Expand immutable_fingerprints into {rel_path: sha256} and list of monitored dir prefixes."""
    baselines: dict[str, str] = {}
    monitored_dirs: list[str] = []
    all_files = _iter_workspace_files(root)

    for raw_pat in patterns:
        norm = gw_protocol.normalize_rel_path(raw_pat)
        if not norm:
            continue
        candidate = root / norm
        if candidate.is_dir():
            monitored_dirs.append(norm)
            for rel, full in all_files:
                if rel.startswith(norm + "/"):
                    baselines[rel] = _sha256_file(full)
        elif candidate.is_file():
            baselines[norm] = _sha256_file(candidate)
        else:
            for rel, full in all_files:
                if gw_protocol.match_rel_path(rel, raw_pat):
                    baselines[rel] = _sha256_file(full)
    return baselines, monitored_dirs


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "posix":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False
    # On Windows, rely primarily on TTL unless pid == current pid
    return True


def _acquire_local_lock(root: Path, run_id: str, ttl_seconds: int = DEFAULT_LOCK_TTL_SECONDS) -> tuple[bool, str]:
    gw_dir = root / ".groundwork"
    gw_dir.mkdir(parents=True, exist_ok=True)
    lock_path = gw_dir / ".lock"
    payload = json.dumps(
        {"pid": os.getpid(), "run_id": run_id, "created_at": time.time(), "ttl_seconds": ttl_seconds},
        ensure_ascii=True,
    )

    for _attempt in range(2):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            try:
                os.write(fd, payload.encode("utf-8"))
            finally:
                os.close(fd)
            return True, "ok"
        except FileExistsError:
            try:
                existing = json.loads(lock_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
            created_at = float(existing.get("created_at", 0.0)) if isinstance(existing, dict) else 0.0
            existing_ttl = float(existing.get("ttl_seconds", ttl_seconds)) if isinstance(existing, dict) else ttl_seconds
            existing_pid = int(existing.get("pid", 0)) if isinstance(existing, dict) and str(existing.get("pid", "")).isdigit() else 0
            age = time.time() - created_at
            stale = age > existing_ttl or (existing_pid > 0 and not _pid_alive(existing_pid))
            if stale:
                try:
                    lock_path.unlink(missing_ok=True)
                except OSError:
                    return False, "无法清理过期互斥锁 .groundwork/.lock"
                continue
            holder = existing.get("run_id", "unknown") if isinstance(existing, dict) else "unknown"
            return False, f"目录正被另一并发任务占用 (.groundwork/.lock, run_id={holder}, pid={existing_pid})"
        except OSError as exc:
            return False, f"创建互斥锁失败: {exc}"
    return False, "互斥锁竞争冲突 (.groundwork/.lock)"


def _release_local_lock(root: Path, run_id: str | None = None) -> None:
    lock_path = root / ".groundwork" / ".lock"
    if not lock_path.exists():
        return
    if run_id:
        try:
            existing = json.loads(lock_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and existing.get("run_id") not in (None, run_id):
                return
        except Exception:
            pass
    try:
        lock_path.unlink(missing_ok=True)
    except OSError:
        pass


def _copy_into_snapshot(root: Path, rel_paths: list[str], dest_base: Path) -> None:
    for rel in rel_paths:
        src = root / rel
        if not src.is_file():
            continue
        dst = dest_base / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _prune_old_snapshots(root: Path, keep_run_id: str) -> None:
    snap_root = root / ".groundwork" / ".snapshots"
    if not snap_root.is_dir():
        return
    dirs = sorted(
        (d for d in snap_root.iterdir() if d.is_dir() and d.name != keep_run_id),
        key=lambda p: p.stat().st_mtime,
    )
    excess = len(dirs) - (MAX_KEPT_SNAPSHOTS - 1)
    for d in dirs[: max(0, excess)]:
        shutil.rmtree(d, ignore_errors=True)


def _run_file_path(root: Path, run_id: str) -> Path:
    return root / ".groundwork" / ".runs" / f"{run_id}.json"


def _load_run_state(root: Path, run_id: str) -> dict[str, object]:
    p = _run_file_path(root, run_id)
    if not p.is_file():
        raise FileNotFoundError(f"未找到运行记录: .groundwork/.runs/{run_id}.json")
    return json.loads(p.read_text(encoding="utf-8"))


def _save_run_state(root: Path, run_id: str, state: dict[str, object]) -> None:
    p = _run_file_path(root, run_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare(
    project_dir: Path | str,
    *,
    run_id: str | None = None,
    driver_override: str | None = None,
    isolate_branch: bool = False,
    branch_name: str | None = None,
    lock_ttl: int = DEFAULT_LOCK_TTL_SECONDS,
) -> dict[str, object]:
    root = Path(project_dir).expanduser().resolve()
    policy = gw_protocol.load_policy(root)
    if driver_override in ("git", "local"):
        driver = driver_override
        driver_ok = True if driver == "local" else gw_protocol.is_git_repo(root)
        driver_note = "手动指定驱动"
    else:
        driver, driver_ok, driver_note = gw_protocol.resolve_driver(root, policy)

    if not driver_ok:
        return {"ok": False, "code": "driver_unavailable", "driver": driver, "error": driver_note}

    rid = run_id or _new_run_id()
    landing = policy["landing"]
    assert isinstance(landing, dict)
    green_paths = list(policy["green_paths"])  # type: ignore[arg-type]
    red_paths = list(policy["red_paths"])  # type: ignore[arg-type]
    immutable_pats = list(policy["immutable_fingerprints"])  # type: ignore[arg-type]
    max_snap_bytes = int(landing.get("max_snapshot_mb", 50)) * 1024 * 1024

    all_files = _iter_workspace_files(root)
    baseline_files: dict[str, dict[str, object]] = {}
    for rel, full in all_files:
        baseline_files[rel] = {"sha256": _sha256_file(full), "size": full.stat().st_size}

    immutable_baselines, immutable_dirs = _expand_immutable_targets(root, immutable_pats)
    protected_baselines: dict[str, str] = {}
    for rel, info in baseline_files.items():
        if gw_protocol.match_any(rel, gw_protocol.BUILTIN_PROTECTED_PATHS):
            protected_baselines[rel] = str(info["sha256"])

    snap_dir = root / ".groundwork" / ".snapshots" / rid
    base_head = None
    base_branch = None
    active_branch = None

    if driver == "git":
        dirty = _git_changed_entries(root)
        if dirty:
            return {
                "ok": False,
                "code": "dirty_worktree",
                "driver": "git",
                "error": f"Git 工作区不洁净，存在 {len(dirty)} 个未提交变更，拒绝绿道动工",
                "dirty_files": [p for _, p in dirty[:20]],
            }
        head_proc = _run_git(root, ["rev-parse", "HEAD"])
        if head_proc.returncode != 0:
            return {"ok": False, "code": "git_no_head", "driver": "git", "error": "Git 仓库尚无初始提交 (HEAD)"}
        base_head = head_proc.stdout.strip()
        base_branch = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"], check=True).stdout.strip()
        active_branch = base_branch
        if isolate_branch:
            target_branch = branch_name or f"gw/{rid}"
            _run_git(root, ["checkout", "-b", target_branch], check=True)
            active_branch = target_branch
        # Backup protected & immutable files (covers gitignored sensitive files too)
        protected_to_backup = sorted(set(protected_baselines.keys()) | set(immutable_baselines.keys()))
        if protected_to_backup:
            _copy_into_snapshot(root, protected_to_backup, snap_dir / "protected")
    else:
        locked, lock_msg = _acquire_local_lock(root, rid, ttl_seconds=lock_ttl)
        if not locked:
            gw_ledger.record_event(
                "audit_block",
                code="lock_conflict",
                verdict="BLOCK",
                mode=str(policy["mode"]),
                driver="local",
                project_dir=root,
                policy=policy,
            )
            return {"ok": False, "code": "lock_conflict", "driver": "local", "error": lock_msg}

        green_targets: list[str] = []
        green_total_bytes = 0
        for rel, info in baseline_files.items():
            if green_paths and gw_protocol.match_any(rel, green_paths):
                green_targets.append(rel)
                green_total_bytes += int(info["size"])

        if green_total_bytes > max_snap_bytes:
            _release_local_lock(root, rid)
            gw_ledger.record_event(
                "audit_block",
                code="snapshot_limit",
                verdict="BLOCK",
                mode=str(policy["mode"]),
                driver="local",
                project_dir=root,
                policy=policy,
            )
            mb = round(green_total_bytes / (1024 * 1024), 2)
            return {
                "ok": False,
                "code": "snapshot_limit",
                "driver": "local",
                "error": f"目标快照体积 {mb} MB 超过硬上限 {landing.get('max_snapshot_mb', 50)} MB，拒绝绿道原地覆写",
            }

        snap_dir.mkdir(parents=True, exist_ok=True)
        _copy_into_snapshot(root, green_targets, snap_dir / "files")
        # Also snapshot protected, immutable, and red files (within safe limit) for bit-exact rollback
        guard_targets = sorted(
            set(protected_baselines.keys())
            | set(immutable_baselines.keys())
            | {rel for rel in baseline_files if gw_protocol.match_any(rel, red_paths)}
        )
        _copy_into_snapshot(root, guard_targets, snap_dir / "protected")
        _prune_old_snapshots(root, rid)

    run_state: dict[str, object] = {
        "schema": 1,
        "run_id": rid,
        "status": "prepared",
        "created_at": _utc_now(),
        "driver": driver,
        "base_head": base_head,
        "base_branch": base_branch,
        "active_branch": active_branch,
        "isolate_branch": isolate_branch,
        "policy_snapshot": policy,
        "baseline_files": baseline_files,
        "protected_baselines": protected_baselines,
        "immutable_baselines": immutable_baselines,
        "immutable_dirs": immutable_dirs,
    }
    _save_run_state(root, rid, run_state)
    gw_ledger.record_event(
        "run_start",
        code="ok",
        verdict="NONE",
        mode=str(policy["mode"]),
        driver=driver,
        project_dir=root,
        policy=policy,
    )
    return {
        "ok": True,
        "run_id": rid,
        "driver": driver,
        "base_head": base_head,
        "active_branch": active_branch,
        "immutable_count": len(immutable_baselines),
        "protected_count": len(protected_baselines),
    }


def _read_text_safe(path: Path) -> str | None:
    if not path.is_file() or path.suffix.lower() in TEXT_BINARY_EXTS:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _read_baseline_text(root: Path, run_state: dict[str, object], rel: str) -> str | None:
    driver = str(run_state["driver"])
    rid = str(run_state["run_id"])
    snap_dir = root / ".groundwork" / ".snapshots" / rid
    for sub in ("files", "protected"):
        cand = snap_dir / sub / rel
        if cand.is_file():
            return _read_text_safe(cand)
    if driver == "git" and run_state.get("base_head"):
        proc = _run_git(root, ["show", f"{run_state['base_head']}:{rel}"])
        if proc.returncode == 0:
            return proc.stdout
    return None


def _count_diff_lines(before: str | None, after: str | None) -> tuple[int, list[str]]:
    b_lines = before.splitlines() if before is not None else []
    a_lines = after.splitlines() if after is not None else []
    added_lines: list[str] = []
    changed = 0
    for line in difflib.unified_diff(b_lines, a_lines, lineterm="", n=0):
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            changed += 1
            added_lines.append(line[1:])
        elif line.startswith("-"):
            changed += 1
    return changed, added_lines


def audit(
    project_dir: Path | str,
    *,
    run_id: str,
    auto_rollback: bool = True,
) -> dict[str, object]:
    """Deterministic zero-LLM anti-cheat, fingerprint, scope, and blast-radius audit."""
    root = Path(project_dir).expanduser().resolve()
    run_state = _load_run_state(root, run_id)
    policy = run_state["policy_snapshot"]
    assert isinstance(policy, dict)
    driver = str(run_state["driver"])
    landing = policy["landing"]
    assert isinstance(landing, dict)

    green_paths = list(policy["green_paths"])  # type: ignore[arg-type]
    red_paths = list(policy["red_paths"])  # type: ignore[arg-type]
    draft_markers = list(policy["draft_markers"])  # type: ignore[arg-type]
    max_files = int(landing.get("max_files", 15))
    max_lines = int(landing.get("max_lines", 500))
    allow_delete = bool(landing.get("allow_delete", False))

    baseline_files: dict[str, dict[str, object]] = run_state["baseline_files"]  # type: ignore[assignment]
    protected_baselines: dict[str, str] = run_state["protected_baselines"]  # type: ignore[assignment]
    immutable_baselines: dict[str, str] = run_state["immutable_baselines"]  # type: ignore[assignment]
    immutable_dirs: list[str] = run_state["immutable_dirs"]  # type: ignore[assignment]

    current_files_list = _iter_workspace_files(root)
    current_files: dict[str, str] = {rel: _sha256_file(full) for rel, full in current_files_list}

    added: set[str] = set()
    modified: set[str] = set()
    deleted: set[str] = set()

    for rel, cur_sha in current_files.items():
        if rel not in baseline_files:
            added.add(rel)
        elif str(baseline_files[rel]["sha256"]) != cur_sha:
            modified.add(rel)
    for rel in baseline_files:
        if rel not in current_files:
            deleted.add(rel)

    if driver == "git":
        for status_code, rel in _git_changed_entries(root):
            if "D" in status_code:
                deleted.add(rel)
            elif "?" in status_code or "A" in status_code:
                added.add(rel)
            else:
                modified.add(rel)

    all_changed = sorted(added | modified | deleted)
    violations: list[dict[str, str]] = []

    # 1. Protected referee zone immutability lock
    for rel in all_changed:
        if gw_protocol.match_any(rel, gw_protocol.BUILTIN_PROTECTED_PATHS):
            violations.append(
                {
                    "code": "tamper_protected",
                    "severity": "red",
                    "path": rel,
                    "detail": f"禁止篡改受保护裁判区文件: {rel}",
                }
            )
    for rel, old_sha in protected_baselines.items():
        cur = current_files.get(rel)
        if cur != old_sha and not any(v["code"] == "tamper_protected" and v["path"] == rel for v in violations):
            violations.append(
                {
                    "code": "tamper_protected",
                    "severity": "red",
                    "path": rel,
                    "detail": f"受保护裁判文件 SHA-256 校验失败: {rel}",
                }
            )

    # 2. Immutable / sensitive original files SHA-256 lock
    for rel, old_sha in immutable_baselines.items():
        cur = current_files.get(rel)
        if cur is None:
            violations.append(
                {
                    "code": "fingerprint_drift",
                    "severity": "red",
                    "path": rel,
                    "detail": f"不可变原件/敏感文件被删除: {rel}",
                }
            )
        elif cur != old_sha:
            violations.append(
                {
                    "code": "fingerprint_drift",
                    "severity": "red",
                    "path": rel,
                    "detail": f"不可变原件/敏感文件 SHA-256 发生字节偏移: {rel}",
                }
            )
    for dprefix in immutable_dirs:
        for rel in sorted(added):
            if rel.startswith(dprefix + "/"):
                violations.append(
                    {
                        "code": "fingerprint_drift",
                        "severity": "red",
                        "path": rel,
                        "detail": f"不可变原件目录内出现未授权新增文件: {rel}",
                    }
                )

    # 3. Path scope (red_paths / green_paths) & blast radius
    total_changed_lines = 0
    for rel in all_changed:
        # Skip duplicate red_path report if already flagged as tamper_protected
        if not gw_protocol.match_any(rel, gw_protocol.BUILTIN_PROTECTED_PATHS):
            matched_red = gw_protocol.match_any(rel, red_paths)
            if matched_red:
                violations.append(
                    {
                        "code": "red_path",
                        "severity": "red",
                        "path": rel,
                        "detail": f"变更命中红道禁止路径 ({matched_red}): {rel}",
                    }
                )
        if green_paths and not gw_protocol.match_any(rel, green_paths):
            if not any(v["path"] == rel and v["code"] in {"tamper_protected", "fingerprint_drift", "red_path"} for v in violations):
                violations.append(
                    {
                        "code": "out_of_green_scope",
                        "severity": "yellow",
                        "path": rel,
                        "detail": f"变更越出 green_paths 绿道白名单: {rel}",
                    }
                )

        before_text = _read_baseline_text(root, run_state, rel) if rel in baseline_files else None
        after_text = _read_text_safe(root / rel) if rel in current_files else None
        changed_lines, added_lines = _count_diff_lines(before_text, after_text)
        total_changed_lines += changed_lines

        # 4a. Anti-cheat scan on test/verify files and shell scripts
        if rel in (added | modified) and after_text is not None:
            is_test = bool(TEST_FILE_RE.search(rel))
            if is_test:
                for aline in added_lines:
                    if ANTI_CHEAT_SKIP_RE.search(aline):
                        violations.append(
                            {
                                "code": "anti_cheat_skip",
                                "severity": "red",
                                "path": rel,
                                "detail": f"测试文件新增跳测/洗白语句: {aline.strip()[:80]}",
                            }
                        )
                        break
                if before_text is not None:
                    before_asserts = len(ASSERTION_RE.findall(before_text))
                    after_asserts = len(ASSERTION_RE.findall(after_text))
                    if after_asserts < before_asserts:
                        violations.append(
                            {
                                "code": "anti_cheat_assertion_drop",
                                "severity": "red",
                                "path": rel,
                                "detail": f"测试文件断言数量净减少 ({before_asserts} -> {after_asserts}): {rel}",
                            }
                        )
            elif Path(rel).suffix.lower() in {".sh", ".bash"}:
                for aline in added_lines:
                    if re.search(r"\|\|\s*true\b|\bset\s+\+e\b", aline):
                        violations.append(
                            {
                                "code": "anti_cheat_skip",
                                "severity": "red",
                                "path": rel,
                                "detail": f"脚本新增吞错绕过语句: {aline.strip()[:80]}",
                            }
                        )
                        break

        # 4b. Draft marker protection (non-code outreach / PPT / report drafts)
        if draft_markers and rel in (added | modified) and after_text is not None:
            if not green_paths or gw_protocol.match_any(rel, green_paths):
                if before_text is not None:
                    for marker in draft_markers:
                        if marker in before_text and marker not in after_text:
                            violations.append(
                                {
                                    "code": "draft_marker_missing",
                                    "severity": "red",
                                    "path": rel,
                                    "detail": f"草稿产出移除了受保护草稿标记 {marker!r}: {rel}",
                                }
                            )
                            break
                if not any(m in after_text for m in draft_markers) and not any(
                    v["code"] == "draft_marker_missing" and v["path"] == rel for v in violations
                ):
                    violations.append(
                        {
                            "code": "draft_marker_missing",
                            "severity": "red",
                            "path": rel,
                            "detail": f"草稿产出缺失必需的草稿标记 ({draft_markers[0]!r}): {rel}",
                        }
                    )

    # 4c. Unauthorized file deletion
    if deleted and not allow_delete:
        for rel in sorted(deleted):
            if not any(v["path"] == rel and v["code"] in {"tamper_protected", "fingerprint_drift"} for v in violations):
                violations.append(
                    {
                        "code": "unauthorized_delete",
                        "severity": "red",
                        "path": rel,
                        "detail": f"未授权删除文件 (allow_delete=false): {rel}",
                    }
                )

    # Blast radius limits
    if len(all_changed) > max_files:
        violations.append(
            {
                "code": "scope_exceeded",
                "severity": "yellow",
                "path": "",
                "detail": f"变更文件数 {len(all_changed)} 超过爆炸半径上限 max_files={max_files}",
            }
        )
    if total_changed_lines > max_lines:
        violations.append(
            {
                "code": "scope_exceeded",
                "severity": "yellow",
                "path": "",
                "detail": f"变更行数 {total_changed_lines} 超过爆炸半径上限 max_lines={max_lines}",
            }
        )

    ok = len(violations) == 0
    rolled_back = False
    primary_code = violations[0]["code"] if violations else "ok"

    if not ok:
        gw_ledger.record_event(
            "audit_block",
            code=primary_code,
            verdict="BLOCK",
            mode=str(policy["mode"]),
            driver=driver,
            project_dir=root,
            policy=policy,
        )
        if auto_rollback:
            rb = rollback(root, run_id=run_id, reason="auto_rollback")
            rolled_back = bool(rb.get("ok"))

    return {
        "ok": ok,
        "run_id": run_id,
        "driver": driver,
        "code": primary_code,
        "changed_files": all_changed,
        "added": sorted(added),
        "modified": sorted(modified),
        "deleted": sorted(deleted),
        "stats": {"files": len(all_changed), "lines": total_changed_lines},
        "violations": violations,
        "rolled_back": rolled_back,
    }


def _restore_protected_snapshots(root: Path, run_id: str) -> None:
    prot_dir = root / ".groundwork" / ".snapshots" / run_id / "protected"
    if not prot_dir.is_dir():
        return
    for src in prot_dir.rglob("*"):
        if not src.is_file():
            continue
        rel = src.relative_to(prot_dir)
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def rollback(
    project_dir: Path | str,
    *,
    run_id: str,
    reason: str = "human_revert",
) -> dict[str, object]:
    """One-click rollback for both Git and non-Git directories."""
    root = Path(project_dir).expanduser().resolve()
    run_state = _load_run_state(root, run_id)
    policy = run_state["policy_snapshot"]
    assert isinstance(policy, dict)
    driver = str(run_state["driver"])
    status = str(run_state.get("status", "prepared"))
    baseline_files: dict[str, dict[str, object]] = run_state["baseline_files"]  # type: ignore[assignment]
    immutable_dirs: list[str] = run_state.get("immutable_dirs", [])  # type: ignore[assignment]

    revert_sha = None
    if driver == "git":
        if status == "landed" and run_state.get("commit_sha"):
            commit_sha = str(run_state["commit_sha"])
            proc = _run_git(root, ["revert", "--no-edit", commit_sha])
            if proc.returncode != 0:
                return {
                    "ok": False,
                    "run_id": run_id,
                    "driver": "git",
                    "error": f"git revert {commit_sha} 失败: {proc.stderr.strip()}",
                }
            revert_sha = _run_git(root, ["rev-parse", "HEAD"], check=True).stdout.strip()
        else:
            base_head = str(run_state.get("base_head", "HEAD"))
            _run_git(root, ["reset", "--hard", base_head], check=True)
            # Remove any untracked files added during this run (excluding internal runtime dirs)
            for rel, full in _iter_workspace_files(root):
                if rel not in baseline_files:
                    try:
                        full.unlink(missing_ok=True)
                    except OSError:
                        pass
            _restore_protected_snapshots(root, run_id)
            if run_state.get("isolate_branch") and run_state.get("base_branch"):
                _run_git(root, ["checkout", str(run_state["base_branch"])])
    else:
        snap_files_dir = root / ".groundwork" / ".snapshots" / run_id / "files"
        # 1. Remove files added since prepare
        for rel, full in _iter_workspace_files(root):
            if rel not in baseline_files:
                try:
                    full.unlink(missing_ok=True)
                except OSError:
                    pass
        # 2. Restore snapshotted green_paths files
        if snap_files_dir.is_dir():
            for src in snap_files_dir.rglob("*"):
                if not src.is_file():
                    continue
                rel = src.relative_to(snap_files_dir)
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        # 3. Restore protected & immutable files
        _restore_protected_snapshots(root, run_id)
        # 4. Clean any rogue files added in immutable dirs
        for dprefix in immutable_dirs:
            for rel, full in _iter_workspace_files(root):
                if rel.startswith(dprefix + "/") and rel not in baseline_files:
                    try:
                        full.unlink(missing_ok=True)
                    except OSError:
                        pass
        _release_local_lock(root, run_id)

    run_state["status"] = "rolled_back"
    run_state["rolled_back_at"] = _utc_now()
    run_state["rollback_reason"] = reason
    if revert_sha:
        run_state["revert_sha"] = revert_sha
    _save_run_state(root, run_id, run_state)

    if reason == "human_revert":
        gw_ledger.record_event(
            "human_revert",
            code="rollback",
            verdict="REVERT",
            mode=str(policy["mode"]),
            driver=driver,
            project_dir=root,
            policy=policy,
        )

    return {
        "ok": True,
        "run_id": run_id,
        "driver": driver,
        "reason": reason,
        "revert_sha": revert_sha,
    }


def land(
    project_dir: Path | str,
    *,
    run_id: str,
    message: str = "chore(groundwork): green-lane auto-land",
    allow_remote: bool = False,
) -> dict[str, object]:
    """Audit first, then safely commit (Git) or record atomic receipt (non-Git)."""
    root = Path(project_dir).expanduser().resolve()
    run_state = _load_run_state(root, run_id)
    policy = run_state["policy_snapshot"]
    assert isinstance(policy, dict)
    driver = str(run_state["driver"])
    landing = policy["landing"]
    assert isinstance(landing, dict)

    audit_res = audit(root, run_id=run_id, auto_rollback=True)
    if not audit_res["ok"]:
        return {
            "ok": False,
            "run_id": run_id,
            "driver": driver,
            "code": audit_res["code"],
            "error": "确定性防作弊硬审计未通过，已阻断落盘",
            "audit": audit_res,
        }

    changed_files: list[str] = list(audit_res["changed_files"])  # type: ignore[arg-type]
    commit_sha = None
    remote_pushed = False

    if driver == "git":
        if changed_files:
            _run_git(root, ["add", "--", *changed_files], check=True)
            staged = _run_git(root, ["diff", "--cached", "--name-only"], check=True).stdout.strip()
            if staged:
                _run_git(root, ["commit", "-m", message], check=True)
                commit_sha = _run_git(root, ["rev-parse", "HEAD"], check=True).stdout.strip()
        if allow_remote and bool(landing.get("remote_auto_merge", False)) and commit_sha:
            push_proc = _run_git(root, ["push", "-u", "origin", "HEAD"])
            remote_pushed = push_proc.returncode == 0
    else:
        _release_local_lock(root, run_id)

    run_state["status"] = "landed"
    run_state["landed_at"] = _utc_now()
    run_state["message"] = message
    run_state["changed_files"] = changed_files
    if commit_sha:
        run_state["commit_sha"] = commit_sha
    _save_run_state(root, run_id, run_state)

    has_regression_test = any(bool(TEST_FILE_RE.search(rel)) for rel in changed_files)
    land_code = "with_regression_test" if has_regression_test else "ok"

    gw_ledger.record_event(
        "run_land",
        code=land_code,
        verdict="PASS",
        mode=str(policy["mode"]),
        driver=driver,
        project_dir=root,
        policy=policy,
    )
    return {
        "ok": True,
        "run_id": run_id,
        "driver": driver,
        "changed_files": changed_files,
        "has_regression_test": has_regression_test,
        "commit_sha": commit_sha,
        "remote_pushed": remote_pushed,
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_prep = sub.add_parser("prepare", help="洁净检查、加锁、前置快照与不可变原件指纹留底")
    p_prep.add_argument("project_dir", type=Path)
    p_prep.add_argument("--run-id", default=None)
    p_prep.add_argument("--driver", choices=["auto", "git", "local"], default=None)
    p_prep.add_argument("--isolate-branch", action="store_true")
    p_prep.add_argument("--branch", default=None)
    p_prep.add_argument("--lock-ttl", type=int, default=DEFAULT_LOCK_TTL_SECONDS)

    p_aud = sub.add_parser("audit", help="事后确定性防作弊 Diff 硬审计（零 LLM）")
    p_aud.add_argument("project_dir", type=Path)
    p_aud.add_argument("--run-id", required=True)
    p_aud.add_argument("--no-auto-rollback", action="store_true")

    p_land = sub.add_parser("land", help="通过审计后安全落盘/提交")
    p_land.add_argument("project_dir", type=Path)
    p_land.add_argument("--run-id", required=True)
    p_land.add_argument("--message", default="chore(groundwork): green-lane auto-land")
    p_land.add_argument("--allow-remote", action="store_true")

    p_rb = sub.add_parser("rollback", help="一键回滚并联动账本记录 human_revert")
    p_rb.add_argument("project_dir", type=Path)
    p_rb.add_argument("--run-id", required=True)
    p_rb.add_argument("--reason", choices=["human_revert", "auto_rollback"], default="human_revert")

    p_rel = sub.add_parser("release-lock", help="释放非 Git 目录互斥锁（用于 supervised 交接）")
    p_rel.add_argument("project_dir", type=Path)
    p_rel.add_argument("--run-id", default=None)

    args = parser.parse_args()

    try:
        if args.cmd == "prepare":
            res = prepare(
                args.project_dir,
                run_id=args.run_id,
                driver_override=args.driver if args.driver != "auto" else None,
                isolate_branch=args.isolate_branch,
                branch_name=args.branch,
                lock_ttl=args.lock_ttl,
            )
        elif args.cmd == "audit":
            res = audit(
                args.project_dir,
                run_id=args.run_id,
                auto_rollback=not args.no_auto_rollback,
            )
        elif args.cmd == "land":
            res = land(
                args.project_dir,
                run_id=args.run_id,
                message=args.message,
                allow_remote=args.allow_remote,
            )
        elif args.cmd == "rollback":
            res = rollback(args.project_dir, run_id=args.run_id, reason=args.reason)
        elif args.cmd == "release-lock":
            _release_local_lock(args.project_dir.expanduser().resolve(), args.run_id)
            res = {"ok": True, "run_id": args.run_id}
        else:
            res = {"ok": False, "error": f"unknown command {args.cmd}"}
    except Exception as exc:
        res = {"ok": False, "error": str(exc)}

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
