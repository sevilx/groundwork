#!/usr/bin/env python3
"""Groundwork repository consistency, Antigravity schema, and sanitization validator (pure stdlib).

Exits 0 only when all enabled checks pass.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ALLOWED_MANIFEST_KEYS = {
    "$schema",
    "name",
    "displayName",
    "description",
    "version",
    "disabled",
    "logo",
    "suggestedPrompts",
    "skills",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}

FORBIDDEN_DISPLAY_TOKENS = ("antigravity", "gemini", "claude", "cursor", "plugin", "mcp")
FORBIDDEN_VERIFIER_TOOLS = {"write_file", "edit_file", "invoke_subagent", "run_workflow"}
FLAT_HOOK_EVENTS = {"SessionStart", "PreInvocation", "PostInvocation", "Stop"}
GROUPED_HOOK_EVENTS = {"PreToolUse", "PostToolUse"}
FORBIDDEN_HOOK_MANIFEST_KEYS = {"inherits", "entries", "exclude"}
EXECUTABLE_SCRIPT_SUFFIXES = {".py", ".mjs", ".sh"}
MAX_PRELOAD_BYTES = 24_000
MAX_SKILL_LINES = 500
MAX_DESC_CHARS = 1024
MAX_PLUGIN_DESC_CHARS = 160
MAX_TOTAL_SKILL_DESC_BYTES = 4_000
MAX_TOTAL_SKILL_BODY_BYTES = 48_000
MAX_TOTAL_PLUGIN_PRELOAD_BYTES = 60_000
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$")

SANITIZATION_PATTERNS = [
    (
        re.compile(r"/home/(?!(?:user|alice|bob|dev|example|runner|ubuntu)(?:/|$))[a-zA-Z0-9._-]+/"),
        "禁止包含本机个人 Linux 用户目录路径 /home/<user>/",
    ),
    (re.compile(r"[A-Za-z]:[/\\]Users[/\\]", re.I), "禁止包含个人 Windows 用户目录路径"),
    (re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z\-_]{30,})\b"), "疑似明文 API Token"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "疑似明文私钥"),
]
EXTRA_DENY_ENV = "GROUNDWORK_EXTRA_DENY_PATTERNS"
LOCAL_DENY_FILENAME = ".groundwork-deny.local"
# Any MAC address outside locally administered RFC 7042 test prefix 02:00:00:xx:xx:xx
ANY_MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")


def load_extra_deny_patterns(root: Path) -> list[tuple[re.Pattern[str], str]]:
    """Load optional runtime/local deny regexes without hardcoding private terms in git."""
    extras: list[tuple[re.Pattern[str], str]] = []
    env_raw = os.environ.get(EXTRA_DENY_ENV, "").strip()
    if env_raw:
        for chunk in re.split(r"[;\n]+", env_raw):
            expr = chunk.strip()
            if expr:
                extras.append((re.compile(expr, re.I), f"命中环境变量 {EXTRA_DENY_ENV} 自定义敏感词规则"))
    local_file = root / LOCAL_DENY_FILENAME
    if local_file.is_file():
        for line in read_text(local_file).splitlines():
            expr = line.strip()
            if not expr or expr.startswith("#"):
                continue
            extras.append((re.compile(expr, re.I), f"命中本地 {LOCAL_DENY_FILENAME} 自定义敏感词规则"))
    return extras


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, re.S)
    if not match:
        return {}, text
    raw_yaml, body = match.group(1), match.group(2)
    fields: dict[str, object] = {}
    lines = raw_yaml.splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip() or line.lstrip().startswith("#"):
            idx += 1
            continue
        if ":" not in line:
            idx += 1
            continue
        key, rest = line.split(":", 1)
        key = key.strip()
        val = rest.strip()
        if val in (">-", ">", "|", "|-"):
            folded: list[str] = []
            idx += 1
            while idx < len(lines) and (lines[idx].startswith("  ") or not lines[idx].strip()):
                if lines[idx].strip():
                    folded.append(lines[idx].strip())
                idx += 1
            fields[key] = " ".join(folded)
            continue
        if val == "":
            items: list[str] = []
            idx += 1
            while idx < len(lines) and re.match(r"^\s*-\s+", lines[idx]):
                items.append(re.sub(r"^\s*-\s+", "", lines[idx]).strip().strip("\"'"))
                idx += 1
            fields[key] = items
            continue
        fields[key] = val.strip("\"'")
        idx += 1
    return fields, body


def check_plugin_manifest(root: Path, check_release_tag: bool = False) -> list[str]:
    errors: list[str] = []
    manifest_path = root / "plugin.json"
    if not manifest_path.is_file():
        return ["missing root plugin.json"]
    try:
        data = json.loads(read_text(manifest_path))
    except json.JSONDecodeError as exc:
        return [f"plugin.json invalid JSON: {exc}"]
    if not isinstance(data, dict):
        return ["plugin.json root must be a JSON object"]

    extra = sorted(set(data.keys()) - ALLOWED_MANIFEST_KEYS)
    if extra:
        errors.append(f"plugin.json contains unrecognized keys (additionalProperties=false): {extra}")

    name = data.get("name", "")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        errors.append(f"plugin.json invalid kebab-case name: {name!r}")

    display_name = data.get("displayName", "")
    if not isinstance(display_name, str) or not display_name.strip():
        errors.append("plugin.json missing displayName")
    else:
        lower_dn = display_name.lower()
        for bad in FORBIDDEN_DISPLAY_TOKENS:
            if re.search(rf"\b{bad}\b", lower_dn):
                errors.append(f"plugin.json displayName must not include {bad!r}: {display_name!r}")

    version = data.get("version", "")
    if not isinstance(version, str) or not SEMVER_RE.fullmatch(version):
        errors.append(f"plugin.json version must be SemVer MAJOR.MINOR.PATCH[-prerelease]: {version!r}")

    desc = data.get("description", "")
    if not isinstance(desc, str) or not desc.strip():
        errors.append("plugin.json missing description")
    elif len(desc) > MAX_PLUGIN_DESC_CHARS:
        errors.append(f"plugin.json description exceeds {MAX_PLUGIN_DESC_CHARS} chars ({len(desc)})")

    logo = data.get("logo", "")
    if not isinstance(logo, str) or not (root / logo).is_file():
        errors.append(f"plugin.json logo path does not exist: {logo!r}")

    prompts = data.get("suggestedPrompts")
    if not isinstance(prompts, list) or not (1 <= len(prompts) <= 3) or any(
        not isinstance(p, str) or not p.strip() for p in prompts
    ):
        errors.append("plugin.json suggestedPrompts must be an array of 1..3 non-empty strings")

    for url_key in ("homepage", "repository"):
        url = data.get(url_key, "")
        if not isinstance(url, str) or not url.startswith("https://"):
            errors.append(f"plugin.json {url_key} must start with https://")

    if check_release_tag:
        ref = os.environ.get("GITHUB_REF", "")
        if ref.startswith("refs/tags/") and ref != f"refs/tags/v{version}":
            errors.append(f"GITHUB_REF {ref!r} does not match plugin.json version v{version}")

    return errors


def check_skills(root: Path) -> list[str]:
    errors: list[str] = []
    skill_files = sorted((root / "skills").glob("*/SKILL.md"))
    if not skill_files:
        return ["no skills found under skills/*/SKILL.md"]

    for path in skill_files:
        rel = path.relative_to(root)
        text = read_text(path)
        fields, body = parse_frontmatter(text)
        folder = path.parent.name
        name = str(fields.get("name", ""))
        desc = str(fields.get("description", ""))

        if name != folder:
            errors.append(f"{rel}: frontmatter name {name!r} != folder {folder!r}")
        if not desc:
            errors.append(f"{rel}: missing description")
        elif len(desc) > MAX_DESC_CHARS:
            errors.append(f"{rel}: description exceeds {MAX_DESC_CHARS} chars ({len(desc)})")
        if name and f"/{name}" not in desc:
            errors.append(f"{rel}: description missing trigger /{name}")

        body_bytes = len(body.encode("utf-8"))
        line_count = len(text.splitlines())
        if body_bytes > MAX_PRELOAD_BYTES:
            errors.append(f"{rel}: body exceeds {MAX_PRELOAD_BYTES} bytes ({body_bytes})")
        if line_count > MAX_SKILL_LINES:
            errors.append(f"{rel}: exceeds {MAX_SKILL_LINES} lines ({line_count})")

        for section in ("## 做法", "## 可复制提示词", "## 来源"):
            if section not in text:
                errors.append(f"{rel}: missing required section {section}")

        manual = str(fields.get("disable-model-invocation", "false")).lower()
        if manual not in ("true", "false"):
            errors.append(f"{rel}: invalid disable-model-invocation value {manual!r}")
        elif (manual == "true") != ("仅在用户明确调用" in desc):
            errors.append(f"{rel}: disable-model-invocation flag conflicts with description wording")

    return errors


def check_agents(root: Path) -> list[str]:
    errors: list[str] = []
    agent_path = root / "agents" / "gw-verifier.md"
    if not agent_path.is_file():
        return ["missing agents/gw-verifier.md"]
    fields, _ = parse_frontmatter(read_text(agent_path))
    if fields.get("name") != "gw-verifier":
        errors.append("agents/gw-verifier.md: name must be 'gw-verifier'")
    if fields.get("model") != "inherit":
        errors.append("agents/gw-verifier.md: model must be 'inherit' (no hardcoded model name)")
    if fields.get("commandExecutionPolicy") != "sandbox":
        errors.append("agents/gw-verifier.md: commandExecutionPolicy must be 'sandbox'")
    if str(fields.get("inheritMcp", "")).lower() != "false":
        errors.append("agents/gw-verifier.md: inheritMcp must be false")
    if str(fields.get("inheritCustomizations", "")).lower() != "false":
        errors.append("agents/gw-verifier.md: inheritCustomizations must be false")
    tools = fields.get("tools")
    if not isinstance(tools, list) or not tools:
        errors.append("agents/gw-verifier.md: tools allowlist must be explicitly declared")
    else:
        leaked = sorted(FORBIDDEN_VERIFIER_TOOLS.intersection(tools))
        if leaked:
            errors.append(f"agents/gw-verifier.md: read-only verifier must NOT have forbidden tools: {leaked}")
    return errors


def check_rules(root: Path) -> list[str]:
    errors: list[str] = []
    rule_path = root / "rules" / "groundwork-state.md"
    if not rule_path.is_file():
        return ["missing rules/groundwork-state.md"]
    text = read_text(rule_path)
    fields, _ = parse_frontmatter(text)
    if fields.get("trigger") != "glob":
        errors.append(f"rules/groundwork-state.md: trigger must be 'glob' (zero global pollution), got {fields.get('trigger')!r}")
    globs = str(fields.get("globs", ""))
    if ".groundwork/state.md" not in globs:
        errors.append("rules/groundwork-state.md: globs must scope to .groundwork/state.md")
    if len(text.encode("utf-8")) > MAX_PRELOAD_BYTES:
        errors.append("rules/groundwork-state.md: exceeds 24,000 byte limit")
    return errors


def _validate_hook_handler(root: Path, ctx: str, handler: object, errors: list[str]) -> None:
    if not isinstance(handler, dict):
        errors.append(f"{ctx}: handler must be a JSON object")
        return
    htype = handler.get("type", "command")
    if htype != "command":
        errors.append(f"{ctx}: unsupported hook type {htype!r} (expected 'command')")
    cmd = handler.get("command", "")
    if not isinstance(cmd, str) or not cmd.strip():
        errors.append(f"{ctx}: missing non-empty command")
    else:
        if "${PLUGIN_ROOT}" in cmd:
            errors.append(f"{ctx}: command must not use ${{PLUGIN_ROOT}}; use relative ./scripts/... path")
        match = re.search(r"(?:^|\s)(\./scripts/[A-Za-z0-9._/-]+)(?:\s|$)", cmd)
        if not match:
            errors.append(f"{ctx}: command must reference a relative ./scripts/... script: {cmd!r}")
        else:
            rel_script = match.group(1)
            rel_parts = Path(rel_script).parts
            if ".." in rel_parts:
                errors.append(f"{ctx}: command script path must not traverse upward: {rel_script!r}")
            else:
                target = (root / rel_script).resolve()
                try:
                    target.relative_to(root.resolve())
                except ValueError:
                    errors.append(f"{ctx}: target script escapes plugin root: {rel_script!r}")
                else:
                    if not target.is_file():
                        errors.append(f"{ctx}: target script does not exist: {rel_script!r}")
                    elif os.name == "posix" and not (target.stat().st_mode & 0o111):
                        errors.append(f"{ctx}: target script lacks executable permission (0755): {rel_script!r}")
    if "timeout" in handler:
        timeout = handler["timeout"]
        if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
            errors.append(f"{ctx}: timeout must be a positive integer, got {timeout!r}")


def check_hooks(root: Path) -> list[str]:
    errors: list[str] = []
    hooks_path = root / "hooks.json"
    if not hooks_path.is_file():
        return ["missing root hooks.json"]
    try:
        data = json.loads(read_text(hooks_path))
    except json.JSONDecodeError as exc:
        return [f"hooks.json invalid JSON: {exc}"]
    if not isinstance(data, dict) or not data:
        return ["hooks.json root must be a non-empty JSON object"]

    bad_manifest_keys = sorted(FORBIDDEN_HOOK_MANIFEST_KEYS.intersection(data.keys()))
    if bad_manifest_keys:
        errors.append(f"hooks.json must not use manifest keys: {bad_manifest_keys}")

    for group_name, spec in data.items():
        if group_name in FORBIDDEN_HOOK_MANIFEST_KEYS:
            continue
        if not isinstance(spec, dict) or not spec:
            errors.append(f"hooks.json[{group_name!r}]: hook group must be a non-empty object")
            continue
        for event_name, value in spec.items():
            if event_name == "enabled":
                if not isinstance(value, bool):
                    errors.append(f"hooks.json[{group_name!r}].enabled must be boolean")
                continue
            if event_name in FLAT_HOOK_EVENTS:
                if not isinstance(value, list) or not value:
                    errors.append(f"hooks.json[{group_name!r}].{event_name}: must be a non-empty flat handler array")
                    continue
                for idx, item in enumerate(value):
                    ctx = f"hooks.json[{group_name!r}].{event_name}[{idx}]"
                    if isinstance(item, dict) and ("matcher" in item or "hooks" in item):
                        errors.append(
                            f"{ctx}: {event_name} uses a flat handler array and must NOT wrap 'matcher'/'hooks'"
                        )
                        continue
                    _validate_hook_handler(root, ctx, item, errors)
            elif event_name in GROUPED_HOOK_EVENTS:
                if not isinstance(value, list) or not value:
                    errors.append(f"hooks.json[{group_name!r}].{event_name}: must be a non-empty matcher group array")
                    continue
                for idx, group in enumerate(value):
                    gctx = f"hooks.json[{group_name!r}].{event_name}[{idx}]"
                    if not isinstance(group, dict):
                        errors.append(f"{gctx}: matcher group must be an object")
                        continue
                    if not isinstance(group.get("matcher"), str):
                        errors.append(f"{gctx}: missing string 'matcher'")
                    sub_hooks = group.get("hooks")
                    if not isinstance(sub_hooks, list) or not sub_hooks:
                        errors.append(f"{gctx}: missing non-empty 'hooks' array")
                        continue
                    for hidx, item in enumerate(sub_hooks):
                        _validate_hook_handler(root, f"{gctx}.hooks[{hidx}]", item, errors)
            else:
                errors.append(f"hooks.json[{group_name!r}]: unrecognized hook event {event_name!r}")
    return errors


def check_script_permissions(root: Path) -> list[str]:
    if os.name != "posix":
        return []
    errors: list[str] = []
    script_dirs: list[Path] = []
    root_scripts = root / "scripts"
    if root_scripts.is_dir():
        script_dirs.append(root_scripts)
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        script_dirs.extend(sorted(p for p in skills_dir.glob("*/scripts") if p.is_dir()))
    for sdir in script_dirs:
        for path in sorted(sdir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in EXECUTABLE_SCRIPT_SUFFIXES:
                continue
            if not (path.stat().st_mode & 0o111):
                errors.append(f"{path.relative_to(root)}: executable script lacks +x permission (0755)")
    return errors


def check_resources_json(root: Path) -> list[str]:
    errors: list[str] = []
    res_dir = root / "resources"
    if not res_dir.is_dir():
        return ["missing resources/ directory"]
    for path in sorted(res_dir.rglob("*.json")):
        rel = path.relative_to(root)
        try:
            data = json.loads(read_text(path))
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}: invalid JSON ({exc})")
            continue
        if path.name.endswith(".sidecar.json"):
            has_cmd = "command" in data
            has_builtin = "builtin" in data
            if has_cmd == has_builtin:
                errors.append(f"{rel}: sidecar must set exactly one of 'command' or 'builtin'")
        if path.name == "hooks.template.json":
            if not isinstance(data, dict) or not data:
                errors.append(f"{rel}: hooks template must be a non-empty object")
    return errors


def check_readme_and_examples(root: Path) -> list[str]:
    errors: list[str] = []
    readme_path = root / "README.md"
    if not readme_path.is_file():
        return ["missing README.md"]
    readme = read_text(readme_path)

    actual_skills = {p.parent.name for p in (root / "skills").glob("*/SKILL.md")}
    linked_skills = set(re.findall(r"\]\(skills/([a-z0-9-]+)/SKILL\.md\)", readme))
    for missing in sorted(actual_skills - linked_skills):
        errors.append(f"README.md: missing skill link for {missing!r}")
    for extra in sorted(linked_skills - actual_skills):
        errors.append(f"README.md: links unknown skill {extra!r}")

    examples_dir = root / "examples"
    actual_examples = sorted(p.name for p in examples_dir.iterdir() if p.is_dir()) if examples_dir.is_dir() else []
    if len(actual_examples) < 7:
        errors.append(f"examples/: expected >=7 sandboxes, found {len(actual_examples)}")
    for ex in actual_examples:
        ex_dir = examples_dir / ex
        if not (ex_dir / "WALKTHROUGH.md").is_file():
            errors.append(f"examples/{ex}: missing WALKTHROUGH.md")
        if not (ex_dir / "verify_case.py").is_file():
            errors.append(f"examples/{ex}: missing verify_case.py")
        if f"examples/{ex}/WALKTHROUGH.md" not in readme:
            errors.append(f"README.md: missing link to examples/{ex}/WALKTHROUGH.md")

    return errors


def check_relative_links(root: Path) -> list[str]:
    errors: list[str] = []
    md_files = sorted(root.rglob("*.md"))
    for path in md_files:
        if ".git" in path.parts:
            continue
        text = read_text(path)
        # Strip fenced code blocks and inline code literals before scanning Markdown links
        cleaned = re.sub(r"```[\s\S]*?```", "", text)
        cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
        for target in re.findall(r"\]\(([^)\s]+)\)", cleaned):
            if target.startswith("file://"):
                errors.append(f"{path.relative_to(root)}: 禁止在开源/跨端文档中使用本地 file:// 链接 {target!r}")
                continue
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            rel_target = target.split("#")[0]
            if not rel_target:
                continue
            if not (path.parent / rel_target).resolve().exists() and not (root / rel_target).resolve().exists():
                errors.append(f"{path.relative_to(root)}: broken relative link {target!r}")
    return errors


def check_sanitization(root: Path) -> list[str]:
    errors: list[str] = []
    skip_dirs = {".git", "__pycache__", ".tmp", "dist"}
    patterns = list(SANITIZATION_PATTERNS) + load_extra_deny_patterns(root)
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in skip_dirs for part in path.parts):
            continue
        if path.name == LOCAL_DENY_FILENAME:
            continue
        # Skip self validator file because it intentionally contains detection regexes
        if path.resolve() == Path(__file__).resolve():
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".zip"}:
            continue
        try:
            text = read_text(path)
        except UnicodeDecodeError:
            continue
        rel = path.relative_to(root)
        for pattern, msg in patterns:
            if pattern.search(text):
                errors.append(f"{rel}: {msg}")
        for mac in ANY_MAC_RE.findall(text):
            if not mac.lower().startswith("02:00:00:"):
                errors.append(f"{rel}: 检测到非 RFC 7042 测试前缀的 MAC 地址 {mac!r}")
    return errors


def check_customization_budget(root: Path) -> list[str]:
    """Guard total plugin customization budget (descriptions, skill bodies, and total preloaded bytes)."""
    errors: list[str] = []
    skill_files = sorted((root / "skills").glob("*/SKILL.md"))
    total_desc_bytes = 0
    total_body_bytes = 0
    for path in skill_files:
        text = read_text(path)
        fields, body = parse_frontmatter(text)
        desc = str(fields.get("description", ""))
        total_desc_bytes += len(desc.encode("utf-8"))
        total_body_bytes += len(body.encode("utf-8"))

    total_preload_bytes = total_body_bytes
    for folder in ("rules", "agents"):
        d = root / folder
        if d.is_dir():
            for md in sorted(d.glob("*.md")):
                total_preload_bytes += len(read_text(md).encode("utf-8"))

    if total_desc_bytes > MAX_TOTAL_SKILL_DESC_BYTES:
        errors.append(
            f"customization-budget: total skill description bytes ({total_desc_bytes}) "
            f"exceeds limit ({MAX_TOTAL_SKILL_DESC_BYTES})"
        )
    if total_body_bytes > MAX_TOTAL_SKILL_BODY_BYTES:
        errors.append(
            f"customization-budget: total skill body bytes ({total_body_bytes}) "
            f"exceeds limit ({MAX_TOTAL_SKILL_BODY_BYTES})"
        )
    if total_preload_bytes > MAX_TOTAL_PLUGIN_PRELOAD_BYTES:
        errors.append(
            f"customization-budget: total plugin preload bytes ({total_preload_bytes}) "
            f"exceeds limit ({MAX_TOTAL_PLUGIN_PRELOAD_BYTES})"
        )
    return errors


def run_all(root: Path, check_release_tag: bool = False) -> dict[str, list[str]]:
    return {
        "plugin-manifest": check_plugin_manifest(root, check_release_tag=check_release_tag),
        "skills": check_skills(root),
        "customization-budget": check_customization_budget(root),
        "agents": check_agents(root),
        "rules": check_rules(root),
        "hooks": check_hooks(root),
        "script-permissions": check_script_permissions(root),
        "resources-json": check_resources_json(root),
        "readme-and-examples": check_readme_and_examples(root),
        "relative-links": check_relative_links(root),
        "sanitization": check_sanitization(root),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="仓库根目录")
    parser.add_argument("--check-release-tag", action="store_true", help="校验 GITHUB_REF 标签与版本号一致")
    args = parser.parse_args()

    results = run_all(args.root.resolve(), check_release_tag=args.check_release_tag)
    failed = 0
    for name, errs in results.items():
        if errs:
            failed += 1
            print(f"FAIL {name}")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"OK   {name}")
    print(f"\n{len(results) - failed}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
