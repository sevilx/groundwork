#!/usr/bin/env python3
"""Sync Groundwork plugin into a project-level pinned path (.agents/plugins/groundwork).

Pure Python standard library. Defaults to --dry-run (read-only preview) unless --apply is passed.
Never edits business files in the target project; only reports stale old-version references.
"""
from __future__ import annotations

import argparse
import json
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


def read_plugin_version(plugin_dir: Path) -> str | None:
    manifest = plugin_dir / "plugin.json"
    if not manifest.is_file():
        return None
    data = json.loads(manifest.read_text(encoding="utf-8"))
    ver = data.get("version")
    return str(ver) if ver else None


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
        rel = str(path.relative_to(project_dir))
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


def main() -> int:
    default_source = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", type=Path, help="目标业务项目根目录")
    parser.add_argument("--source", type=Path, default=default_source, help="Groundwork 源目录（默认当前插件根）")
    parser.add_argument("--apply", action="store_true", help="真正执行镜像写入（省略时默认 dry-run 仅预演）")
    args = parser.parse_args()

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
