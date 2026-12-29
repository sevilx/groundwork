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

    def test_negative_verifier_write_tool_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            ag = repo / "agents" / "gw-verifier.md"
            ag.write_text(ag.read_text(encoding="utf-8").replace("- send_message", "- send_message\n  - write_file"), encoding="utf-8")
            errs = validate.check_agents(repo)
            self.assertTrue(any("write_file" in e for e in errs))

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

    def test_negative_sanitization_leak_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = self._clone_repo(td)
            leak = repo / "docs" / "leak_test.md"
            fake_mac = ":".join(["AA", "BB", "CC", "DD", "EE", "FF"])
            fake_path = "/home/" + "jdoe/secret"
            leak.write_text(f"Leaked MAC {fake_mac} and path {fake_path}", encoding="utf-8")
            errs = validate.check_sanitization(repo)
            self.assertTrue(any("MAC" in e for e in errs))
            self.assertTrue(any("绝对路径" in e for e in errs))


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
        deny_nft = guard_example.evaluate({"toolCall": {"name": "run_command", "args": {"CommandLine": "nft flush ruleset"}}})
        self.assertEqual(deny_nft["decision"], "deny")
        allow_example = guard_example.evaluate({"toolCall": {"name": "write_file", "args": {"Path": "/repo/.env.example"}}})
        self.assertEqual(allow_example["decision"], "allow")
        allow_prefixed_example = guard_example.evaluate({"toolCall": {"name": "edit_file", "args": {"Path": "/repo/prod.env.example"}}})
        self.assertEqual(allow_prefixed_example["decision"], "allow")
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
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        r_self = subprocess.run([sys.executable, "-B", str(verifier), "--self-check"], env=env, text=True, capture_output=True)
        self.assertEqual(r_self.returncode, 0, r_self.stdout + r_self.stderr)

        # Unmodified fixture must fail verification mode
        r_fail = subprocess.run([sys.executable, "-B", str(verifier)], env=env, text=True, capture_output=True)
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
            r_pass = subprocess.run([sys.executable, "-B", str(verifier), "--target", str(dest)], env=env, text=True, capture_output=True)
            self.assertEqual(r_pass.returncode, 0, r_pass.stdout + r_pass.stderr)

            # Ephemeral shorthand in state.md must be rejected
            (gw_dir / "state.md").write_text("---\nschema: 1\n---\n- 按 1A 执行\n", encoding="utf-8")
            r_short = subprocess.run([sys.executable, "-B", str(verifier), "--target", str(dest)], env=env, text=True, capture_output=True)
            self.assertEqual(r_short.returncode, 1)
            self.assertIn("黑话", r_short.stdout)

    def test_sandbox_04_whitelist_gitignore_order(self) -> None:
        verifier = ROOT / "examples" / "04-privacy-vault-archive" / "verify_case.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        with tempfile.TemporaryDirectory() as td:
            bad_gi = Path(td) / "bad.gitignore"
            bad_gi.write_text("*\n.groundwork/\n.groundwork/**\n!*/\n!*.md\n", encoding="utf-8")
            r_bad = subprocess.run([sys.executable, "-B", str(verifier), "--gitignore", str(bad_gi)], env=env, text=True, capture_output=True)
            self.assertEqual(r_bad.returncode, 1)
            self.assertIn("规则顺序错误", r_bad.stdout)

            good_gi = Path(td) / "good.gitignore"
            good_gi.write_text("*\n!*/\n!*.md\n.groundwork/\n.groundwork/**\n", encoding="utf-8")
            r_good = subprocess.run([sys.executable, "-B", str(verifier), "--gitignore", str(good_gi)], env=env, text=True, capture_output=True)
            self.assertEqual(r_good.returncode, 0, r_good.stdout + r_good.stderr)


if __name__ == "__main__":
    unittest.main()
