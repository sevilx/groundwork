"""Overly loose legacy tests that pass despite real bugs."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import tracker


class TestLegacyTracker(unittest.TestCase):
    def test_basic_summary(self) -> None:
        rows = [
            {"id": "T1", "project": "alpha", "hours": 1.0},
            {"id": "T2", "project": "alpha", "hours": 2.0},
        ]
        self.assertEqual(tracker.summarize_by_project(rows)["alpha"], 3.0)


if __name__ == "__main__":
    unittest.main()
