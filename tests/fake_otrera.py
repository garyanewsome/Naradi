"""Stands in for Otrera: patches app.activities.entries with a list, so tests
that only need some activities don't need the HTTP side."""

from datetime import date
from unittest import mock

from app import activities, otrera_lifts


class FakeOtrera:
    def __init__(self, case):
        self.rows: list[dict] = []
        self.problem: str | None = None
        for patcher in (
            mock.patch.object(activities, "entries", self.entries),
            mock.patch.object(activities, "_names", (0.0, [])),
            # No lifts in Otrera, so only Naradi's own show.
            mock.patch.object(otrera_lifts, "load", lambda: ([], {})),
            mock.patch.object(otrera_lifts, "names", lambda: []),
            mock.patch.object(otrera_lifts, "_cache", (0.0, [], {}, None)),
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
