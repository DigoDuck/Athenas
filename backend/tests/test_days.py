"""The person's day (spec 3.3, DECISIONS.md D-083): `organization.days`.

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from activity.models import SessionEvent
from organization.days import day_in_sql, day_of, day_range, day_start
from organization.models import Settings

pytestmark = pytest.mark.django_db


def utc(*parts):
    return datetime(*parts, tzinfo=UTC)


def test_with_nothing_set_the_day_is_the_bahia_calendar_day(owner):
    # Bahia is UTC-3, so its midnight is 03:00 UTC.
    assert day_of(owner, utc(2026, 11, 3, 2, 59)) == date(2026, 11, 2)
    assert day_of(owner, utc(2026, 11, 3, 3, 0)) == date(2026, 11, 3)
    assert day_start(owner, date(2026, 11, 3)) == utc(2026, 11, 3, 3, 0)
    # Reading the day creates no settings row.
    assert not Settings.objects.filter(owner=owner).exists()


def test_the_day_turns_at_the_persons_hour_in_their_time_zone(owner):
    Settings.objects.create(owner=owner, timezone="Asia/Tokyo", day_start_hour=4)

    # Tokyo is UTC+9: 04:00 there is 19:00 UTC of the day before.
    assert day_of(owner, utc(2026, 11, 2, 18, 59)) == date(2026, 11, 2)
    assert day_of(owner, utc(2026, 11, 2, 19, 0)) == date(2026, 11, 3)
    assert day_start(owner, date(2026, 11, 3)) == utc(2026, 11, 2, 19, 0)


@pytest.mark.parametrize(
    ("zone", "hour"),
    [("America/Bahia", 0), ("America/Bahia", 4), ("Asia/Tokyo", 4), ("Europe/Lisbon", 5)],
)
def test_the_database_and_python_agree_on_the_day_of_every_instant(owner, zone, hour):
    Settings.objects.create(owner=owner, timezone=zone, day_start_hour=hour)
    # Every 20 minutes over the two days around a change of clocks in Lisbon (2026-10-25).
    first = utc(2026, 10, 24, 0, 0)
    instants = [first + timedelta(minutes=20 * n) for n in range(3 * 24 * 2)]
    for instant in instants:
        event = SessionEvent.objects.create(owner=owner, kind=SessionEvent.Kind.APP_OPENED)
        SessionEvent.objects.filter(pk=event.pk).update(started_at=instant)

    rows = SessionEvent.objects.annotate(day=day_in_sql(owner, "started_at"))

    for started_at, day in rows.values_list("started_at", "day"):
        assert day == day_of(owner, started_at), started_at
        # A day holds exactly the instants from its start to the start of the next one.
        start, end = day_range(owner, day)
        assert (start, end) == (day_start(owner, day), day_start(owner, day + timedelta(days=1)))
        assert start <= started_at < end


def test_each_person_has_their_own_day(owner, django_user_model):
    other = django_user_model.objects.create(username="outra")
    Settings.objects.create(owner=other, timezone="Asia/Tokyo", day_start_hour=4)
    instant = utc(2026, 11, 2, 20, 0)

    assert day_of(owner, instant) == date(2026, 11, 2)
    assert day_of(other, instant) == date(2026, 11, 3)
