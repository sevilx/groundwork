#!/usr/bin/env python3
"""Sync Groundwork plugin into a project-level pinned path (.agents/plugins/groundwork)
or run a read-only multi-project version audit via --check-list.

Pure Python standard library. Defaults to --dry-run (read-only preview) unless --apply is passed.
--check-list is strictly read-only and refuses --apply to prevent batch auto-overwrite.
Never edits business files in the target project; only reports stale old-version references.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

EXCLUDE_DIR_NAMES = {".git", "__pycache__", ".tmp", "dist"}
EXCLUDE_FILE_NAMES = {".groundwork-deny.local", ".DS_Store", "Thumbs.db"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}
SCAN_SKIP_DIRS = {".git", "__pycache__", ".tmp", "dist", "node_modules", ".venv"}
SCAN_BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".zip", ".tar", ".gz",
    ".7z", ".pdf", ".xlsx", ".xls", ".docx", ".doc", ".pyc", ".pyo",
}
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$")


def read_plugin_version(plugin_dir: Path) -> str | None:
    manifest = plugin_dir / "plugin.json"
    if not manifest.is_file():
        return None
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None
    ver = data.get("version")
    return str(ver) if ver else None


def read_plugin_version_safe(plugin_dir: Path) -> tuple[str | None, str | None]:
    """Read plugin.json version safely without raising on malformed JSON or I/O errors."""
    manifest = plugin_dir / "plugin.json"
    if not manifest.is_file():
        return None, "plugin.json 缺失"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"plugin.json 解析失败 ({exc})"
    if not isinstance(data, dict) or not data.get("version"):
        return None, "plugin.json 缺少 version 字段"
    return str(data["version"]), None


def parse_semver(version: str) -> tuple[int, int, int, int, str] | None:
    m = SEMVER_RE.fullmatch(version.strip())
    if not m:
        return None
    prerelease = m.group(4) or ""
    # Stable release (1) sorts after prerelease (0) for identical MAJOR.MINOR.PATCH
    is_stable = 0 if prerelease else 1
    return int(m.group(1)), int(m.group(2)), int(m.group(3)), is_stable, prerelease


def ignore_filter(directory: str, names: list[str]) -> set[str]:
    ignored: set[str] = set()
    for name in names:
        if name in EXCLUDE_DIR_NAMES or name in EXCLUDE_FILE_NAMES:
            ignored.add(name)
            continue
        if Path(name).suffix.lower() in EXCLUDE_SUFFIXES:
            ignored.add(name)
    return ignored


def find_stale_version_refs(project_dir: Path, old_version: str, target_plugin_dir: Path) -> list[tuple[str, int, str]]:
    """Scan business/control files for stale references to old_version (read-only)."""
    matches: list[tuple[str, int, str]] = []
    target_resolved = target_plugin_dir.resolve()
    for path in sorted(project_dir.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SCAN_SKIP_DIRS for part in path.parts):
            continue
        try:
            path.resolve().relative_to(target_resolved)
            continue  # Skip mirrored plugin directory itself
        except ValueError:
            pass
        if path.suffix.lower() in SCAN_BINARY_EXTS:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        rel = path.relative_to(project_dir).as_posix()
        for lineno, line in enumerate(lines, start=1):
            if old_version in line:
                matches.append((rel, lineno, line.strip()))
    return matches


def sync_plugin(source_dir: Path, project_dir: Path, apply: bool = False) -> dict[str, object]:
    source_dir = source_dir.resolve()
    project_dir = project_dir.resolve()
    new_version = read_plugin_version(source_dir)
    if not new_version:
        raise ValueError(f"源目录缺少有效的 plugin.json：{source_dir}")
    if not project_dir.is_dir():
        raise ValueError(f"目标项目目录不存在：{project_dir}")

    target_dir = project_dir / ".agents" / "plugins" / "groundwork"
    old_version = read_plugin_version(target_dir)

    if apply:
        target_dir.parent.mkdir(parents=True, exist_ok=True)
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.copytree(source_dir, target_dir, ignore=ignore_filter)

    stale_refs: list[tuple[str, int, str]] = []
    if old_version and old_version != new_version:
        stale_refs = find_stale_version_refs(project_dir, old_version, target_dir)

    return {
        "mode": "apply" if apply else "dry-run",
        "source": str(source_dir),
        "target": str(target_dir),
        "old_version": old_version,
        "new_version": new_version,
        "stale_refs": stale_refs,
    }


def check_project_list(source_dir: Path, list_path: Path) -> dict[str, object]:
    """Read-only multi-project pinned-version audit from a local private path list file."""
    source_dir = source_dir.resolve()
    current_version = read_plugin_version(source_dir)
    if not current_version:
        raise ValueError(f"源目录缺少有效的 plugin.json：{source_dir}")

    list_resolved = list_path.expanduser().resolve()
    if not list_resolved.is_file():
        raise ValueError(f"巡检清单文件不存在：{list_path}")

    raw_lines = list_resolved.read_text(encoding="utf-8-sig").splitlines()
    seen_paths: set[str] = set()
    entries: list[dict[str, object]] = []
    cur_sv = parse_semver(current_version)

    for raw in raw_lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        proj_path = Path(stripped).expanduser()
        if not proj_path.is_absolute():
            proj_path = (Path.cwd() / proj_path).resolve()
        else:
            proj_path = proj_path.resolve()

        dedup_key = str(proj_path).lower() if sys.platform == "win32" else str(proj_path)
        if dedup_key in seen_paths:
            continue
        seen_paths.add(dedup_key)

        if not proj_path.is_dir():
            entries.append({
                "project": str(proj_path),
                "pinned_version": None,
                "current_version": current_version,
                "status": "missing",
                "note": "目录不存在",
            })
            continue

        pinned_dir = proj_path / ".agents" / "plugins" / "groundwork"
        if not pinned_dir.exists():
            entries.append({
                "project": str(proj_path),
                "pinned_version": None,
                "current_version": current_version,
                "status": "not-pinned",
                "note": "未安装项目级锁版本（或使用全局插件）",
            })
            continue

        pinned_ver, err = read_plugin_version_safe(pinned_dir)
        if err or not pinned_ver:
            entries.append({
                "project": str(proj_path),
                "pinned_version": None,
                "current_version": current_version,
                "status": "invalid",
                "note": err or "plugin.json 缺失或无效",
            })
            continue

        if pinned_ver == current_version:
            status, note = "up-to-date", "版本一致"
        else:
            pin_sv = parse_semver(pinned_ver)
            if pin_sv and cur_sv:
                if pin_sv < cur_sv:
                    status, note = "outdated", "可逐仓运行 sync_to_project.py <项目路径> 预演升级"
                else:
                    status, note = "ahead", "项目锁版本高于当前源目录版本"
            else:
                status, note = "mismatch", "版本号格式不一致，请人工核对"

        entries.append({
            "project": str(proj_path),
            "pinned_version": pinned_ver,
            "current_version": current_version,
            "status": status,
            "note": note,
        })

    summary: dict[str, int] = {}
    for item in entries:
        st = str(item["status"])
        summary[st] = summary.get(st, 0) + 1

    return {
        "mode": "check-list",
        "source": str(source_dir),
        "list_file": str(list_resolved),
        "current_version": current_version,
        "entries": entries,
        "summary": summary,
    }


def _print_check_list_report(report: dict[str, object]) -> None:
    entries = report["entries"]
    assert isinstance(entries, list)
    print(f"[CHECK-LIST · READ-ONLY] 当前插件版本: {report['current_version']} (源: {report['source']})")
    print(f"清单文件: {report['list_file']}（共 {len(entries)} 个项目，仅只读巡检，绝不自动覆写）")
    if not entries:
        print("\n巡检清单为空（0 个有效项目路径）。请每行填写一个目标项目根目录路径（支持 # 注释）。")
        return

    print("\n| 项目路径 | 锁版本 | 当前版本 | 状态 | 说明 |")
    print("| :--- | :--- | :--- | :--- | :--- |")
    for item in entries:
        if item["pinned_version"]:
            pinned = item["pinned_version"]
        elif item["status"] == "missing":
            pinned = "(不存在)"
        elif item["status"] == "invalid":
            pinned = "(无效)"
        else:
            pinned = "(未安装)"
        print(f"| {item['project']} | {pinned} | {item['current_version']} | {item['status']} | {item['note']} |")

    summary = report["summary"]
    assert isinstance(summary, dict)
    summary_str = ", ".join(f"{k}={v}" for k, v in sorted(summary.items()))
    print(f"\n汇总: 共 {len(entries)} 个项目（{summary_str}）")
    print("提示：本模式严格只读，不会写入任何文件；如需升级单个项目，请先逐仓运行不带 --apply 的单仓预演。")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    default_source = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", nargs="?", default=None, type=Path, help="目标业务项目根目录（单仓同步模式；与 --check-list 二选一）")
    parser.add_argument("--source", type=Path, default=default_source, help="Groundwork 源目录（默认当前插件根）")
    parser.add_argument("--apply", action="store_true", help="真正执行单仓镜像写入（省略时默认 dry-run；严禁与 --check-list 同用）")
    parser.add_argument(
        "--check-list",
        type=Path,
        default=None,
        help="只读多仓版本巡检清单文件（每行一个项目路径，支持 # 注释与空行；严禁自动覆写）",
    )
    args = parser.parse_args()

    if args.check_list is not None:
        if args.apply:
            print(
                "ERROR: --check-list 为只读多仓版本巡检模式，严禁与 --apply 同用（禁止批量自动覆写）。"
                "如需升级，请逐仓显式执行 sync_to_project.py <project_dir> [--apply]。",
                file=sys.stderr,
            )
            return 1
        if args.project_dir is not None:
            print("ERROR: 请二选一：指定单个 project_dir，或使用 --check-list <清单文件>。", file=sys.stderr)
            return 1
        try:
            report = check_project_list(args.source, args.check_list)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        _print_check_list_report(report)
        return 0

    if args.project_dir is None:
        print("ERROR: 请指定目标项目目录 project_dir，或使用 --check-list <清单文件> 执行只读巡检。", file=sys.stderr)
        return 1

    try:
        report = sync_plugin(args.source, args.project_dir, apply=args.apply)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    old_ver = report["old_version"] or "(未安装)"
    new_ver = report["new_version"]
    mode_tag = "APPLIED" if args.apply else "DRY-RUN"
    print(f"[{mode_tag}] {report['source']} -> {report['target']}")
    print(f"Version: {old_ver} -> {new_ver}")
    print("Excluded: .git, __pycache__, .tmp, dist, .groundwork-deny.local, *.pyc")

    stale_refs = report["stale_refs"]
    if stale_refs:
        print(f"\n发现 {len(stale_refs)} 处旧版本号 ({old_ver}) 引用（脚本不自动修改业务文件，请按需人工核对）：")
        for rel, lineno, snippet in stale_refs:
            print(f"  - {rel}:{lineno}: {snippet}")
    elif report["old_version"] and report["old_version"] != new_ver:
        print(f"\n目标仓库未发现残留旧版本号 ({old_ver}) 引用。")

    if not args.apply:
        print("\n提示：以上为只读预演，确认无误后追加 --apply 执行镜像同步。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
