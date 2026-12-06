"""Turns a due date as the user said it ("friday", "in 3 days", "dec 15") into a
date, in code, so the chat model doesn't have to work out the calendar."""

import re
from datetime import date, timedelta

_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]
_MONTH_WORDS = {name: i + 1 for i, name in enumerate(_MONTHS)} | {name[:3]: i + 1 for i, name in enumerate(_MONTHS)}
_MONTH_WORDS["sept"] = 9


def parse_due(text: str | None, today: date) -> date:
    """Raises ValueError, saying what to ask, when it can't tell. A day that
    has already passed this year means next year's, and only for month-and-day
    dates; anything else in the past is refused."""
    said = " ".join((text or "").replace(",", " ").split()).casefold()
    if not said:
        raise ValueError("no date given")
    if said in ("today", "tonight", "this morning", "this afternoon", "this evening"):
        return today
    if said == "tomorrow":
        return today + timedelta(days=1)
    if said in ("day after tomorrow", "the day after tomorrow"):
        return today + timedelta(days=2)
    if said in ("next week", "in a week", "in 1 week"):
        return today + timedelta(days=7)
    ahead = re.fullmatch(r"in (\d{1,3}) (day|week|month)s?", said)
    if ahead:
        n = int(ahead.group(1))
        if ahead.group(2) == "month":
            return _add_months(today, n)
        return today + timedelta(days=n * (7 if ahead.group(2) == "week" else 1))
    named = re.fullmatch(r"(?:(next|this|on|by) )?(" + "|".join(_WEEKDAYS) + ")", said)
    if named:
        forward = (_WEEKDAYS.index(named.group(2)) - today.weekday()) % 7
        # "next friday", said on a friday, is a week out; plain "friday" said on one is today.
        if forward == 0 and named.group(1) == "next":
            forward = 7
        return today + timedelta(days=forward)
    try:
        return _date_in_future(date.fromisoformat(said), today)
    except ValueError as exc:
        if "past" in str(exc):
            raise
    month_day = re.fullmatch(r"(?:(?:on|by) )?(?:the )?([a-z]+) (\d{1,2})(?:st|nd|rd|th)?(?: (\d{4}))?", said)
    day_month = re.fullmatch(r"(?:(?:on|by) )?(?:the )?(\d{1,2})(?:st|nd|rd|th)? (?:of )?([a-z]+)(?: (\d{4}))?", said)
    found = None
    if month_day and month_day.group(1) in _MONTH_WORDS:
        found = (_MONTH_WORDS[month_day.group(1)], int(month_day.group(2)), month_day.group(3))
    elif day_month and day_month.group(2) in _MONTH_WORDS:
        found = (_MONTH_WORDS[day_month.group(2)], int(day_month.group(1)), day_month.group(3))
    if found:
        month, day, year = found
        try:
            if year:
                return _date_in_future(date(int(year), month, day), today)
            this_year = date(today.year, month, day)
            return this_year if this_year >= today else date(today.year + 1, month, day)
        except ValueError as exc:
            if "past" in str(exc):
                raise
    raise ValueError(f"I can't tell which day \"{text}\" is; ask for a date like {(today + timedelta(days=7)).isoformat()}")


def _date_in_future(day: date, today: date) -> date:
    if day < today:
        raise ValueError(f"{day.isoformat()} is in the past")
    return day


def _add_months(day: date, months: int) -> date:
    index = day.month - 1 + months
    year, month = day.year + index // 12, index % 12 + 1
    last = (date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(day.day, last))
