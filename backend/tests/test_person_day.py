"""Everything the product does by day follows the person's day, and the measurement keeps the Bahia
day (spec 3.3, DECISIONS.md D-083). `test_days.py` covers `organization.days` itself.

Written by the agent; `tests/acceptance/` stays Diogo's. Each rule is read for someone in Bahia
whose day turns at 4h and for someone in Tokyo whose day does.
"""

import re
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

import pytest
from activity.models import SessionEvent, SessionRecall
from activity.services import (
    in_return_session,
    measured_days,
    plan_and_week,
    session_closing,
    session_days,
    studied_today,
)
from content.models import (
    Attempt,
    DailyReviewQueue,
    Flashcard,
    Generation,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
    ReviewLog,
)
from content.questions import missed_today, performance
from content.services import (
    create_manual_card,
    generations_left,
    next_review_day,
    rate_card,
    review_queue,
    reviews_today,
)
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from organization.days import day_of
from organization.models import Area, Concept, Settings, Subtopic
from organization.plan import answer_invitation, reminder

pytestmark = pytest.mark.django_db

BACKEND = Path(__file__).resolve().parents[1]
BAHIA = ZoneInfo("America/Bahia")
Kind = SessionEvent.Kind


@pytest.fixture(params=["America/Bahia", "Asia/Tokyo"])
def at(request, owner):
    """`at(3, 1)`: 01:00 on 2026-11-03 on the clock of an owner whose day turns at 4h."""
    Settings.objects.create(owner=owner, timezone=request.param, day_start_hour=4)
    zone = ZoneInfo(request.param)
    return lambda day, hour, minute=0: datetime(2026, 11, day, hour, minute, tzinfo=zone)


@pytest.fixture
def subtopic(owner):
    area = Area.objects.create(owner=owner, name="Programação")
    concept = Concept.objects.create(area=area, name="Orientação a objetos")
    return Subtopic.objects.create(concept=concept, name="Encapsulamento")


def cards(subtopic, count):
    return [create_manual_card(front="F", back="V", subtopic=subtopic) for _ in range(count)]


def due(subtopic, count, *, now):
    """Cards reviewed long before `now` and due by it."""
    made = cards(subtopic, count)
    for card in made:
        rate_card(card, "good", now=now - timedelta(days=60), enable_fuzzing=False)
        rate_card(
            card, "good", now=now - timedelta(days=60) + timedelta(minutes=10), enable_fuzzing=False
        )
    return made


def caps(owner, **values):
    Settings.objects.filter(owner=owner).update(**values)


def finish(owner, when, kind=Kind.NOTEBOOK):
    return SessionEvent.objects.create(
        owner=owner, kind=kind, started_at=when, ended_at=when, completed_at=when
    )


def answer(question, when, correct):
    return ObjectiveAnswer.objects.create(
        question=question, choice="C" if correct else "E", correct=correct, answered_at=when
    )


def objective(subtopic, *answers):
    question = ObjectiveQuestion.objects.create(
        concept=subtopic.concept, format="true_false", statement="Há estado.", key="C"
    )
    for when, correct in answers:
        answer(question, when, correct)
    return question


# The queue (spec 4.6)


def test_10_a_review_at_1h_counts_toward_the_day_before_when_the_day_turns_at_4h(
    owner, subtopic, at
):
    first, *_ = due(subtopic, 5, now=at(3, 1))
    caps(owner, review_cap=2)

    rate_card(first, "good", now=at(3, 1), enable_fuzzing=False)

    # One slot is left until 4h, on both sides of midnight, and the next day has them all.
    assert reviews_today(owner, now=at(3, 3, 59)) == 1
    assert reviews_today(owner, now=at(3, 4)) == 2
    assert reviews_today(owner, now=at(4, 3, 59)) == 2


def test_3_the_review_cap_adds_up_across_midnight(owner, subtopic, at):
    one, two, *_ = due(subtopic, 5, now=at(2, 23))
    caps(owner, review_cap=2)

    rate_card(one, "good", now=at(2, 23), enable_fuzzing=False)
    rate_card(two, "good", now=at(3, 1), enable_fuzzing=False)

    assert reviews_today(owner, now=at(3, 2)) == 0
    assert reviews_today(owner, now=at(3, 4)) == 2


def test_6_the_new_card_cap_counts_the_persons_day(owner, subtopic, at):
    new = cards(subtopic, 5)
    caps(owner, new_card_cap=2)
    for card, when in zip(new, (at(2, 23), at(3, 1)), strict=False):
        rate_card(card, "good", now=when, enable_fuzzing=False)
    # The two learning repeats are out of the way, so only new cards are read.
    Flashcard.objects.filter(reviews__isnull=False).update(due=at(20, 12))

    assert reviews_today(owner, now=at(3, 3, 59)) == 0
    assert reviews_today(owner, now=at(3, 4)) == 2


