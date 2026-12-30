"""The plan of when and where, its reminder and the week with slack (spec 4.5.7 to 4.5.9,
DECISIONS.md D-084 and D-085).

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent
from activity.services import open_home, plan_and_week
from django.test import Client
from django.utils import timezone
from organization.models import Settings
from organization.plan import answer_invitation, plan_text, reminder, reminder_ics

pytestmark = pytest.mark.django_db

BAHIA = ZoneInfo("America/Bahia")
MONDAY = date(2026, 11, 2)
PLAN = {"plan_cue": "o café da manhã", "plan_action": "Direito Constitucional"}


def at(day, hour=9):
    return datetime.combine(day, time(hour), tzinfo=BAHIA)


def day(offset):
    """A day of the week of MONDAY; negative goes to the weeks before."""
    return MONDAY + timedelta(days=offset)


def study(owner, *instants):
    """An activity completed at each instant."""
    for instant in instants:
        event = SessionEvent.objects.create(owner=owner, kind=SessionEvent.Kind.OBJECTIVE)
        SessionEvent.objects.filter(pk=event.pk).update(started_at=instant, completed_at=instant)


def configure(owner, **fields):
    return Settings.objects.update_or_create(owner=owner, defaults=fields)[0]


def unfold(text):
    return text.replace("\r\n ", "").split("\r\n")


# The week


def test_the_week_starts_on_the_monday_of_the_persons_day(owner):
    configure(owner, weekly_goal_days=4, day_start_hour=4)
    study(owner, at(day(3)), at(day(4)))

    # 01:00 on the next Monday is still Sunday for who turns the day at 4.
    assert plan_and_week(owner, now=at(day(7), 1))["week"] == {"done": 2, "total": 2}
    assert plan_and_week(owner, now=at(day(7), 5))["week"] is None


def test_a_study_before_the_persons_day_turns_belongs_to_the_week_before(owner):
    configure(owner, weekly_goal_days=4, day_start_hour=4)
    study(owner, at(day(0), 1))

    assert plan_and_week(owner, now=at(day(0), 2))["week"] == {"done": 1, "total": 1}
    assert plan_and_week(owner, now=at(day(0), 9))["week"] is None


def test_a_week_in_progress_says_the_days_done_and_the_goal(owner):
    configure(owner, weekly_goal_days=4)
    study(owner, at(day(-7)), at(day(0)), at(day(0), 20), at(day(2)))

    home = plan_and_week(owner, now=at(day(2), 21))

    assert (home["week"], home["goal"]) == ({"done": 2, "total": 3}, 4)


def test_a_reached_week_keeps_its_goal_until_sunday(owner):
    configure(owner, weekly_goal_days=2)
    study(owner, at(day(0)), at(day(1)))

    home = plan_and_week(owner, now=at(day(6), 23))

    assert (home["week"]["done"], home["goal"]) == (2, 2)


def test_a_goal_out_of_reach_is_not_named_and_the_days_done_stay(owner):
    configure(owner, weekly_goal_days=4)
    study(owner, at(day(1)))

    # On Friday the three days left still make 4; on Saturday two are left, and they do not.
    assert plan_and_week(owner, now=at(day(4)))["goal"] == 4
    late = plan_and_week(owner, now=at(day(5)))
    assert (late["week"], late["goal"]) == ({"done": 1, "total": 1}, None)


def test_the_day_already_studied_is_not_counted_as_a_day_left(owner):
    configure(owner, weekly_goal_days=3)
    study(owner, at(day(5)))

    assert plan_and_week(owner, now=at(day(5), 20))["goal"] is None


def test_a_week_with_no_study_shows_no_number_and_neither_does_no_goal(owner):
    study(owner, at(day(-1)))
    assert plan_and_week(owner, now=at(day(-1), 20))["week"] is None

    configure(owner, weekly_goal_days=4)
    assert plan_and_week(owner, now=at(day(0)))["week"] is None


def test_opening_the_app_is_not_a_day_of_study(owner):
    configure(owner, weekly_goal_days=4)
    open_home(owner)

    home = plan_and_week(owner)
    assert (home["week"], home["invite"]) == (None, None)


# The weekly invitation


def test_the_invitation_comes_once_a_week_until_it_is_answered(owner):
    study(owner, at(day(-1)), at(day(6)))

    assert plan_and_week(owner, now=at(day(0)))["invite"] == "write"
    assert plan_and_week(owner, now=at(day(1)))["invite"] == "write"
    answer_invitation(owner, now=at(day(1)))
    assert plan_and_week(owner, now=at(day(2)))["invite"] is None
    assert plan_and_week(owner, now=at(day(7)))["invite"] == "write"


def test_an_answer_on_monday_morning_holds_the_invitation_for_that_week(owner):
    # Thursday's and Saturday's studies keep the days after them from being a day of return.
    study(owner, at(day(-1)), at(day(3)), at(day(5)))
    answer_invitation(owner, now=at(day(0), 9))

    assert plan_and_week(owner, now=at(day(0), 21))["invite"] is None
    assert plan_and_week(owner, now=at(day(6), 21))["invite"] is None
    assert plan_and_week(owner, now=at(day(7)))["invite"] == "write"


def test_an_answer_late_on_sunday_holds_until_the_persons_monday_begins(owner):
    configure(owner, day_start_hour=4)
    study(owner, at(day(5)))
    answer_invitation(owner, now=at(day(6), 23))

    # 03:00 on Monday is still Sunday for who turns the day at 4.
    assert plan_and_week(owner, now=at(day(7), 3))["invite"] is None
    assert plan_and_week(owner, now=at(day(7), 4))["invite"] == "write"


@pytest.mark.parametrize("fields", [PLAN, {"weekly_goal_days": 4}])
def test_with_a_plan_or_a_goal_the_invitation_is_to_review_it(owner, fields):
    configure(owner, **fields)
    study(owner, at(day(-1)))

    assert plan_and_week(owner, now=at(day(0)))["invite"] == "review"


def test_a_goal_out_of_reach_is_reviewed_without_being_named(owner):
    configure(owner, weekly_goal_days=6)
    study(owner, at(day(-1)))

    # On Wednesday five days are left, and the goal was six.
    home = plan_and_week(owner, now=at(day(2)))

    assert home == {"plan": None, "goal": None, "week": None, "invite": "review"}


def test_there_is_no_invitation_before_the_first_study(owner):
    configure(owner, **PLAN)

    home = plan_and_week(owner, now=at(day(0)))

    assert home["invite"] is None
    assert home["plan"]["sentence"]


def test_there_is_no_invitation_on_a_day_of_return_even_after_its_session(owner):
    study(owner, at(day(-3)))
    # Friday to Tuesday: Saturday, Sunday and Monday are the three full days.
    assert plan_and_week(owner, now=at(day(0)))["invite"] == "write"
    assert plan_and_week(owner, now=at(day(1)))["invite"] is None

    study(owner, at(day(1)))
    home = open_home(owner, now=at(day(1), 20))
    assert home["return_session"] is False
    assert home["plan_week"]["invite"] is None
    assert plan_and_week(owner, now=at(day(2)))["invite"] == "write"


def test_answering_stores_the_time_on_the_server(client, owner):
    before = timezone.now()

    sent = {"plan_answered_at": "2020-01-01T00:00:00Z"}
    response = client.post("/api/plan/answer/", sent, content_type="application/json")

    assert response.status_code == 204
    assert before <= Settings.objects.get(owner=owner).plan_answered_at <= timezone.now()


def test_writing_the_plan_answers_the_invitation_and_another_setting_does_not(client, owner):
    def save(**fields):
        response = client.patch("/api/settings/", fields, content_type="application/json")
        assert response.status_code == 200
        return response.json()["plan_answered_at"]

    assert save(review_cap=30, plan_cue="", plan_answered_at="2020-01-01T00:00:00Z") is None
    assert save(weekly_goal_days=4) is not None


# What Início and the settings carry


def test_a_return_session_carries_none_of_it(owner):
    configure(owner, weekly_goal_days=4, **PLAN)
    study(owner, at(day(-7)))

    home = open_home(owner, now=at(day(0)))

    assert home["return_session"] is True
    assert home["plan_week"] is None


def test_reading_the_plan_and_the_week_creates_no_row(owner):
    plan_and_week(owner)
    reminder(owner)

    assert not Settings.objects.filter(owner=owner).exists()


@pytest.mark.parametrize(
    ("cue", "sentence"),
    [
        ("o café da manhã", "Depois do café da manhã, abro Inglês."),
        ("As aulas", "Depois das aulas, abro Inglês."),
        ("almoçar", "Depois de almoçar, abro Inglês."),
        ("oficina", "Depois de oficina, abro Inglês."),
    ],
)
def test_the_sentence_joins_the_article_of_the_routine(cue, sentence):
    plan = plan_text(Settings(plan_cue=cue, plan_action="Inglês.", plan_fallback="leio no ônibus"))

    assert plan == {"sentence": sentence, "fallback": "Se não der, leio no ônibus."}


@pytest.mark.parametrize(
    ("typed", "said"),
    [
        # The screen already says "Depois de", "Abro" and "Se não der": typed again, they go.
        (("do almoço", "x", ""), "Depois do almoço, abro x."),
        (("Da aula", "x", ""), "Depois da aula, abro x."),
        (("depois do almoço", "abro Inglês", ""), "Depois do almoço, abro Inglês."),
        (("Depois de almoçar", "Abro Inglês", ""), "Depois de almoçar, abro Inglês."),
        (("que eu acordar", "x", ""), "Depois que eu acordar, abro x."),
        (("dar aula", "x", ""), "Depois de dar aula, abro x."),
        # The sentence brings its own comma and full stop, and keeps a mark the person chose.
        (("o almoço.", "Direito", ""), "Depois do almoço, abro Direito."),
        (("o café!", "Inglês,", ""), "Depois do café, abro Inglês."),
        (("o café", "Inglês!", ""), "Depois do café, abro Inglês!"),
        (("o café", "x", "Se não der, leio."), "Depois do café, abro x. Se não der, leio."),
        (("o café", "x", "amanhã…"), "Depois do café, abro x. Se não der, amanhã…"),
        # Typed again with another mark after them, they go the same way.
        (("Depois, do almoço", "Abro: Inglês", ""), "Depois do almoço, abro Inglês."),
        # A plan B that starts with "se" is the person's whole condition, and stays whole.
        (
            ("o café", "x", "Se não der tempo, leio no ônibus"),
            "Depois do café, abro x. Se não der tempo, leio no ônibus.",
        ),
        (("o café", "x", "se não der: leio"), "Depois do café, abro x. Se não der: leio."),
        (
            ("o café", "x", "se chover, leio em casa"),
            "Depois do café, abro x. Se chover, leio em casa.",
        ),
    ],
)
def test_the_sentence_reads_well_however_its_parts_were_typed(typed, said):
    cue, action, fallback = typed

    plan = plan_text(Settings(plan_cue=cue, plan_action=action, plan_fallback=fallback))

    assert " ".join(filter(None, plan.values())) == said


def test_a_part_with_no_words_is_a_gap_in_the_sentence(client):
    assert plan_text(Settings(plan_cue="o café", plan_action=" . ")) is None
    assert plan_text(Settings(plan_cue="Depois de", plan_action="Inglês")) is None
    assert plan_text(Settings(plan_cue="de -", plan_action="Inglês")) is None
    # A plan B that only repeats the screen's words says nothing either.
    for typed in ("Se não der", "se não der…", "Se não der!"):
        plan = plan_text(Settings(plan_cue="o café", plan_action="x", plan_fallback=typed))
        assert plan == {"sentence": "Depois do café, abro x.", "fallback": ""}

    sent = {"plan_cue": "o café", "plan_action": ".", "plan_fallback": "!"}
    response = client.patch("/api/settings/", sent, "application/json")
    assert (response.status_code, list(response.json())) == (400, ["plan_action"])

    # With no word in either part there is no plan, and nothing of it is kept.
    saved = client.patch("/api/settings/", sent | {"plan_cue": "Depois de"}, "application/json")
    assert saved.status_code == 200
    assert [saved.json()[name] for name in sent] == ["", "", ""]


@pytest.mark.parametrize(
    ("sent", "field"),
    [
        ({"plan_cue": "almoçar"}, "plan_action"),
        ({"plan_action": "Inglês"}, "plan_cue"),
        ({"plan_cue": "a" * 121, "plan_action": "Inglês"}, "plan_cue"),
        ({"plan_fallback": "a" * 161}, "plan_fallback"),
        ({"plan_time": "7h"}, "plan_time"),
        ({"weekly_goal_days": 0}, "weekly_goal_days"),
        ({"weekly_goal_days": 8}, "weekly_goal_days"),
    ],
)
def test_the_settings_name_the_field_that_is_wrong(client, sent, field):
    response = client.patch("/api/settings/", sent, content_type="application/json")

    assert response.status_code == 400
    assert list(response.json()) == [field]


def test_empty_strings_clear_the_plan(client, owner):
    configure(owner, plan_time=time(7, 30), **PLAN)
    assert client.get("/api/settings/").json()["plan_time"] == "07:30"

    cleared = {"plan_cue": "", "plan_action": ""}
    assert client.patch("/api/settings/", cleared, "application/json").status_code == 200

    assert plan_and_week(owner)["plan"] is None
    assert client.get("/api/plan/reminder.ics").status_code == 404


# The reminder


def test_the_reminder_is_one_daily_event_at_a_floating_hour(owner):
    plan = {"sentence": "Depois do café, abro Inglês.", "fallback": ""}

    text = reminder_ics(
        plan, time(7, 30), uid="x", first_day=MONDAY, stamp=datetime(2026, 11, 2, 12, tzinfo=UTC)
    )

    assert unfold(text) == [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Athenas//Plano//PT-BR",
        "BEGIN:VEVENT",
        "UID:x",
        "DTSTAMP:20261102T120000Z",
        "DTSTART:20261102T073000",
        "RRULE:FREQ=DAILY",
        "SUMMARY:Depois do café\\, abro Inglês.",
        "TRANSP:TRANSPARENT",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        "DESCRIPTION:Depois do café\\, abro Inglês.",
        "TRIGGER:PT0S",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]


def test_the_persons_words_never_break_the_file(owner):
    configure(
        owner,
        plan_cue="café; pão, leite\r\nBEGIN:VEVENT\nfim\x07",
        plan_action="C:\\aulas" + " revisão ção" * 9,
        plan_fallback="leio, só um pouco",
        plan_time=time(7, 30),
    )

    text = reminder(owner, now=at(MONDAY))

    # Every line ends in CRLF and fits in 75 octets, with no other line break left.
    assert text.endswith("\r\n")
    assert "\n" not in text.replace("\r\n", "") and "\r" not in text.replace("\r\n", "")
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    lines = unfold(text)
    assert lines.count("BEGIN:VEVENT") == 1
    summary = next(line for line in lines if line.startswith("SUMMARY:"))
    assert summary.startswith(
        "SUMMARY:Depois de café\\; pão\\, leite\\nBEGIN:VEVENT\\nfim\\, abro C:\\\\aulas revisão"
    )
    assert summary.endswith("ção.")
    assert "DESCRIPTION:Se não der\\, leio\\, só um pouco." in lines


def test_the_reminder_starts_on_the_persons_day(owner):
    configure(owner, day_start_hour=4, plan_time=time(7, 30), **PLAN)

    # 01:00 on Tuesday is still Monday for who turns the day at 4.
    lines = unfold(reminder(owner, now=at(day(1), 1)))

    assert "DTSTART:20261102T073000" in lines


def test_the_reminder_downloads_as_a_calendar_with_a_uid_that_stays(client, owner):
    configure(owner, plan_time=time(7, 30), **PLAN)
    first = client.get("/api/plan/reminder.ics")
    configure(owner, plan_time=time(8, 0), plan_action="Inglês")
    second = client.get("/api/plan/reminder.ics")

    assert first["Content-Type"] == "text/calendar; charset=utf-8"
    assert first["Content-Disposition"] == 'attachment; filename="athenas-lembrete.ics"'
    uids = [
        [line for line in unfold(r.content.decode()) if line.startswith("UID:")]
        for r in (first, second)
    ]
    assert uids[0] == uids[1] == [f"UID:plano-{owner.pk}@athenas"]


def test_without_an_hour_there_is_no_reminder(client, owner):
    configure(owner, **PLAN)

    response = client.get("/api/plan/reminder.ics")

    assert response.status_code == 404
    assert list(response.json()) == ["detail"]


def test_a_visitor_who_is_not_signed_in_gets_none_of_it():
    visitor = Client()

    assert visitor.post("/api/plan/answer/", {}, "application/json").status_code == 403
    assert visitor.get("/api/plan/reminder.ics").status_code == 403
    assert visitor.get("/api/memory/").status_code == 403


def test_one_persons_plan_week_and_reminder_never_show_for_another(client, owner, admin_user):
    other = admin_user
    configure(owner, weekly_goal_days=1, plan_time=time(7, 30), **PLAN)
    study(owner, timezone.now())
    browser = Client()
    browser.force_login(other)

    home = browser.post("/api/home/", {}, content_type="application/json").json()

    assert home["plan_week"] == {"plan": None, "goal": None, "week": None, "invite": None}
    assert browser.get("/api/plan/reminder.ics").status_code == 404
    settings = browser.get("/api/settings/").json()
    assert (settings["plan_cue"], settings["weekly_goal_days"]) == ("", None)
    # Answering or changing one's own leaves the other person's as it was.
    browser.post("/api/plan/answer/", {}, content_type="application/json")
    assert Settings.objects.get(owner=owner).plan_answered_at is None
    mine = client.post("/api/home/", {}, content_type="application/json").json()["plan_week"]
    assert (mine["week"], mine["invite"]) == ({"done": 1, "total": 1}, "review")
