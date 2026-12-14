"""Stands in for Otrera: patches app.activities.entries with a list, so tests
that only need some activities don't need the HTTP side."""

from datetime import date
from unittest import mock

from app import activities


class FakeOtrera:
    def __init__(self, case):
        self.rows: list[dict] = []
        self.problem: str | None = None
        for patcher in (
            mock.patch.object(activities, "entries", self.entries),
            mock.patch.object(activities, "_names", (0.0, [])),
        ):
            patcher.start()
            case.addCleanup(patcher.stop)

    def add(self, on, activity="Work walk", distance=None, unit=None, seconds=1200, note=None):
        self.rows.append({
            "id": f"a{len(self.rows)}",
            "activity_date": date.fromisoformat(str(on)),
            "activity": activity,
            "distance": distance,
            "distance_unit": unit or (None if distance is None else "mi"),
            "duration_seconds": seconds,
            "note": note,
        })

    def entries(self, start=None, end=None):
        if self.problem:
            raise activities.Unavailable(self.problem)
        return sorted(
            (dict(r) for r in self.rows
             if (start is None or r["activity_date"] >= start) and (end is None or r["activity_date"] <= end)),
            key=lambda r: r["activity_date"],
        )
