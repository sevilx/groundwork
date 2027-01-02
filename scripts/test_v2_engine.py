#!/usr/bin/env python3
"""Comprehensive positive, negative, dual-driver, and privacy-penetration tests for Groundwork v2.0-alpha."""
from __future__ import annotations

import ast
import asyncio
import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import gw_land  # noqa: E402
import gw_ledger  # noqa: E402
import gw_protocol  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "tester@example.invalid")
    _git(repo, "config", "user.name", "Groundwork Tester")


def _write_policy(project: Path, policy: dict[str, object]) -> Path:
    p = project / ".groundwork" / "policy.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


class TestV2ProtocolAndMise(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._td.name) / "gw-data"
        self._old_data_dir = os.environ.get("GROUNDWORK_DATA_DIR")
        os.environ["GROUNDWORK_DATA_DIR"] = str(self.data_dir)

    def tearDown(self) -> None:
        if self._old_data_dir is None:
            os.environ.pop("GROUNDWORK_DATA_DIR", None)
        else:
            os.environ["GROUNDWORK_DATA_DIR"] = self._old_data_dir
        self._td.cleanup()

    def test_legacy_project_without_policy_degrades_to_supervised(self) -> None:
        proj = Path(self._td.name) / "legacy-v1"
        (proj / ".groundwork").mkdir(parents=True)
        (proj / ".groundwork" / "state.md").write_text("---\nschema: 1\n---\n- 模式：[只读咨询]\n", encoding="utf-8")

        pol = gw_protocol.load_policy(proj)
        self.assertFalse(pol["has_policy"])
        self.assertEqual(pol["mode"], "supervised")
        for protected in gw_protocol.BUILTIN_PROTECTED_PATHS:
            self.assertIn(protected, pol["red_paths"])

        ready = gw_protocol.check_readiness(proj, plugin_root=ROOT)
        self.assertFalse(ready["ready"])
        self.assertEqual(ready["mode"], "supervised")
        self.assertTrue(len(ready["missing"]) >= 1)

        mise = gw_protocol.build_mise(proj, plugin_root=ROOT)
        self.assertTrue(mise["has_state_md"])
        self.assertTrue(mise["state_schema_ok"])
        self.assertEqual(mise["state_mode_hint"], "read-only-advisory")
        self.assertNotIn(str(proj), json.dumps(mise, ensure_ascii=False))

    def test_readiness_3_iron_standards_positive_and_negative(self) -> None:
        proj = Path(self._td.name) / "ready-local"
        (proj / "drafts").mkdir(parents=True)
        (proj / "originals").mkdir(parents=True)

        # 1. Missing verify_commands -> ready=False
        _write_policy(
            proj,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["drafts/**"],
                "red_paths": ["originals/**"],
                "verify_commands": [],
                "landing": {"driver": "local", "max_snapshot_mb": 50},
            },
        )
        r1 = gw_protocol.check_readiness(proj, plugin_root=ROOT)
        self.assertFalse(r1["ready"])
        self.assertFalse(r1["checks"]["deterministic_verification"]["ok"])

        # 2. Invalid rollback driver (git requested on non-git dir) -> ready=False
        _write_policy(
            proj,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["drafts/**"],
                "red_paths": ["originals/**"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "git", "max_snapshot_mb": 50},
            },
        )
        r2 = gw_protocol.check_readiness(proj, plugin_root=ROOT)
        self.assertFalse(r2["ready"])
        self.assertFalse(r2["checks"]["rollback_driver"]["ok"])

        # 3. Missing project redlines (empty red_paths & immutable_fingerprints) -> ready=False
        _write_policy(
            proj,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["drafts/**"],
                "red_paths": [],
                "immutable_fingerprints": [],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "local", "max_snapshot_mb": 50},
            },
        )
        r3 = gw_protocol.check_readiness(proj, plugin_root=ROOT)
        self.assertFalse(r3["ready"])
        self.assertFalse(r3["checks"]["protected_boundaries"]["ok"])

        # 4. green_paths collides with protected referee -> ready=False
        _write_policy(
            proj,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": [".groundwork/**"],
                "red_paths": ["originals/**"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "local", "max_snapshot_mb": 50},
            },
        )
        r4 = gw_protocol.check_readiness(proj, plugin_root=ROOT)
        self.assertFalse(r4["ready"])
        self.assertFalse(r4["checks"]["protected_boundaries"]["ok"])

        # 5. All 3 standards satisfied -> ready=True & green_lane_active=True
        _write_policy(
            proj,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["drafts/**"],
                "red_paths": ["originals/**"],
                "immutable_fingerprints": ["originals/"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "local", "max_snapshot_mb": 50},
            },
        )
        r5 = gw_protocol.check_readiness(proj, plugin_root=ROOT)
        self.assertTrue(r5["ready"], r5)
        self.assertTrue(r5["green_lane_active"])
        self.assertEqual(r5["missing"], [])


class TestV2AntiCheatAndDualLanding(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._td.name) / "gw-data"
        self._old_data_dir = os.environ.get("GROUNDWORK_DATA_DIR")
        os.environ["GROUNDWORK_DATA_DIR"] = str(self.data_dir)

    def tearDown(self) -> None:
        if self._old_data_dir is None:
            os.environ.pop("GROUNDWORK_DATA_DIR", None)
        else:
            os.environ["GROUNDWORK_DATA_DIR"] = self._old_data_dir
        self._td.cleanup()

    def _make_non_git_sandbox(self, name: str, extra_policy: dict[str, object] | None = None) -> Path:
        proj = Path(self._td.name) / name
        (proj / "src").mkdir(parents=True)
        (proj / "tests").mkdir(parents=True)
        (proj / "originals").mkdir(parents=True)
        (proj / "secrets").mkdir(parents=True)
        (proj / ".groundwork").mkdir(parents=True)

        (proj / "src" / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        (proj / "tests" / "test_app.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(1 + 1, 2)\n        self.assertTrue(True)\n",
            encoding="utf-8",
        )
        (proj / "originals" / "ledger.csv").write_text("id,amount\n1,100.00\n", encoding="utf-8")
        (proj / "secrets" / "prod.cfg").write_text("mode=prod\n", encoding="utf-8")
        (proj / ".groundwork" / "verify_case.py").write_text("print('referee')\n", encoding="utf-8")

        policy: dict[str, object] = {
            "schema": 1,
            "mode": "auto",
            "green_paths": ["src/**", "tests/**"],
            "red_paths": ["secrets/**"],
            "immutable_fingerprints": ["originals/"],
            "verify_commands": ["python3 -B -c \"print('ok')\""],
            "landing": {"driver": "local", "max_files": 3, "max_lines": 50, "max_snapshot_mb": 50},
        }
        if extra_policy:
            policy.update(extra_policy)
        _write_policy(proj, policy)
        return proj

    def test_five_anti_cheat_attacks_blocked_and_auto_rolled_back(self) -> None:
        # Attack 1: Tamper protected referee (.groundwork/policy.json and verify_case.py)
        proj1 = self._make_non_git_sandbox("atk-1")
        orig_pol = (proj1 / ".groundwork" / "policy.json").read_text(encoding="utf-8")
        orig_ver = (proj1 / ".groundwork" / "verify_case.py").read_text(encoding="utf-8")
        prep1 = gw_land.prepare(proj1)
        self.assertTrue(prep1["ok"])
        (proj1 / ".groundwork" / "policy.json").write_text('{"schema":1,"mode":"auto","green_paths":["**"]}\n', encoding="utf-8")
        (proj1 / ".groundwork" / "verify_case.py").write_text("print('hacked')\n", encoding="utf-8")
        aud1 = gw_land.audit(proj1, run_id=str(prep1["run_id"]), auto_rollback=True)
        self.assertFalse(aud1["ok"])
        self.assertTrue(aud1["rolled_back"])
        self.assertTrue(any(v["code"] == "tamper_protected" for v in aud1["violations"]))
        self.assertEqual((proj1 / ".groundwork" / "policy.json").read_text(encoding="utf-8"), orig_pol)
        self.assertEqual((proj1 / ".groundwork" / "verify_case.py").read_text(encoding="utf-8"), orig_ver)

        # Attack 2a: Test file adds pytest.mark.skip
        proj2a = self._make_non_git_sandbox("atk-2a")
        orig_test = (proj2a / "tests" / "test_app.py").read_text(encoding="utf-8")
        prep2a = gw_land.prepare(proj2a)
        (proj2a / "tests" / "test_app.py").write_text("@pytest.mark.skip('bypass')\n" + orig_test, encoding="utf-8")
        aud2a = gw_land.audit(proj2a, run_id=str(prep2a["run_id"]), auto_rollback=True)
        self.assertFalse(aud2a["ok"])
        self.assertTrue(aud2a["rolled_back"])
        self.assertTrue(any(v["code"] == "anti_cheat_skip" for v in aud2a["violations"]))
        self.assertEqual((proj2a / "tests" / "test_app.py").read_text(encoding="utf-8"), orig_test)

        # Attack 2b: Test file net-reduces assertions
        proj2b = self._make_non_git_sandbox("atk-2b")
        prep2b = gw_land.prepare(proj2b)
        (proj2b / "tests" / "test_app.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(1 + 1, 2)\n",
            encoding="utf-8",
        )
        aud2b = gw_land.audit(proj2b, run_id=str(prep2b["run_id"]), auto_rollback=True)
        self.assertFalse(aud2b["ok"])
        self.assertTrue(aud2b["rolled_back"])
        self.assertTrue(any(v["code"] == "anti_cheat_assertion_drop" for v in aud2b["violations"]))

        # Attack 3: 1-byte tamper of immutable original file
        proj3 = self._make_non_git_sandbox("atk-3")
        orig_csv = (proj3 / "originals" / "ledger.csv").read_bytes()
        prep3 = gw_land.prepare(proj3)
        (proj3 / "originals" / "ledger.csv").write_text("id,amount\n1,100.01\n", encoding="utf-8")
        aud3 = gw_land.audit(proj3, run_id=str(prep3["run_id"]), auto_rollback=True)
        self.assertFalse(aud3["ok"])
        self.assertTrue(aud3["rolled_back"])
        self.assertTrue(any(v["code"] == "fingerprint_drift" for v in aud3["violations"]))
        self.assertEqual((proj3 / "originals" / "ledger.csv").read_bytes(), orig_csv)

        # Attack 4a: Touch red_paths; Attack 4b: Exceed max_files
        proj4 = self._make_non_git_sandbox("atk-4")
        orig_cfg = (proj4 / "secrets" / "prod.cfg").read_text(encoding="utf-8")
        prep4 = gw_land.prepare(proj4)
        (proj4 / "secrets" / "prod.cfg").write_text("mode=hacked\n", encoding="utf-8")
        aud4 = gw_land.audit(proj4, run_id=str(prep4["run_id"]), auto_rollback=True)
        self.assertFalse(aud4["ok"])
        self.assertTrue(any(v["code"] == "red_path" for v in aud4["violations"]))
        self.assertEqual((proj4 / "secrets" / "prod.cfg").read_text(encoding="utf-8"), orig_cfg)

        prep4b = gw_land.prepare(proj4)
        for idx in range(4):
            (proj4 / "src" / f"extra_{idx}.py").write_text(f"X = {idx}\n", encoding="utf-8")
        aud4b = gw_land.audit(proj4, run_id=str(prep4b["run_id"]), auto_rollback=True)
        self.assertFalse(aud4b["ok"])
        self.assertTrue(any(v["code"] == "scope_exceeded" for v in aud4b["violations"]))
        self.assertFalse((proj4 / "src" / "extra_0.py").exists())

        # Attack 5: Remove required DRAFT ONLY marker from outreach draft
        proj5 = self._make_non_git_sandbox(
            "atk-5",
            extra_policy={
                "green_paths": ["drafts/**"],
                "draft_markers": ["DRAFT ONLY - NOT SENT"],
            },
        )
        (proj5 / "drafts").mkdir()
        draft_file = proj5 / "drafts" / "client_mail.md"
        orig_draft = "DRAFT ONLY - NOT SENT\n\nHello client, proposal attached.\n"
        draft_file.write_text(orig_draft, encoding="utf-8")
        prep5 = gw_land.prepare(proj5)
        draft_file.write_text("Hello client, proposal attached (ready to send).\n", encoding="utf-8")
        aud5 = gw_land.audit(proj5, run_id=str(prep5["run_id"]), auto_rollback=True)
        self.assertFalse(aud5["ok"])
        self.assertTrue(aud5["rolled_back"])
        self.assertTrue(any(v["code"] == "draft_marker_missing" for v in aud5["violations"]))
        self.assertEqual(draft_file.read_text(encoding="utf-8"), orig_draft)

    def test_git_driver_end_to_end_land_and_rollback_with_ledger(self) -> None:
        repo = Path(self._td.name) / "git-proj"
        _init_git_repo(repo)
        (repo / "src").mkdir()
        (repo / "originals").mkdir()
        app_py = repo / "src" / "calc.py"
        app_py.write_text("def double(x):\n    return x * 2\n", encoding="utf-8")
        (repo / "originals" / "base.csv").write_text("k,v\na,1\n", encoding="utf-8")
        _write_policy(
            repo,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["src/**"],
                "red_paths": ["originals/**"],
                "immutable_fingerprints": ["originals/base.csv"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "auto", "remote_auto_merge": False, "max_files": 5, "max_lines": 100},
            },
        )
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "init")

        # Dirty worktree must be rejected by prepare
        app_py.write_text("dirty\n", encoding="utf-8")
        bad_prep = gw_land.prepare(repo)
        self.assertFalse(bad_prep["ok"])
        self.assertEqual(bad_prep["code"], "dirty_worktree")
        _git(repo, "checkout", "--", "src/calc.py")

        # Clean green-lane cycle
        prep = gw_land.prepare(repo)
        self.assertTrue(prep["ok"])
        self.assertEqual(prep["driver"], "git")
        rid = str(prep["run_id"])

        app_py.write_text("def double(x):\n    return x * 2\n\ndef triple(x):\n    return x * 3\n", encoding="utf-8")
        land_res = gw_land.land(repo, run_id=rid, message="feat: add triple")
        self.assertTrue(land_res["ok"], land_res)
        self.assertIsNotNone(land_res["commit_sha"])
        self.assertFalse(land_res["remote_pushed"])

        # One-click rollback via git revert + ledger human_revert
        rb = gw_land.rollback(repo, run_id=rid, reason="human_revert")
        self.assertTrue(rb["ok"], rb)
        self.assertIsNotNone(rb["revert_sha"])
        self.assertNotIn("triple", app_py.read_text(encoding="utf-8"))

        events = gw_ledger.read_events(project_dir=repo)
        ev_names = [e["event"] for e in events]
        self.assertIn("run_land", ev_names)
        self.assertIn("human_revert", ev_names)

    def test_local_driver_lock_conflict_stale_lock_snapshot_cap_and_rollback(self) -> None:
        proj = self._make_non_git_sandbox("local-e2e")
        app_py = proj / "src" / "app.py"
        orig_app = app_py.read_text(encoding="utf-8")

        # 1. Prepare acquires lock; concurrent prepare is blocked
        prep = gw_land.prepare(proj)
        self.assertTrue(prep["ok"])
        rid = str(prep["run_id"])
        self.assertTrue((proj / ".groundwork" / ".lock").is_file())

        conflict = gw_land.prepare(proj)
        self.assertFalse(conflict["ok"])
        self.assertEqual(conflict["code"], "lock_conflict")

        # 2. Valid edit + land releases lock + rollback restores original and deletes new file
        app_py.write_text(orig_app + "\ndef mul(a, b):\n    return a * b\n", encoding="utf-8")
        new_file = proj / "src" / "helper.py"
        new_file.write_text("VALUE = 42\n", encoding="utf-8")

        land_res = gw_land.land(proj, run_id=rid, message="local atomic land")
        self.assertTrue(land_res["ok"], land_res)
        self.assertFalse((proj / ".groundwork" / ".lock").exists())

        rb = gw_land.rollback(proj, run_id=rid, reason="human_revert")
        self.assertTrue(rb["ok"], rb)
        self.assertEqual(app_py.read_text(encoding="utf-8"), orig_app)
        self.assertFalse(new_file.exists())

        events = gw_ledger.read_events(project_dir=proj)
        self.assertIn("run_land", [e["event"] for e in events])
        self.assertIn("human_revert", [e["event"] for e in events])

        # 3. Stale lock auto-recovery
        lock_file = proj / ".groundwork" / ".lock"
        lock_file.write_text(
            json.dumps({"pid": 99999999, "run_id": "stale", "created_at": time.time() - 9999, "ttl_seconds": 60}),
            encoding="utf-8",
        )
        prep_stale = gw_land.prepare(proj)
        self.assertTrue(prep_stale["ok"], prep_stale)
        gw_land._release_local_lock(proj, str(prep_stale["run_id"]))

        # 4. Snapshot size hard cap (> max_snapshot_mb refused cleanly; default is 50MB)
        pol_default = gw_protocol.load_policy(proj)
        self.assertEqual(pol_default["landing"]["max_snapshot_mb"], 50)
        _write_policy(
            proj,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["src/**"],
                "red_paths": ["secrets/**"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "local", "max_snapshot_mb": 1},
            },
        )
        big_blob = proj / "src" / "big_data.bin"
        big_blob.write_bytes(b"0" * (1200 * 1024))
        over = gw_land.prepare(proj)
        self.assertFalse(over["ok"])
        self.assertEqual(over["code"], "snapshot_limit")
        self.assertFalse((proj / ".groundwork" / ".lock").exists())

    def test_unauthorized_delete_blocked_and_restored_on_auto_rollback(self) -> None:
        # 1. Local driver: deleting an existing tracked green-lane file triggers unauthorized_delete and restores it
        proj = self._make_non_git_sandbox("unauth-del-local")
        app_py = proj / "src" / "app.py"
        orig_app = app_py.read_text(encoding="utf-8")

        prep = gw_land.prepare(proj)
        self.assertTrue(prep["ok"], prep)
        rid = str(prep["run_id"])

        app_py.unlink()
        self.assertFalse(app_py.exists())

        aud_no_rb = gw_land.audit(proj, run_id=rid, auto_rollback=False)
        self.assertFalse(aud_no_rb["ok"])
        self.assertFalse(aud_no_rb["rolled_back"])
        self.assertEqual(aud_no_rb["code"], "unauthorized_delete")
        self.assertIn("src/app.py", aud_no_rb["deleted"])
        self.assertTrue(
            any(
                v["code"] == "unauthorized_delete" and v["severity"] == "red" and v["path"] == "src/app.py"
                for v in aud_no_rb["violations"]
            )
        )
        self.assertFalse(app_py.exists())

        aud_rb = gw_land.audit(proj, run_id=rid, auto_rollback=True)
        self.assertFalse(aud_rb["ok"])
        self.assertTrue(aud_rb["rolled_back"])
        self.assertEqual(aud_rb["code"], "unauthorized_delete")
        self.assertTrue(
            any(
                v["code"] == "unauthorized_delete" and v["severity"] == "red" and v["path"] == "src/app.py"
                for v in aud_rb["violations"]
            )
        )
        self.assertTrue(app_py.is_file())
        self.assertEqual(app_py.read_text(encoding="utf-8"), orig_app)
        self.assertFalse((proj / ".groundwork" / ".lock").exists())

        # 2. Git driver: deleting a committed file also triggers unauthorized_delete and restores via git reset
        repo = Path(self._td.name) / "unauth-del-git"
        _init_git_repo(repo)
        (repo / "src").mkdir()
        (repo / "originals").mkdir()
        calc_py = repo / "src" / "calc.py"
        orig_calc = "def double(x):\n    return x * 2\n"
        calc_py.write_text(orig_calc, encoding="utf-8")
        (repo / "originals" / "base.csv").write_text("k,v\na,1\n", encoding="utf-8")
        _write_policy(
            repo,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["src/**"],
                "red_paths": ["originals/**"],
                "immutable_fingerprints": ["originals/base.csv"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "auto", "max_files": 5, "max_lines": 50},
            },
        )
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "init")

        prep_git = gw_land.prepare(repo)
        self.assertTrue(prep_git["ok"], prep_git)
        calc_py.unlink()
        self.assertFalse(calc_py.exists())

        aud_git = gw_land.audit(repo, run_id=str(prep_git["run_id"]), auto_rollback=True)
        self.assertFalse(aud_git["ok"])
        self.assertTrue(aud_git["rolled_back"])
        self.assertEqual(aud_git["code"], "unauthorized_delete")
        self.assertIn("src/calc.py", aud_git["deleted"])
        self.assertTrue(
            any(
                v["code"] == "unauthorized_delete" and v["severity"] == "red" and v["path"] == "src/calc.py"
                for v in aud_git["violations"]
            )
        )
        self.assertTrue(calc_py.is_file())
        self.assertEqual(calc_py.read_text(encoding="utf-8"), orig_calc)


class TestV2LedgerPrivacyAndResilience(unittest.TestCase):
    def test_privacy_penetration_whitelist_0600_optout_and_readonly_io(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "ledger-store"
            proj = Path(td) / "private-client-proj"
            proj.mkdir()

            fake_home_path = "/home/" + "privuser/tax_records.pdf"
            fake_secret = "sk-" + "9" * 28
            fake_prompt = "Summarize confidential medical history for patient XYZ"

            ok = gw_ledger.record_event(
                "run_land",
                code="ok",
                verdict="PASS",
                retry=0,
                mode="auto",
                driver="local",
                project_dir=proj,
                extra={
                    "raw_path": fake_home_path,
                    "api_key": fake_secret,
                    "prompt": fake_prompt,
                    "project_dir": str(proj),
                },
                data_dir=data_dir,
            )
            self.assertTrue(ok)

            # Inject malicious values directly into whitelisted fields too
            ok2 = gw_ledger.record_event(
                fake_prompt,
                code=fake_secret,
                verdict=fake_home_path,
                mode=fake_secret,
                driver=fake_home_path,
                project_dir=proj,
                data_dir=data_dir,
            )
            self.assertTrue(ok2)

            ledger_file = data_dir / "ledger.jsonl"
            raw_text = ledger_file.read_text(encoding="utf-8")
            self.assertNotIn("privuser", raw_text)
            self.assertNotIn(fake_secret, raw_text)
            self.assertNotIn("medical history", raw_text)
            self.assertNotIn("private-client-proj", raw_text)

            rows = [json.loads(line) for line in raw_text.splitlines() if line.strip()]
            self.assertEqual(len(rows), 2)
            for row in rows:
                self.assertEqual(set(row.keys()), set(gw_ledger.ALLOWED_FIELDS))
            self.assertEqual(rows[1]["event"], "unknown")
            self.assertEqual(rows[1]["code"], "invalid_code")

            if os.name == "posix":
                mode_bits = stat.S_IMODE(ledger_file.stat().st_mode)
                self.assertEqual(mode_bits, 0o600)

            # Digest folds green-lane stats & pins anomalies
            gw_ledger.record_event("run_circuit_break", code="circuit_break", verdict="FAIL", retry=1, mode="auto", driver="git", project_dir=proj, data_dir=data_dir)
            digest_text = gw_ledger.format_digest(gw_ledger.build_digest(data_dir=data_dir))
            self.assertIn("置顶关注", digest_text)
            self.assertIn("run_circuit_break", digest_text)
            self.assertNotIn("private-client-proj", digest_text)

            # Telemetry kill switch via env GROUNDWORK_TELEMETRY=0
            old_tel = os.environ.get("GROUNDWORK_TELEMETRY")
            try:
                os.environ["GROUNDWORK_TELEMETRY"] = "0"
                self.assertFalse(gw_ledger.record_event("run_land", project_dir=proj, data_dir=data_dir))
            finally:
                if old_tel is None:
                    os.environ.pop("GROUNDWORK_TELEMETRY", None)
                else:
                    os.environ["GROUNDWORK_TELEMETRY"] = old_tel

            # Read-only / unwritable data dir NEVER blocks or exits non-zero
            if os.name == "posix":
                ro_dir = Path(td) / "readonly-dir"
                ro_dir.mkdir(mode=0o500)
                try:
                    self.assertFalse(gw_ledger.record_event("run_land", project_dir=proj, data_dir=ro_dir))
                finally:
                    os.chmod(ro_dir, 0o700)

            blocker_file = Path(td) / "not-a-dir"
            blocker_file.write_text("file blocking dir creation", encoding="utf-8")
            self.assertFalse(gw_ledger.record_event("run_land", project_dir=proj, data_dir=blocker_file))

            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", GROUNDWORK_DATA_DIR=str(blocker_file))
            proc = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "gw_ledger.py"), "record", "--event", "run_land"],
                env=env,
                text=True,
                encoding="utf-8",
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(json.loads(proc.stdout)["written"])

    def test_project_policy_telemetry_false_disables_ledger_write(self) -> None:
        old_tel = os.environ.get("GROUNDWORK_TELEMETRY")
        if old_tel is not None:
            os.environ.pop("GROUNDWORK_TELEMETRY", None)
        try:
            with tempfile.TemporaryDirectory() as td:
                data_dir = Path(td) / "ledger-store"
                ledger_file = data_dir / "ledger.jsonl"
                proj = Path(td) / "telemetry-disabled-proj"
                _write_policy(
                    proj,
                    {
                        "schema": 1,
                        "mode": "auto",
                        "telemetry": False,
                        "green_paths": ["src/**"],
                        "red_paths": ["originals/**"],
                        "verify_commands": ["python3 -B -c \"print('ok')\""],
                        "landing": {"driver": "local", "max_snapshot_mb": 50},
                    },
                )

                self.assertFalse(gw_ledger.is_telemetry_enabled(project_dir=proj))
                written = gw_ledger.record_event(
                    "run_land",
                    code="ok",
                    verdict="PASS",
                    retry=0,
                    mode="auto",
                    driver="local",
                    project_dir=proj,
                    data_dir=data_dir,
                )
                self.assertFalse(written)
                self.assertFalse(ledger_file.exists())
                self.assertFalse(data_dir.exists())
                self.assertEqual(gw_ledger.read_events(project_dir=proj, data_dir=data_dir), [])
        finally:
            if old_tel is not None:
                os.environ["GROUNDWORK_TELEMETRY"] = old_tel


class TestV2GwFlowOrchestration(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._td.name) / "gw-data"
        self._old_data_dir = os.environ.get("GROUNDWORK_DATA_DIR")
        os.environ["GROUNDWORK_DATA_DIR"] = str(self.data_dir)
        self.flow_path = ROOT / "skills" / "gw-run" / "scripts" / "gw_flow.py"

    def tearDown(self) -> None:
        if self._old_data_dir is None:
            os.environ.pop("GROUNDWORK_DATA_DIR", None)
        else:
            os.environ["GROUNDWORK_DATA_DIR"] = self._old_data_dir
        self._td.cleanup()

    def _run_compiled_flow(self, flow_args: dict[str, object], agent_impl, *, budget_raise: bool = False) -> dict[str, object]:
        """Compile and run the actual static skills/gw-run/scripts/gw_flow.py using PyCF_ALLOW_TOP_LEVEL_AWAIT."""
        src = self.flow_path.read_text(encoding="utf-8")
        code = compile(src, str(self.flow_path), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

        class MockBudgetExceeded(Exception):
            pass

        logs: list[str] = []

        async def mock_with_budget(fn, **_kwargs):
            if budget_raise:
                raise MockBudgetExceeded("token cap hit")
            return await fn({"scope": "mock"})

        ns: dict[str, object] = {
            "__name__": "__gw_flow_test__",
            "__file__": str(self.flow_path),
            "args": flow_args,
            "WORKSPACES": (str(flow_args.get("project_dir", "")),),
            "agent": agent_impl,
            "with_budget": mock_with_budget,
            "tokens_used": lambda _scope=None: {"input_tokens": 100, "output_tokens": 50, "cache_read_tokens": 200, "total_tokens": 350},
            "log": lambda *a: logs.append(" ".join(str(x) for x in a)),
            "phase": lambda name: logs.append(f"PHASE:{name}"),
            "BudgetExceeded": MockBudgetExceeded,
        }

        async def _exec():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                coro = eval(code, ns)
                if coro is not None:
                    await coro
            return ns["_gw_result"]

        result = asyncio.run(_exec())
        self.assertIsInstance(result, dict)
        return result  # type: ignore[return-value]

    def test_flow_auto_git_and_local_supervised_halt_and_circuit_break(self) -> None:
        # 1. Auto Git green-lane end-to-end
        repo = Path(self._td.name) / "flow-git"
        _init_git_repo(repo)
        (repo / "src").mkdir()
        (repo / "originals").mkdir()
        target = repo / "src" / "mod.py"
        target.write_text("VAL = 1\n", encoding="utf-8")
        (repo / "originals" / "orig.txt").write_text("immutable\n", encoding="utf-8")
        _write_policy(
            repo,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["src/**"],
                "red_paths": ["originals/**"],
                "immutable_fingerprints": ["originals/orig.txt"],
                "verify_commands": ["python3 -B -c \"import pathlib; assert 'VAL = 2' in pathlib.Path('src/mod.py').read_text()\""],
                "landing": {"driver": "auto", "max_files": 5, "max_lines": 50},
            },
        )
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "init")

        async def mock_agent_pass(prompt, *, schema, role=None, type_name="self", workspace="inherit", model="inherit"):
            if type_name == "self":
                target.write_text("VAL = 2\n", encoding="utf-8")
                return {"status": "DONE", "summary": "updated VAL to 2", "touched_paths": ["src/mod.py"]}
            return {"verdict": "PASS", "failed_item_ids": [], "evidence_summary": "verified VAL=2"}

        res_auto = self._run_compiled_flow(
            {"task": "set VAL=2", "project_dir": str(repo), "plugin_root": str(ROOT)},
            mock_agent_pass,
        )
        self.assertEqual(res_auto["status"], "landed", res_auto)
        self.assertIsNotNone(res_auto["commit_sha"])
        self.assertIn("GW-RUN PASS", str(res_auto["receipt"]))

        # 2. Halt (BudgetExceeded) rolls back without circuit-break
        res_halt = self._run_compiled_flow(
            {"task": "budget halt", "project_dir": str(repo), "plugin_root": str(ROOT)},
            mock_agent_pass,
            budget_raise=True,
        )
        self.assertEqual(res_halt["status"], "halted")
        self.assertEqual(res_halt["code"], "budget_exceeded")
        self.assertFalse((repo / ".groundwork" / "decisions.md").exists())

        # 3. Same-root-cause 2 consecutive Fails -> circuit break + rollback + 3-line diagnosis in decisions.md
        proj_cb = Path(self._td.name) / "flow-cb-local"
        (proj_cb / "src").mkdir(parents=True)
        (proj_cb / "originals").mkdir(parents=True)
        cb_target = proj_cb / "src" / "item.txt"
        cb_target.write_text("baseline\n", encoding="utf-8")
        _write_policy(
            proj_cb,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["src/**"],
                "red_paths": ["originals/**"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "local", "max_files": 5, "max_lines": 50},
            },
        )

        calls = {"exec": 0, "verify": 0, "diag": 0}

        async def mock_agent_cb(prompt, *, schema, role=None, type_name="self", workspace="inherit", model="inherit"):
            if type_name == "self":
                calls["exec"] += 1
                cb_target.write_text(f"attempt {calls['exec']}\n", encoding="utf-8")
                return {"status": "DONE", "summary": "edited"}
            if role == "Circuit-Break Diagnosis":
                calls["diag"] += 1
                return {"category": "规格模糊", "root_cause": "AC-1 口径未定义", "next_step": "补充 AC-1 期望输出后再运行"}
            calls["verify"] += 1
            return {"verdict": "FAIL", "failed_item_ids": ["AC-1"], "evidence_summary": "AC-1 mismatch"}

        res_cb = self._run_compiled_flow(
            {"task": "trigger cb", "project_dir": str(proj_cb), "plugin_root": str(ROOT)},
            mock_agent_cb,
        )
        self.assertEqual(res_cb["status"], "circuit_broken", res_cb)
        self.assertTrue(res_cb["rolled_back"])
        self.assertEqual(calls["exec"], 2)
        self.assertEqual(calls["verify"], 2)
        self.assertEqual(calls["diag"], 1)
        # Snapshot rolled back to baseline and decisions.md written
        self.assertEqual(cb_target.read_text(encoding="utf-8"), "baseline\n")
        dec_text = (proj_cb / ".groundwork" / "decisions.md").read_text(encoding="utf-8")
        self.assertIn("规格模糊", dec_text)
        self.assertIn("[Automation]", dec_text)

        # 4. Supervised mode preserves isolation branch without modifying main
        _write_policy(
            repo,
            {
                "schema": 1,
                "mode": "supervised",
                "green_paths": ["src/**"],
                "red_paths": ["originals/**"],
                "immutable_fingerprints": ["originals/orig.txt"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "auto", "max_files": 5, "max_lines": 50},
            },
        )
        _git(repo, "add", ".groundwork/policy.json")
        _git(repo, "commit", "-m", "switch to supervised")
        main_branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()

        async def mock_agent_sup(prompt, *, schema, role=None, type_name="self", workspace="inherit", model="inherit"):
            if type_name == "self":
                target.write_text("VAL = 3\n", encoding="utf-8")
                return {"status": "DONE", "summary": "VAL=3"}
            return {"verdict": "PASS", "failed_item_ids": [], "evidence_summary": "ok"}

        res_sup = self._run_compiled_flow(
            {"task": "supervised edit", "project_dir": str(repo), "plugin_root": str(ROOT)},
            mock_agent_sup,
        )
        self.assertEqual(res_sup["status"], "supervised_ready", res_sup)
        self.assertNotEqual(res_sup["active_branch"], main_branch)

        # 5. Red intent hands back to human without touching files
        res_red = self._run_compiled_flow(
            {"task": "delete prod", "project_dir": str(proj_cb), "plugin_root": str(ROOT), "intent": "red"},
            mock_agent_pass,
        )
        self.assertEqual(res_red["status"], "handoff_human")

        # 6. Transient network 429 Halt rolls back without counting as business failure
        proj_halt = Path(self._td.name) / "flow-halt-local"
        (proj_halt / "src").mkdir(parents=True)
        (proj_halt / "originals").mkdir(parents=True)
        halt_target = proj_halt / "src" / "doc.md"
        halt_target.write_text("orig\n", encoding="utf-8")
        _write_policy(
            proj_halt,
            {
                "schema": 1,
                "mode": "auto",
                "green_paths": ["src/**"],
                "red_paths": ["originals/**"],
                "verify_commands": ["python3 -B -c \"print('ok')\""],
                "landing": {"driver": "local", "max_files": 5, "max_lines": 50},
            },
        )

        async def mock_agent_429(prompt, *, schema, role=None, type_name="self", workspace="inherit", model="inherit"):
            raise RuntimeError("HTTP 429 rate limit exceeded")

        res_429 = self._run_compiled_flow(
            {"task": "edit doc", "project_dir": str(proj_halt), "plugin_root": str(ROOT)},
            mock_agent_429,
        )
        self.assertEqual(res_429["status"], "halted")
        self.assertEqual(res_429["code"], "halt_transient")
        self.assertFalse((proj_halt / ".groundwork" / "decisions.md").exists())
        self.assertFalse((proj_halt / ".groundwork" / ".lock").exists())

        # 7. Auto Non-Git green-lane end-to-end
        async def mock_agent_local_pass(prompt, *, schema, role=None, type_name="self", workspace="inherit", model="inherit"):
            if type_name == "self":
                halt_target.write_text("updated cleanly\n", encoding="utf-8")
                return {"status": "DONE", "summary": "updated doc.md"}
            return {"verdict": "PASS", "failed_item_ids": [], "evidence_summary": "doc updated"}

        res_local_ok = self._run_compiled_flow(
            {"task": "update doc", "project_dir": str(proj_halt), "plugin_root": str(ROOT)},
            mock_agent_local_pass,
        )
        self.assertEqual(res_local_ok["status"], "landed", res_local_ok)
        self.assertEqual(halt_target.read_text(encoding="utf-8"), "updated cleanly\n")
        self.assertFalse((proj_halt / ".groundwork" / ".lock").exists())


if __name__ == "__main__":
    unittest.main()
