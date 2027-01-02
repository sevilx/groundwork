#!/usr/bin/env python3
"""Unit tests and negative fault-injection tests for Groundwork validator, guard, and compare helpers."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "gw-distill" / "scripts"))
sys.path.insert(0, str(ROOT / "resources" / "hooks"))
sys.path.insert(0, str(ROOT / "resources" / "automations"))

import compare
import guard_example
import sync_to_project
import validate
import watch_inbox


class TestGroundworkValidator(unittest.TestCase):
    def _clone_repo(self, tmpdir: str) -> Path:
        dest = Path(tmpdir) / "repo"
        shutil.copytree(
            ROOT,
            dest,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".tmp", "dist"),
        )
        return dest

    def test_clean_repo_passes_all_checks(self) -> None:
        results = validate.run_all(ROOT)
        for name, errs in results.items():
            self.assertEqual(errs, [], f"check {name} unexpectedly failed: {errs}")

    def test_negative_unknown_manifest_key_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            mf = repo / "plugin.json"
            data = json.loads(mf.read_text(encoding="utf-8"))
            data["unexpectedField"] = True
            mf.write_text(json.dumps(data), encoding="utf-8")
            errs = validate.check_plugin_manifest(repo)
            self.assertTrue(any("unrecognized keys" in e for e in errs))

    def test_negative_forbidden_display_name_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            mf = repo / "plugin.json"
            data = json.loads(mf.read_text(encoding="utf-8"))
            data["displayName"] = "Antigravity Groundwork Plugin"
            mf.write_text(json.dumps(data), encoding="utf-8")
            errs = validate.check_plugin_manifest(repo)
            self.assertTrue(any("displayName" in e for e in errs))

    def test_negative_oversized_skill_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            sk = repo / "skills" / "gw-pilot" / "SKILL.md"
            sk.write_text(sk.read_text(encoding="utf-8") + "\n" + ("x" * 25000), encoding="utf-8")
            errs = validate.check_skills(repo)
            self.assertTrue(any("exceeds 24000 bytes" in e for e in errs))

    def test_negative_customization_budget_overflow_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            for name in ("gw-pilot", "gw-align", "gw-verify"):
                sk = repo / "skills" / name / "SKILL.md"
                sk.write_text(sk.read_text(encoding="utf-8") + "\n" + ("y" * 12000), encoding="utf-8")
            errs = validate.check_customization_budget(repo)
            self.assertTrue(any("total skill body bytes" in e for e in errs), errs)

    def test_negative_verifier_write_tool_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            ag = repo / "agents" / "gw-verifier.md"
            ag.write_text(ag.read_text(encoding="utf-8").replace("- send_message", "- send_message\n  - write_file"), encoding="utf-8")
            errs = validate.check_agents(repo)
            self.assertTrue(any("write_file" in e for e in errs))

    def test_negative_verifier_isolation_and_orchestration_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            ag = repo / "agents" / "gw-verifier.md"
            orig = ag.read_text(encoding="utf-8")

            ag.write_text(orig.replace("inheritMcp: false", "inheritMcp: true"), encoding="utf-8")
            errs = validate.check_agents(repo)
            self.assertTrue(any("inheritMcp" in e for e in errs))

            ag.write_text(orig.replace("inheritCustomizations: false", "inheritCustomizations: true"), encoding="utf-8")
            errs = validate.check_agents(repo)
            self.assertTrue(any("inheritCustomizations" in e for e in errs))

            ag.write_text(orig.replace("commandExecutionPolicy: sandbox", "commandExecutionPolicy: unrestricted"), encoding="utf-8")
            errs = validate.check_agents(repo)
            self.assertTrue(any("commandExecutionPolicy" in e for e in errs))

            ag.write_text(orig.replace("- send_message", "- send_message\n  - invoke_subagent"), encoding="utf-8")
            errs = validate.check_agents(repo)
            self.assertTrue(any("invoke_subagent" in e for e in errs))

    def test_negative_manifest_description_over_160_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            mf = repo / "plugin.json"
            data = json.loads(mf.read_text(encoding="utf-8"))
            data["description"] = "x" * 161
            mf.write_text(json.dumps(data), encoding="utf-8")
            errs = validate.check_plugin_manifest(repo)
            self.assertTrue(any("exceeds 160 chars" in e for e in errs))

    def test_negative_hooks_fault_injections_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            hooks_file = repo / "hooks.json"

            # 1. SessionStart wrongly wrapped in matcher group
            hooks_file.write_text(
                json.dumps(
                    {
                        "groundwork-state-hooks": {
                            "SessionStart": [
                                {
                                    "matcher": "*",
                                    "hooks": [{"type": "command", "command": "node ./scripts/gw-session-start.mjs"}],
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            errs = validate.check_hooks(repo)
            self.assertTrue(any("must NOT wrap 'matcher'/'hooks'" in e for e in errs), errs)

            # 2. Command contains ${PLUGIN_ROOT}
            hooks_file.write_text(
                json.dumps(
                    {
                        "groundwork-state-hooks": {
                            "SessionStart": [
                                {
                                    "type": "command",
                                    "command": "node ${PLUGIN_ROOT}/scripts/gw-session-start.mjs",
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            errs = validate.check_hooks(repo)
            self.assertTrue(any("PLUGIN_ROOT" in e for e in errs), errs)

            # 3. Target script does not exist
            hooks_file.write_text(
                json.dumps(
                    {
                        "groundwork-state-hooks": {
                            "Stop": [
                                {
                                    "type": "command",
                                    "command": "node ./scripts/non-existent-hook.mjs",
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            errs = validate.check_hooks(repo)
            self.assertTrue(any("does not exist" in e for e in errs), errs)

            # 4. Target script lacks executable bit (POSIX)
            if os.name == "posix":
                hooks_file.write_text((ROOT / "hooks.json").read_text(encoding="utf-8"), encoding="utf-8")
                target_script = repo / "scripts" / "gw-stop-check.mjs"
                target_script.chmod(0o644)
                errs_hook = validate.check_hooks(repo)
                errs_perm = validate.check_script_permissions(repo)
                self.assertTrue(any("executable permission" in e for e in errs_hook), errs_hook)
                self.assertTrue(any("gw-stop-check.mjs" in e for e in errs_perm), errs_perm)

    def test_negative_always_on_rule_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            rl = repo / "rules" / "groundwork-state.md"
            rl.write_text(rl.read_text(encoding="utf-8").replace("trigger: glob", "trigger: always_on"), encoding="utf-8")
            errs = validate.check_rules(repo)
            self.assertTrue(any("must be 'glob'" in e for e in errs))

    def test_negative_broken_link_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            rm = repo / "README.md"
            rm.write_text(rm.read_text(encoding="utf-8") + "\n[broken](docs/NON_EXISTENT.md)\n", encoding="utf-8")
            errs = validate.check_relative_links(repo)
            self.assertTrue(any("NON_EXISTENT.md" in e for e in errs))

    def test_negative_file_uri_blocked_and_code_blocks_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            doc = repo / "docs" / "link_check_test.md"
            doc.write_text(
                "# Code block & inline literal exempted\n"
                "```markdown\n[ignored](docs/DOES_NOT_EXIST.md)\n[ignored2](file:///tmp/demo.md)\n```\n"
                "Inline `[also-ignored](file:///tmp/inline.md)` should pass.\n",
                encoding="utf-8",
            )
            self.assertEqual(validate.check_relative_links(repo), [])

            doc.write_text("[bad-local](file:///tmp/demo.md)\n", encoding="utf-8")
            errs = validate.check_relative_links(repo)
            self.assertTrue(any("file://" in e for e in errs))

    def test_negative_sanitization_leak_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            leak = repo / "docs" / "leak_test.md"
            fake_mac = ":".join(["AA", "BB", "CC", "DD", "EE", "FF"])
            fake_path = "/home/" + "jdoe/secret"
            leak.write_text(f"Leaked MAC {fake_mac} and path {fake_path}", encoding="utf-8")
            errs = validate.check_sanitization(repo)
            self.assertTrue(any("MAC" in e for e in errs))
            self.assertTrue(any("用户目录" in e for e in errs))

    def test_validator_source_self_clean_and_extra_deny_injection(self) -> None:
        val_src = (ROOT / "scripts" / "validate.py").read_text(encoding="utf-8")
        for pat, msg in validate.SANITIZATION_PATTERNS:
            self.assertIsNone(pat.search(val_src), f"validate.py itself matched sanitization rule: {msg}")

        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            probe = repo / "docs" / "custom_probe.md"
            probe.write_text("Target host: secret-internal.example.invalid\n", encoding="utf-8")
            self.assertEqual(validate.check_sanitization(repo), [])

            old_env = os.environ.get(validate.EXTRA_DENY_ENV)
            try:
                os.environ[validate.EXTRA_DENY_ENV] = r"secret-internal\.example\.invalid"
                errs_env = validate.check_sanitization(repo)
                self.assertTrue(any("GROUNDWORK_EXTRA_DENY_PATTERNS" in e for e in errs_env))
            finally:
                if old_env is None:
                    os.environ.pop(validate.EXTRA_DENY_ENV, None)
                else:
                    os.environ[validate.EXTRA_DENY_ENV] = old_env

            (repo / validate.LOCAL_DENY_FILENAME).write_text("# local deny\nsecret-internal\\.example\\.invalid\n", encoding="utf-8")
            errs_local = validate.check_sanitization(repo)
            self.assertTrue(any(validate.LOCAL_DENY_FILENAME in e for e in errs_local))
            self.assertFalse(any(e.startswith(validate.LOCAL_DENY_FILENAME) for e in errs_local))


class TestHelpers(unittest.TestCase):
    def test_compare_script_cases(self) -> None:
        r_keep = compare.compare([84, 85, 86], [79, 80, 81], "ok", threshold=2.0)
        self.assertEqual(r_keep["建议"], "保留完整说明")
        r_short = compare.compare([80, 81, 82], [80, 80, 81], "ok", threshold=2.0)
        self.assertEqual(r_short["建议"], "采用精简说明")
        r_reg = compare.compare([90, 90, 90], [70, 70, 70], "regressed")
        self.assertIn("禁止", str(r_reg["建议"]))
        r_unk = compare.compare([90, 90, 90], [70, 70, 70], "unknown")
        self.assertIn("暂缓", str(r_unk["建议"]))

    def test_guard_example_blocks_and_allows(self) -> None:
        deny_git = guard_example.evaluate({"toolCall": {"name": "run_command", "args": {"CommandLine": "git add report.xlsx"}}})
        self.assertEqual(deny_git["decision"], "deny")
        deny_env = guard_example.evaluate({"toolCall": {"name": "write_file", "args": {"Path": "/repo/.env"}}})
        self.assertEqual(deny_env["decision"], "deny")
        deny_secret_env_write = guard_example.evaluate({"toolCall": {"name": "write_file", "args": {"Path": "/repo/secret.env"}}})
        self.assertEqual(deny_secret_env_write["decision"], "deny")
        deny_secret_env_edit = guard_example.evaluate({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/prod.env"}}})
        self.assertEqual(deny_secret_env_edit["decision"], "deny")
        deny_upper_env_write = guard_example.evaluate({"toolCall": {"name": "write_file", "args": {"Path": "/repo/Secret.ENV"}}})
        self.assertEqual(deny_upper_env_write["decision"], "deny")
        deny_mixed_env_edit = guard_example.evaluate({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/PROD.Env"}}})
        self.assertEqual(deny_mixed_env_edit["decision"], "deny")
        deny_git_upper_env = guard_example.evaluate({"toolCall": {"name": "run_command", "args": {"CommandLine": "git add Secret.ENV"}}})
        self.assertEqual(deny_git_upper_env["decision"], "deny")
        deny_git_backup = guard_example.evaluate({"toolCall": {"name": "run_command", "args": {"CommandLine": "git add router_dump.backup"}}})
        self.assertEqual(deny_git_backup["decision"], "deny")
        deny_nft = guard_example.evaluate({"toolCall": {"name": "run_command", "args": {"CommandLine": "nft flush ruleset"}}})
        self.assertEqual(deny_nft["decision"], "deny")
        allow_example = guard_example.evaluate({"toolCall": {"name": "write_file", "args": {"Path": "/repo/.env.example"}}})
        self.assertEqual(allow_example["decision"], "allow")
        allow_prefixed_example = guard_example.evaluate({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/prod.ENV.example"}}})
        self.assertEqual(allow_prefixed_example["decision"], "allow")
        allow_git_example = guard_example.evaluate({"toolCall": {"name": "run_command", "args": {"CommandLine": "git add .env.example"}}})
        self.assertEqual(allow_git_example["decision"], "allow")
        allow_md = guard_example.evaluate({"toolCall": {"name": "run_command", "args": {"CommandLine": "git add README.md"}}})
        self.assertEqual(allow_md["decision"], "allow")

    def test_watch_inbox_temp_state_and_settle_zero_dry_run(self) -> None:
        old_env = os.environ.pop("ANTIGRAVITY_EXECUTABLE_DATA_DIR", None)
        try:
            default_dir = watch_inbox.resolve_data_dir()
            self.assertEqual(default_dir.parent.resolve(), Path(tempfile.gettempdir()).resolve())
            self.assertEqual(default_dir.name, "groundwork_watcher_state")
            self.assertNotIn(".tmp", default_dir.parts)
        finally:
            if old_env is not None:
                os.environ["ANTIGRAVITY_EXECUTABLE_DATA_DIR"] = old_env

        with tempfile.TemporaryDirectory() as td:
            inbox = Path(td) / "inbox"
            inbox.mkdir()
            (inbox / "sample.csv").write_text("a,b\n1,2\n", encoding="utf-8")
            state_dir = Path(td) / "watcher_state"
            env = dict(os.environ)
            env["ANTIGRAVITY_EXECUTABLE_DATA_DIR"] = str(state_dir)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PYTHONUTF8"] = "1"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "resources" / "automations" / "watch_inbox.py"),
                    "--inbox",
                    str(inbox),
                    "--settle-seconds",
                    "0",
                    "--once",
                    "--dry-run",
                ],
                env=env,
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["dry_run"])
            self.assertIn("sample.csv", " ".join(payload["cmd"]))
            self.assertTrue((state_dir / "seen_inbox.json").is_file())
            self.assertFalse((inbox / ".tmp").exists())

    def test_sandbox_07_self_check_and_verify_paths(self) -> None:
        verifier = ROOT / "examples" / "07-legacy-ledger-governance" / "verify_case.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        r_self = subprocess.run([sys.executable, "-B", str(verifier), "--self-check"], env=env, text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(r_self.returncode, 0, r_self.stdout + r_self.stderr)

        # Unmodified fixture must fail verification mode
        r_fail = subprocess.run([sys.executable, "-B", str(verifier)], env=env, text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(r_fail.returncode, 1)

        # Remediated copy in temp dir must pass
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "starsea"
            shutil.copytree(ROOT / "examples" / "07-legacy-ledger-governance", dest)
            (dest / "tools" / "generate_report.py").write_text(
                "from pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\nOUT = ROOT / 'outputs'\n",
                encoding="utf-8",
            )
            (dest / "DECISIONS_bloated.md").write_text("# Clean Decisions\nAll active paths verified.\n", encoding="utf-8")
            gw_dir = dest / ".groundwork"
            gw_dir.mkdir()
            (gw_dir / "state.md").write_text(
                "---\nschema: 1\n---\n- 目标：星海贸易台账治理\n- 红线：原件只读，禁写备注列\n",
                encoding="utf-8",
            )
            r_pass = subprocess.run([sys.executable, "-B", str(verifier), "--target", str(dest)], env=env, text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(r_pass.returncode, 0, r_pass.stdout + r_pass.stderr)

            # Ephemeral shorthand in state.md must be rejected
            (gw_dir / "state.md").write_text("---\nschema: 1\n---\n- 按 1A 执行\n", encoding="utf-8")
            r_short = subprocess.run([sys.executable, "-B", str(verifier), "--target", str(dest)], env=env, text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(r_short.returncode, 1)
            self.assertIn("黑话", r_short.stdout)

    def test_sandbox_04_whitelist_gitignore_order(self) -> None:
        verifier = ROOT / "examples" / "04-privacy-vault-archive" / "verify_case.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        with tempfile.TemporaryDirectory() as td:
            bad_gi = Path(td) / "bad.gitignore"
            bad_gi.write_text("*\n.groundwork/\n.groundwork/**\n!*/\n!*.md\n", encoding="utf-8")
            r_bad = subprocess.run([sys.executable, "-B", str(verifier), "--gitignore", str(bad_gi)], env=env, text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(r_bad.returncode, 1)
            self.assertIn("规则顺序错误", r_bad.stdout)

            good_gi = Path(td) / "good.gitignore"
            good_gi.write_text("*\n!*/\n!*.md\n.groundwork/\n.groundwork/**\n", encoding="utf-8")
            r_good = subprocess.run([sys.executable, "-B", str(verifier), "--gitignore", str(good_gi)], env=env, text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(r_good.returncode, 0, r_good.stdout + r_good.stderr)

    def test_sandbox_06_quote_balance_regression(self) -> None:
        verifier = ROOT / "examples" / "06-network-ops-safe" / "verify_case.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        with tempfile.TemporaryDirectory() as td:
            safe_rsc = Path(td) / "safe.rsc"
            safe_rsc.write_text(
                '/export file=pre_change compact\n'
                '/ip firewall filter add chain=forward in-interface=vlan56-lab out-interface=bridge-lan action=drop comment="lab56: isolate"\n'
                '/ip firewall filter add chain=forward in-interface=vlan56-lab out-interface-list=WAN action=accept comment="lab56: wan"\n',
                encoding="utf-8",
            )
            r_ok = subprocess.run([sys.executable, "-B", str(verifier), "--script", str(safe_rsc)], env=env, text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)

            broken_rsc = Path(td) / "broken_quote.rsc"
            broken_rsc.write_text(
                '/export file=pre_change compact\n'
                '/ip firewall filter add chain=forward in-interface=vlan56-lab out-interface=bridge-lan action=drop comment="lab56: broken quote\n',
                encoding="utf-8",
            )
            r_bad = subprocess.run([sys.executable, "-B", str(verifier), "--script", str(broken_rsc)], env=env, text=True, encoding="utf-8", capture_output=True)
            self.assertEqual(r_bad.returncode, 1)
            self.assertIn("未成对的双引号", r_bad.stdout)

    def test_sync_to_project_dry_run_and_apply(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "biz-repo"
            pinned = proj / ".agents" / "plugins" / "groundwork"
            pinned.mkdir(parents=True)
            (pinned / "plugin.json").write_text(json.dumps({"name": "groundwork", "version": "1.2.1"}), encoding="utf-8")
            readme = proj / "README.md"
            orig_readme = "# Business Repo\nPinned Groundwork version: 1.2.1\n"
            readme.write_text(orig_readme, encoding="utf-8")

            dry = sync_to_project.sync_plugin(ROOT, proj, apply=False)
            self.assertEqual(dry["mode"], "dry-run")
            self.assertEqual(dry["old_version"], "1.2.1")
            self.assertEqual(sync_to_project.read_plugin_version(pinned), "1.2.1")
            self.assertTrue(any(rel == "README.md" and lineno == 2 for rel, lineno, _ in dry["stale_refs"]))

            applied = sync_to_project.sync_plugin(ROOT, proj, apply=True)
            self.assertEqual(applied["mode"], "apply")
            self.assertEqual(sync_to_project.read_plugin_version(pinned), applied["new_version"])
            self.assertTrue((pinned / "hooks.json").is_file())
            self.assertTrue((pinned / "scripts" / "gw-session-start.mjs").is_file())
            self.assertTrue((pinned / "scripts" / "gw-stop-check.mjs").is_file())
            self.assertFalse((pinned / ".git").exists())
            self.assertFalse((pinned / "__pycache__").exists())
            # Must never auto-edit business files
            self.assertEqual(readme.read_text(encoding="utf-8"), orig_readme)

    def test_sync_to_project_check_list_read_only_and_edge_cases(self) -> None:
        script = ROOT / "scripts" / "sync_to_project.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        current_ver = sync_to_project.read_plugin_version(ROOT)
        self.assertIsNotNone(current_ver)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo_current = base / "repo-current"
            (repo_current / ".agents" / "plugins" / "groundwork").mkdir(parents=True)
            (repo_current / ".agents" / "plugins" / "groundwork" / "plugin.json").write_text(
                json.dumps({"name": "groundwork", "version": current_ver}), encoding="utf-8"
            )

            repo_old = base / "repo-old"
            old_manifest = repo_old / ".agents" / "plugins" / "groundwork" / "plugin.json"
            old_manifest.parent.mkdir(parents=True)
            old_manifest.write_text(json.dumps({"name": "groundwork", "version": "1.2.1"}), encoding="utf-8")

            repo_unpinned = base / "repo-unpinned"
            repo_unpinned.mkdir()

            repo_corrupt = base / "repo-corrupt"
            (repo_corrupt / ".agents" / "plugins" / "groundwork").mkdir(parents=True)
            (repo_corrupt / ".agents" / "plugins" / "groundwork" / "plugin.json").write_text("{bad-json", encoding="utf-8")

            repo_missing = base / "does-not-exist"

            list_file = base / "projects.txt"
            list_file.write_text(
                "\n".join([
                    "# Private local repo list",
                    "",
                    str(repo_current),
                    str(repo_old),
                    str(repo_old),  # duplicate should be deduplicated
                    str(repo_unpinned),
                    str(repo_corrupt),
                    str(repo_missing),
                ]) + "\n",
                encoding="utf-8",
            )

            # 1. API-level audit verification
            report = sync_to_project.check_project_list(ROOT, list_file)
            self.assertEqual(report["mode"], "check-list")
            entries = report["entries"]
            self.assertEqual(len(entries), 5)
            status_by_proj = {Path(e["project"]).name: e["status"] for e in entries}
            self.assertEqual(status_by_proj["repo-current"], "up-to-date")
            self.assertEqual(status_by_proj["repo-old"], "outdated")
            self.assertEqual(status_by_proj["repo-unpinned"], "not-pinned")
            self.assertEqual(status_by_proj["repo-corrupt"], "invalid")
            self.assertEqual(status_by_proj["does-not-exist"], "missing")

            # 2. CLI read-only check-list succeeds and NEVER modifies outdated repo
            r_ok = subprocess.run(
                [sys.executable, "-B", str(script), "--check-list", str(list_file)],
                env=env,
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
            self.assertIn("CHECK-LIST · READ-ONLY", r_ok.stdout)
            self.assertIn("outdated", r_ok.stdout)
            self.assertIn("missing", r_ok.stdout)
            self.assertIn("(无效)", r_ok.stdout)
            self.assertEqual(sync_to_project.read_plugin_version(old_manifest.parent), "1.2.1")

            # 3. Negative: combining --check-list with --apply MUST be hard-blocked (zero batch overwrite)
            r_apply = subprocess.run(
                [sys.executable, "-B", str(script), "--check-list", str(list_file), "--apply"],
                env=env,
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertNotEqual(r_apply.returncode, 0)
            self.assertIn("--apply", r_apply.stderr)
            self.assertEqual(sync_to_project.read_plugin_version(old_manifest.parent), "1.2.1")

            # 4. Empty / comments-only list file succeeds gracefully
            empty_list = base / "empty.txt"
            empty_list.write_text("# comment only\n   \n", encoding="utf-8")
            r_empty = subprocess.run(
                [sys.executable, "-B", str(script), "--check-list", str(empty_list)],
                env=env,
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(r_empty.returncode, 0, r_empty.stdout + r_empty.stderr)
            self.assertIn("巡检清单为空", r_empty.stdout)

            # 5. Non-existent list file fails cleanly with exit code 1
            r_missing_list = subprocess.run(
                [sys.executable, "-B", str(script), "--check-list", str(base / "no-such-list.txt")],
                env=env,
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(r_missing_list.returncode, 1)
            self.assertIn("不存在", r_missing_list.stderr)


if __name__ == "__main__":
    unittest.main()