def test_a_card_is_due_from_the_start_of_the_persons_day(owner, subtopic, at):
    (card,) = due(subtopic, 1, now=at(1, 12))
    Flashcard.objects.filter(pk=card.pk).update(due=at(4, 1))

    # 01:00 on the 4th is still the 3rd, and the closing names that day.
    assert reviews_today(owner, now=at(3, 3, 59)) == 0
    assert next_review_day(owner, now=at(3, 3, 59)) == date(2026, 11, 3)
    assert reviews_today(owner, now=at(3, 4)) == 1


def test_11_a_same_day_repeat_is_of_the_persons_day(owner, subtopic, at):
    (card,) = cards(subtopic, 1)
    caps(owner, review_cap=1)
    rate_card(card, "again", now=at(2, 23, 50), enable_fuzzing=False)

    # Past midnight it is the same day: it comes back and takes no slot.
    assert [c.pk for c in review_queue(owner, now=at(3, 1))] == [card.pk]
    assert reviews_today(owner, now=at(3, 1)) == 0
    # From 4h on it is another day, so the card takes a slot.
    assert reviews_today(owner, now=at(3, 4)) == 1


def test_the_offered_queue_is_stored_under_the_persons_day(owner, subtopic, at):
    cards(subtopic, 1)

    reviews_today(owner, now=at(3, 1))

    assert DailyReviewQueue.objects.get(owner=owner).day == date(2026, 11, 2)


# Days with study and the return session (spec 4.7)


def test_12_and_13_the_return_session_counts_full_days_of_the_person(owner, at):
    # Monday 2026-11-02, past midnight: the full days are Tuesday to Thursday.
    finish(owner, at(3, 1))

    assert in_return_session(owner, now=at(5, 12)) is False
    assert in_return_session(owner, now=at(6, 3, 59)) is False
    assert in_return_session(owner, now=at(6, 4)) is True


def test_14_the_reviews_of_a_return_session_are_counted_in_the_persons_day(owner, subtopic, at):
    made = due(subtopic, 7, now=at(6, 23))
    finish(owner, at(2, 12))
    for card in made[:5]:
        rate_card(card, "good", now=at(7, 1), enable_fuzzing=False)

    # Five reviews past midnight end the return session of the day before.
    assert in_return_session(owner, now=at(7, 2)) is False


def test_another_activity_past_midnight_ends_the_return_session_of_the_day(owner, at):
    finish(owner, at(2, 12))
    assert in_return_session(owner, now=at(7, 2)) is True

    finish(owner, at(7, 1))

    assert in_return_session(owner, now=at(7, 2)) is False


def test_studied_today_lasts_until_the_day_turns(owner, at):
    finish(owner, at(2, 23))

    assert studied_today(owner, now=at(3, 3, 59)) is True
    assert studied_today(owner, now=at(3, 4)) is False


# Questions to redo and the closing (spec 4.5)


def test_a_missed_question_returns_when_the_persons_day_turns(owner, subtopic, at):
    question = objective(subtopic, (at(3, 1), False))
    open_question = PracticeQuestion.objects.create(
        subtopic=subtopic, label="P1", prompt="Por quê?", reference_answer="Porque sim."
    )
    Attempt.objects.create(
        subtopic=subtopic,
        kind="question",
        question=open_question,
        text="Resposta",
        self_assessment="wrong",
        created_at=at(3, 1),
    )

    assert missed_today(owner, now=at(3, 3, 59)) == ([], [])
    assert missed_today(owner, now=at(3, 4)) == ([question.pk], [open_question])


def test_the_closing_names_the_day_of_return_and_whether_it_is_tomorrow(owner, subtopic, at):
    objective(subtopic, (at(3, 1), False))
    SessionRecall.objects.create(owner=owner, text="Ficou.", created_at=at(2, 23))

    late = session_closing(owner, now=at(3, 2))
    # At 02:00 on the 3rd the person is still on the 2nd, so the 3rd is tomorrow.
    assert (late["return_day"], late["return_tomorrow"]) == (date(2026, 11, 3), True)
    assert late["recalled_today"] is True
    assert session_closing(owner, now=at(3, 5))["recalled_today"] is False


def test_a_later_day_of_return_is_not_tomorrow_and_no_day_is_not_either(owner, subtopic, at):
    assert session_closing(owner, now=at(3, 2))["return_tomorrow"] is False
    objective(subtopic, (at(3, 1), True))

    closing = session_closing(owner, now=at(3, 2))

    assert (closing["return_day"], closing["return_tomorrow"]) == (date(2026, 11, 23), False)


# Desempenho and the runs of the day


