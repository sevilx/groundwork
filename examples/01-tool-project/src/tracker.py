"""Legacy task hours tracker with two realistic band-aid bugs for Groundwork sandbox 01."""
from __future__ import annotations

from typing import Iterable


def add_entries(existing: dict[str, dict], incoming: Iterable[dict]) -> dict[str, dict]:
    """Merge incoming task entries into existing map.

    BUG 1 (band-aid): Silently overwrites existing IDs without raising or flagging conflict.
    BUG 2 (missing guard): Accepts negative hours without validation.
    """
    result = dict(existing)
    for item in incoming:
        result[item["id"]] = item
    return result


def summarize_by_project(entries: Iterable[dict]) -> dict[str, float]:
    """Sum hours per project.

    BUG 3 (float drift): Uses raw binary float accumulation (0.1 + 0.2 -> 0.30000000000000004).
    """
    totals: dict[str, float] = {}
    for item in entries:
        project = item["project"]
        totals[project] = totals.get(project, 0.0) + float(item["hours"])
    return totals
