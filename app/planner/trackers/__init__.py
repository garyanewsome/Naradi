"""Trackers: habits (a check-in or a number per day, with streaks) and tallies
(counts per day). One package, one router; each part keeps its own file."""

from fastapi import APIRouter

from app.planner.trackers import amounts, habits, tallies

router = APIRouter()
router.include_router(habits.router)
router.include_router(amounts.router)
router.include_router(tallies.router)


def init_tables(conn) -> None:
    # habit_logs points at habits, so habits first; tallies are independent.
    habits.init_tables(conn)
    tallies.init_tables(conn)