def test_desempenho_counts_the_last_7_days_of_the_person(owner, subtopic, at):
    # Read on the 10th: the 7 days go from the 4th at 4h to the 11th at 4h.
    question = objective(subtopic, (at(4, 3, 59), True), (at(4, 4), True), (at(11, 3), True))
    # Past midnight it is the same day, so only its first answer counts.
    answer(question, at(5, 1), False)

    (area,) = performance(owner, now=at(11, 3, 30))["disciplines"]

    assert area["last_7"]["answered"] == 2
    assert area["last_30"]["answered"] == 3


def test_the_generation_quota_resets_when_the_persons_day_turns(owner, at):
    run = Generation.objects.create(owner=owner, request="x", status="done", output_tokens=9)
    Generation.objects.filter(pk=run.pk).update(created_at=at(2, 23))

    assert generations_left(owner, now=at(3, 3, 59)) == 2
    assert generations_left(owner, now=at(3, 4)) == 3


# The plan, the week and the measures (D-076, D-084, D-085)


def test_the_reminder_starts_on_the_persons_day(owner, at):
    Settings.objects.filter(owner=owner).update(
        plan_cue="o café", plan_action="Inglês", plan_time=time(7, 30)
    )

    assert "DTSTART:20261102T073000" in reminder(owner, now=at(3, 3)).split("\r\n")
    assert "DTSTART:20261103T073000" in reminder(owner, now=at(3, 9)).split("\r\n")


def test_an_answer_on_the_persons_monday_holds_the_invitation_for_their_week(owner, at):
    # Wednesday's study keeps Friday from being a day of return, and Sunday's the next Monday.
    for day in (1, 4, 8):
        finish(owner, at(day, 12))
    answer_invitation(owner, now=at(2, 8))

    assert plan_and_week(owner, now=at(2, 20))["invite"] is None
    assert plan_and_week(owner, now=at(6, 12))["invite"] is None
    assert plan_and_week(owner, now=at(9, 12))["invite"] == "write"


def test_the_measures_are_read_on_the_persons_today_by_default(
    owner, subtopic, at, monkeypatch, capsys
):
    objective(subtopic, (at(4, 4, 30), True))
    monkeypatch.setattr(timezone, "now", lambda: at(4, 5))

    call_command("study_measures", "--user", owner.username)

    out = capsys.readouterr().out
    assert out.startswith("Study measures (D-076), read on 2026-11-04.")
    assert "| objective | 0 | 1 | 0 | 0 |" in out


# The measurement keeps the Bahia day (spec 4.11)


@pytest.mark.parametrize("tester", [False, True])
def test_day28_prints_the_same_whatever_the_persons_day_is(owner, subtopic, tester, capsys):
    owner.is_superuser = not tester
    owner.save()
    for day, hour in ((17, 1), (17, 23), (18, 1), (20, 1), (26, 12)):
        when = datetime(2026, 10, day, hour, tzinfo=BAHIA)
        SessionEvent.objects.create(owner=owner, kind=Kind.APP_OPENED, started_at=when)
        finish(owner, when + timedelta(minutes=1))
    # Two cards rated at both ends of the Bahia day of a queue, 15 days after their concept was
    # completed late in the evening: a review read on another day, or the completion on the next
    # one, would lose them.
    DailyReviewQueue.objects.create(owner=owner, day=date(2026, 10, 18), offered=2)
    Subtopic.objects.filter(pk=subtopic.pk).update(
        study_status="completed", completed_at=datetime(2026, 10, 3, 23, 30, tzinfo=BAHIA)
    )
    for card, (hour, rating) in zip(cards(subtopic, 2), ((0, "good"), (23, "hard")), strict=True):
        ReviewLog.objects.create(
            flashcard=card,
            rating=rating,
            reviewed_at=datetime(2026, 10, 18, hour, 30, tzinfo=BAHIA),
        )

    def printed():
        call_command("day28", "--today", "2026-10-28", "--user", owner.username)
        return capsys.readouterr().out

    before = printed()
    assert "| 1 | 2026-10-17 to 2026-10-23 | 3 | 10-17, 10-18, 10-20 | met |" in before
    assert "- Reviews done: 2 of 2 cards in the day's queue (100%); days with a queue: 1." in before
    assert "earlier: 2 of 2 recalled (100%); again 0, hard 1, good 1." in before
    for zone, hour in (("America/Bahia", 4), ("Asia/Tokyo", 4), ("Pacific/Honolulu", 6)):
        Settings.objects.update_or_create(
            owner=owner, defaults={"timezone": zone, "day_start_hour": hour}
        )
        assert printed() == before


