"""A person's day (spec 3.3, DECISIONS.md D-083): a calendar day in their time zone that turns at
their hour. Midnight in America/Bahia until they change it. Every product day comes from here; the
day 28 window keeps the Bahia day (D-061)."""

import re
from datetime import UTC, date, datetime, time, timedelta
from functools import cache
from pathlib import Path
from zoneinfo import TZPATH, ZoneInfo, available_timezones

from django.db.models import F
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import Settings


@cache
def _renamed() -> dict:
    """Each zone name that was replaced and the name that replaced it, from the system's links."""
    for folder in TZPATH:
        try:
            text = Path(folder, "tzdata.zi").read_text(encoding="utf-8")
        except OSError:
            continue
        return {old: new for new, old in re.findall(r"^L (\S+) (\S+)$", text, flags=re.MULTILINE)}
    return {}


def current_zone_name(name: str) -> str:
    """The name this system has for a zone. Browsers still report some zones by a name the
    system's list dropped ("Asia/Calcutta" for "Asia/Kolkata"); any other name comes back as it
    is, known or not."""
    return name if name in available_timezones() else _renamed().get(name, name)


def _rule(owner):
    # Never `Settings.load`, which would create the row on a read.
    # shortcut: one query per call, and a screen asks many times; keep the rule for the length of
    # a request when Início gets slow.
    row = Settings.objects.filter(owner=owner).first() or Settings()
    return ZoneInfo(row.timezone), timedelta(hours=row.day_start_hour)


def _start(rule, day):
    zone, turn = rule
    return datetime.combine(day, time.min, tzinfo=zone).astimezone(UTC) + turn


def day_of(owner, instant=None) -> date:
    """The person's day `instant` falls in; today when it is None."""
    zone, turn = _rule(owner)
    return ((instant or timezone.now()) - turn).astimezone(zone).date()


def day_start(owner, day) -> datetime:
    """The instant the person's `day` begins. It ends where the next day begins."""
    return _start(_rule(owner), day)


def day_range(owner, day) -> tuple[datetime, datetime]:
    """Where the person's `day` begins and where the next one does, which is not always 24 hours
    later. For a `__gte` and `__lt` filter."""
    rule = _rule(owner)
    return _start(rule, day), _start(rule, day + timedelta(days=1))


def day_in_sql(owner, field):
    """The person's day of a timestamp column, to annotate, group or filter by."""
    zone, turn = _rule(owner)
    # The hours are taken off the instant, as in `day_of`, so the two never disagree.
    return TruncDate(F(field) - turn if turn else field, tzinfo=zone)