def test_the_measured_days_part_from_the_days_studied_of_who_studies_at_1h(owner):
    Settings.objects.create(owner=owner, day_start_hour=4)
    finish(owner, datetime(2026, 11, 3, 1, tzinfo=BAHIA))

    assert session_days(owner) == {date(2026, 11, 2)}
    assert measured_days(owner) == {date(2026, 11, 3)}


# The setting


def patch(client, **data):
    return client.patch("/api/settings/", data, content_type="application/json")


def test_the_settings_take_a_zone_and_an_hour(client, owner):
    assert client.get("/api/settings/").json()["timezone"] == "America/Bahia"

    response = patch(client, timezone="Asia/Tokyo", day_start_hour=6)

    assert response.status_code == 200
    assert (response.json()["timezone"], response.json()["day_start_hour"]) == ("Asia/Tokyo", 6)
    # The export carries the date of the person's day in its name.
    day = (timezone.now() - timedelta(hours=6)).astimezone(ZoneInfo("Asia/Tokyo"))
    name = client.get("/api/my-data/")["Content-Disposition"]
    assert name.endswith(f'-{day:%Y%m%d}.json"')


def test_a_zone_under_a_name_the_system_dropped_is_kept_under_the_one_that_replaced_it(
    client, owner, monkeypatch
):
    # Browsers still say "Asia/Calcutta", and the backend image's list has only "Asia/Kolkata".
    known = available_timezones() - {"Asia/Calcutta"}
    monkeypatch.setattr("organization.days.available_timezones", lambda: known)
    monkeypatch.setattr("organization.serializers.available_timezones", lambda: known)

    response = patch(client, timezone="Asia/Calcutta")

    assert (response.status_code, response.json()["timezone"]) == (200, "Asia/Kolkata")
    # 20:00 UTC is 01:30 of the next day in India.
    assert day_of(owner, datetime(2026, 11, 3, 20, tzinfo=UTC)) == date(2026, 11, 4)
    # A name the system has stays as it came, also when it is a link to another zone.
    for zone in ("Europe/Oslo", "UTC"):
        assert patch(client, timezone=zone).json()["timezone"] == zone


# PostgreSQL alone has "posixrules" and takes any case; a path or an empty name is no zone at all.
# "CET" and "EET" are in one system's list and not in another's: a device says "Area/City" or UTC.
@pytest.mark.parametrize(
    "zone",
    ["Marte/Cratera", "posixrules", "asia/tokyo", "../etc", "", None, "CET", "EET", "+00:00"],
)
def test_a_zone_the_app_or_the_database_does_not_know_is_refused(client, owner, zone):
    response = patch(client, timezone=zone, day_start_hour=3)

    assert response.status_code == 400
    assert list(response.json()) == ["timezone"]
    saved = Settings.load(owner)
    assert (saved.timezone, saved.day_start_hour) == ("America/Bahia", 0)


def test_a_zone_only_python_knows_is_refused(client, monkeypatch):
    monkeypatch.setattr("organization.serializers.available_timezones", lambda: {"Marte/Cratera"})
    assert "timezone" in patch(client, timezone="Marte/Cratera").json()


@pytest.mark.parametrize("hour", [7, -1, "", None])
def test_an_hour_past_6_is_refused(client, owner, hour):
    response = patch(client, day_start_hour=hour)

    assert response.status_code == 400
    assert list(response.json()) == ["day_start_hour"]
    assert Settings.load(owner).day_start_hour == 0


def test_one_persons_setting_never_changes_anothers_day(client, owner):
    bruna = get_user_model().objects.create_user("bruna")
    when = datetime(2026, 11, 3, 1, tzinfo=BAHIA)
    finish(owner, when)
    finish(bruna, when)
    hers = Client()
    hers.force_login(bruna)

    assert patch(hers, day_start_hour=4).status_code == 200

    assert session_days(owner) == {date(2026, 11, 3)}
    assert session_days(bruna) == {date(2026, 11, 2)}
    assert client.get("/api/settings/").json()["day_start_hour"] == 0
    assert not Settings.objects.filter(owner=owner).exclude(day_start_hour=0).exists()


# The guard

DAY_BY_HAND = re.compile(
    r"\b(localdate|localtime|make_aware|TruncDate|TruncDay|Trunc)\(|\w__date(?![a-z])"
    r"|\.date\(\)|\bdate\.today\("
)


def test_no_code_reads_a_day_without_organization_days():
    """A line about the measurement, the one exception, says so with a "Bahia day" comment."""
    loose = [
        f"{path.relative_to(BACKEND)}:{number}: {line.strip()}"
        for app in ("activity", "content", "organization")
        for path in sorted((BACKEND / app).rglob("*.py"))
        if "migrations" not in path.parts and path != BACKEND / "organization" / "days.py"
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if DAY_BY_HAND.search(line) and not line.endswith("# Bahia day")
    ]
    assert loose == []
