"""Questions return in the warm-up on set days (DECISIONS.md D-067, D-075), and the measures read
from the same day results (D-076).

Written by the agent; `tests/acceptance/` stays Diogo's. Answers are placed on explicit Bahia days
and read as of an explicit `now`, except where the test goes through the API.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent
from activity.services import in_return_session, open_home, session_state
from content.models import (
    Attempt,
    Flashcard,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
)
from content.questions import (
    bank,
    facets,
    missed_today,
    redo_measures,
    report,
    save_collection,
)
from content.services import create_manual_card, rate_card
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import DatabaseError
from django.utils import timezone
from organization.models import Area, Concept, Subtopic

pytestmark = pytest.mark.django_db

BAHIA = ZoneInfo("America/Bahia")
MONDAY = datetime(2026, 11, 2, 9, 0, tzinfo=BAHIA)
TUESDAY, WEDNESDAY, THURSDAY = (MONDAY + timedelta(days=n) for n in (1, 2, 3))
NOTHING = (0, None)


def day(n):
    """Nine in the morning, `n` days after MONDAY."""
    return MONDAY + timedelta(days=n)


def concept_of(owner):
    area = Area.objects.get_or_create(owner=owner, name="Português")[0]
    return Concept.objects.get_or_create(area=area, name="Crase")[0]


def objective(owner, *answers, status="active", **fields):
    """An objective question and its answers, as (when, correct) or (when, correct, guessed)."""
    question = ObjectiveQuestion.objects.create(
        concept=concept_of(owner),
        format="true_false",
        statement="Há crase.",
        key="C",
        explanation="Porque sim.",
        basis="Gramática, cap. 3",
        difficulty="facil",
        status=status,
        **fields,
    )
    for when, correct, *guessed in answers:
        redo(question, when, correct, guessed=bool(guessed and guessed[0]))
    return question


def practice(owner, *attempts, **fields):
    """An open question and its attempts, as (when, self-assessment)."""
    subtopic = Subtopic.objects.get_or_create(concept=concept_of(owner), name="Regra geral")[0]
    label = f"P{PracticeQuestion.objects.count() + 1}"
    values = {"prompt": "Por quê?", "reference_answer": "Porque sim."} | fields
    question = PracticeQuestion.objects.create(subtopic=subtopic, label=label, **values)
    for when, assessment in attempts:
        redo(question, when, assessment)
    return question


def redo(question, when, result, guessed=False):
    if isinstance(question, ObjectiveQuestion):
        return ObjectiveAnswer.objects.create(
            question=question,
            choice="C" if result else "E",
            correct=result,
            guessed=guessed,
            answered_at=when,
        )
    return Attempt.objects.create(
        subtopic=question.subtopic,
        kind="question",
        question=question,
        text="Minha resposta",
        self_assessment=result,
        created_at=when,
    )


def missed(owner, now):
    """The day's list as ids: objective questions, then open ones."""
    ids, open_questions = missed_today(owner, now=now)
    return ids, [q.pk for q in open_questions]


def return_days(owner, *, until):
    """The days up to `until` on which the list has something, read as if nothing were redone."""
    return [n for n in range(until + 1) if any(missed(owner, day(n)))]


def both(owner, *results):
    """An objective and an open question with the same story, as (day, right)."""
    return (
        objective(owner, *[(day(n), right) for n, right in results]),
        practice(owner, *[(day(n), "right" if right else "wrong") for n, right in results]),
    )


def warmup(owner, now):
    state = session_state(owner, now=now)["warmup"]
    return state["missed"], state["missed_next"]


def test_a_question_missed_on_another_day_returns_and_one_missed_today_waits_for_tomorrow(owner):
    q = objective(owner, (MONDAY, False))
    p = practice(owner, (MONDAY, "wrong"))

    assert missed(owner, MONDAY) == ([], [])
    assert missed(owner, TUESDAY) == ([q.pk], [p.pk])
    # It keeps waiting until it is answered again, and says nothing about how long.
    assert missed(owner, THURSDAY) == ([q.pk], [p.pk])


def test_the_day_that_counts_is_the_bahia_day(owner):
    # 23:30 in Bahia is already the next day in UTC.
    late = MONDAY.replace(hour=23, minute=30)
    q = objective(owner, (late, False))
    p = practice(owner, (late, "wrong"))

    assert missed(owner, late + timedelta(minutes=20)) == ([], [])
    assert missed(owner, late + timedelta(minutes=40)) == ([q.pk], [p.pk])


def test_right_on_its_return_it_comes_back_after_7_days_then_21_then_never(owner):
    q, p = both(owner, (0, False))
    waiting = ([q.pk], [p.pk])
    for returns, following in ((1, 8), (8, 29)):
        assert missed(owner, day(returns)) == waiting
        redo(q, day(returns), True)
        redo(p, day(returns), "right")
        assert missed(owner, day(returns)) == ([], [])
        assert missed(owner, day(following - 1)) == ([], [])
    assert missed(owner, day(29)) == waiting

    redo(q, day(29), True)
    redo(p, day(29), "right")
    assert not any(missed(owner, day(400)))

    # Firm: another right answer brings nothing back.
    redo(q, day(60), True)
    assert not any(missed(owner, day(400)))


@pytest.mark.parametrize(
    "before",
    [
        [(0, False)],
        [(0, False), (1, True)],
        [(0, False), (1, True), (8, True)],
        [(0, False), (1, True), (8, True), (29, True)],
    ],
    ids=["step 1", "step 2", "step 3", "firm"],
)
def test_a_miss_on_any_step_returns_the_next_day(owner, before):
    q, p = both(owner, *before, (40, False))

    assert missed(owner, day(40)) == ([], [])
    assert missed(owner, day(41)) == ([q.pk], [p.pk])
    # Back on step 1: right again, a week.
    redo(q, day(41), True)
    redo(p, day(41), "right")
    assert missed(owner, day(47)) == ([], [])
    assert missed(owner, day(48)) == ([q.pk], [p.pk])


def test_a_first_right_answer_returns_once_21_days_later(owner):
    q, p = both(owner, (0, True))

    assert missed(owner, day(20)) == ([], [])
    assert missed(owner, day(21)) == ([q.pk], [p.pk])
    redo(q, day(21), True)
    redo(p, day(21), "right")
    assert not any(missed(owner, day(400)))


def test_a_right_answer_before_the_return_day_changes_nothing(owner):
    # On step 2 since day 1, back on day 8.
    q, p = both(owner, (0, False), (1, True), (5, True))

    assert missed(owner, day(7)) == ([], [])
    assert missed(owner, day(8)) == ([q.pk], [p.pk])


def test_a_miss_before_the_return_day_returns_the_next_day(owner):
    q, p = both(owner, (0, False), (1, True), (5, False))

    assert missed(owner, day(6)) == ([q.pk], [p.pk])


def test_a_partial_before_the_return_day_counts_a_week_from_it(owner):
    practice(owner, (day(0), "wrong"), (day(1), "right"), (day(5), "partial"))

    assert return_days(owner, until=13) == [12, 13]


def test_the_worst_answer_of_the_day_decides(owner):
    later = MONDAY + timedelta(hours=1)
    ids = [
        objective(owner, (MONDAY, False), (later, True)).pk,
        objective(owner, (MONDAY, True), (later, False)).pk,
        objective(owner, (MONDAY, True), (later, True, True)).pk,
    ]
    open_ids = [
        practice(owner, (MONDAY, "wrong"), (later, "right")).pk,
        practice(owner, (MONDAY, "partial"), (later, "wrong")).pk,
    ]
    assert missed(owner, TUESDAY) == (ids, open_ids)

    # On the return day too: a miss among the right ones keeps it on step 1.
    redo(ObjectiveQuestion.objects.get(pk=ids[0]), TUESDAY, True)
    redo(ObjectiveQuestion.objects.get(pk=ids[0]), TUESDAY + timedelta(hours=1), False)
    assert ids[0] in missed(owner, WEDNESDAY)[0]


def test_a_partial_after_a_right_answer_the_same_day_is_a_partial_day(owner):
    practice(owner, (day(0), "partial"), (day(0) + timedelta(hours=1), "right"))

    assert return_days(owner, until=8) == [7, 8]


def test_a_guessed_answer_returns_even_when_right(owner):
    guessed = objective(owner, (MONDAY, True, True))
    objective(owner, (MONDAY, True))
    objective(owner)

    assert missed(owner, TUESDAY) == ([guessed.pk], [])


def test_reported_discarded_and_archived_questions_stay_out(owner):
    objective(owner, (MONDAY, False), status="reported")
    objective(owner, (MONDAY, False), status="discarded")
    practice(owner, (MONDAY, "wrong"), archived=True)
    practice(owner, (MONDAY, "wrong"), reference_answer="")

    assert return_days(owner, until=30) == []


@pytest.mark.parametrize(
    "before",
    [
        [],
        [(0, "wrong")],
        [(0, "wrong"), (1, "right"), (8, "right")],
        [(0, "wrong"), (1, "right"), (8, "right"), (29, "right")],
    ],
    ids=["first answer", "step 1", "step 3", "firm"],
)
def test_a_partial_returns_after_7_days_from_any_step(owner, before):
    p = practice(owner, *[(day(n), result) for n, result in before], (day(29), "partial"))

    assert missed(owner, day(35)) == ([], [])
    assert missed(owner, day(36)) == ([], [p.pk])
    # Right there, it goes to step 3.
    redo(p, day(36), "right")
    assert missed(owner, day(56)) == ([], [])
    assert missed(owner, day(57)) == ([], [p.pk])


def test_explanations_never_return(owner):
    p = practice(owner)
    Attempt.objects.create(
        subtopic=p.subtopic,
        kind="explanation",
        text="Com minhas palavras",
        self_assessment="wrong",
        created_at=MONDAY,
    )

    assert return_days(owner, until=30) == []


def test_the_order_is_the_step_then_the_return_day_then_objective_first(owner):
    # Created in the opposite order of the list, so ids alone would fail.
    third = both(owner, (-5, True))  # step 3, back on day 16: the earliest day, and still last
    second = both(owner, (13, False), (14, True))  # step 2, back on day 21
    recent = practice(owner, (day(20), "wrong"))  # step 1, back on day 21
    older = practice(owner, (day(18), "wrong"))  # step 1, back on day 19

    ids = [second[0].pk, third[0].pk]
    # The open question of `third` is the sixth: the cap leaves it for another day.
    assert missed(owner, day(21)) == (ids, [older.pk, recent.pk, second[1].pk])
    redo(older, day(21), "right")
    redo(recent, day(21), "right")
    assert missed(owner, day(21)) == (ids, [second[1].pk])


def test_at_most_5_a_day_objective_first_and_the_longest_waiting_first(owner):
    newer = [objective(owner, (TUESDAY, False)) for _ in range(2)]
    older = objective(owner, (MONDAY, False))
    open_newer = practice(owner, (TUESDAY, "wrong"))
    open_older = [practice(owner, (MONDAY, "wrong")) for _ in range(2)]

    ids = [older.pk, *(q.pk for q in newer)]
    # `open_newer` is beyond the cap: it waits, and no number mentions it.
    assert missed(owner, WEDNESDAY) == (ids, [p.pk for p in open_older])
    first_open = open_older[0]
    then = {"kind": "question", "subtopic": first_open.subtopic_id, "question": first_open.pk}
    assert warmup(owner, WEDNESDAY) == (5, {"kind": "objective", "then": then})
    assert open_newer.pk not in missed(owner, WEDNESDAY)[1]


def test_what_was_redone_today_keeps_using_its_slot(owner):
    first, second, third, last = [
        objective(owner, (MONDAY + timedelta(minutes=n), False)) for n in range(4)
    ]
    p, p_beyond = [practice(owner, (MONDAY + timedelta(minutes=n), "wrong")) for n in range(2)]
    # Never missed before, so answering it today takes no slot.
    objective(owner, (TUESDAY, False))
    assert missed(owner, TUESDAY) == ([first.pk, second.pk, third.pk, last.pk], [p.pk])

    redo(first, TUESDAY, True)
    redo(first, TUESDAY, False)
    assert missed(owner, TUESDAY) == ([second.pk, third.pk, last.pk], [p.pk])

    # Contested after being redone: the slot stays used, and nothing takes its place.
    report(first)
    assert missed(owner, TUESDAY) == ([second.pk, third.pk, last.pk], [p.pk])

    redo(p, TUESDAY, "right")
    for q in (second, third, last):
        redo(q, TUESDAY, True)
    assert missed(owner, TUESDAY) == ([], [])
    assert warmup(owner, TUESDAY) == NOTHING
    # What the cap left out is there the next day.
    assert p_beyond.pk in missed(owner, WEDNESDAY)[1]


def test_redoing_what_the_cap_left_out_takes_no_slot(owner):
    listed = [objective(owner, (MONDAY + timedelta(minutes=n), False)) for n in range(5)]
    beyond = [objective(owner, (MONDAY + timedelta(hours=1), False)) for _ in range(5)]
    p = practice(owner, (MONDAY, "wrong"))
    ids = [q.pk for q in listed]
    assert missed(owner, TUESDAY) == (ids, [])

    # Through "Erradas", a simulado or Prática: the day's list is still the one of the morning.
    for q in beyond:
        redo(q, TUESDAY, True)
    redo(p, TUESDAY, "right")
    assert missed(owner, TUESDAY) == (ids, [])
    assert warmup(owner, TUESDAY) == (5, {"kind": "objective", "then": None})


def test_a_return_session_has_only_its_reviews_while_it_has_one(owner):
    objective(owner, (MONDAY, False))
    practice(owner, (MONDAY, "wrong"))
    SessionEvent.objects.create(
        owner=owner, kind="objective", started_at=MONDAY, completed_at=MONDAY
    )
    card = create_manual_card(front="Frente", back="Verso", concept=concept_of(owner))
    rate_card(card, "good", now=MONDAY - timedelta(days=30), enable_fuzzing=False)
    Flashcard.objects.filter(pk=card.pk).update(due=MONDAY)
    friday = MONDAY + timedelta(days=4)

    assert warmup(owner, THURSDAY)[0] == 2
    assert warmup(owner, friday) == NOTHING
    assert open_home(owner, now=friday)["warmup"]["missed"] == 0
    assert not bank(owner, state="refazer", now=friday).exists()

    # With its last review done it is not over (D-026), and holds the questions no more (D-082).
    rate_card(card, "good", now=friday, enable_fuzzing=False)
    assert in_return_session(owner, now=friday)
    assert warmup(owner, friday)[0] == 2
    assert open_home(owner, now=friday)["warmup"]["missed"] == 2
    assert bank(owner, state="refazer", now=friday).count() == 1


def test_another_persons_misses_never_appear(owner):
    other = get_user_model().objects.create_user("bruna")
    q, p = objective(other, (MONDAY, False)), practice(other, (MONDAY, "wrong"))

    assert missed(owner, TUESDAY) == ([], [])
    assert warmup(owner, TUESDAY) == NOTHING
    assert not bank(owner, state="refazer", now=TUESDAY).exists()
    assert missed(other, TUESDAY) == ([q.pk], [p.pk])


def test_the_bank_opens_exactly_the_list_and_other_filters_narrow_it(owner):
    beyond = objective(owner, (MONDAY, False), (TUESDAY, False), board="FGV")
    # Created newest miss first, so the order of the ids is not the order of the list.
    for days in range(5):
        objective(owner, (day(-days), False))

    def ids(**filters):
        return list(bank(owner, now=WEDNESDAY, **filters).values_list("id", flat=True))

    capped = ids(state="refazer")
    assert capped == missed(owner, WEDNESDAY)[0]
    assert len(capped) == 5
    assert capped == sorted(capped, reverse=True)
    # Narrowing never brings in what the cap left out.
    assert beyond.pk not in capped
    assert ids(state="refazer", board="FGV") == []
    assert ids(state="refazer", q="crase") == capped
    assert bank(owner, state="refazer", now=WEDNESDAY).count() == 5
    assert facets(owner)["boards"] == ["FGV"]


def test_the_list_can_be_saved_as_a_caderno_and_opened_by_the_filter(owner, client):
    yesterday = timezone.now() - timedelta(days=1)
    q = objective(owner, (yesterday, False))
    objective(owner, (yesterday, True))

    response = client.get("/api/objective-questions/?state=refazer")
    assert (response.status_code, response.json()["ids"]) == (200, [q.pk])
    caderno = save_collection(owner, name="Refazer", state="refazer")
    assert caderno.items.get().question_id == q.pk
    url = f"/api/objective-questions/?state=refazer&collection={caderno.pk}"
    assert client.get(url).json()["ids"] == [q.pk]


def test_the_session_and_home_carry_the_count_and_the_next_one(owner, client):
    yesterday = timezone.now() - timedelta(days=1)
    q = objective(owner, (yesterday, False))
    p = practice(owner, (yesterday, "wrong"))
    rows = [m.objects.count() for m in (ObjectiveAnswer, Attempt, SessionEvent)]

    warmup = client.get("/api/session/").json()["warmup"]

    # The objective list comes first and names the open question after it, so a screen that
    # passes over the list can still lead there.
    open_next = {"kind": "question", "subtopic": p.subtopic_id, "question": p.pk}
    objective_next = {"kind": "objective", "then": open_next}
    assert warmup == {"reviews": 0, "missed": 2, "missed_next": objective_next}
    assert [m.objects.count() for m in (ObjectiveAnswer, Attempt, SessionEvent)] == rows

    redo(q, timezone.now(), True)
    warmup = {"reviews": 0, "missed": 1, "missed_next": open_next}
    assert client.get("/api/session/").json()["warmup"] == warmup
    home = client.post("/api/home/", content_type="application/json").json()
    # "Revisões de hoje" keeps counting cards only (spec 4.6.4).
    assert (home["warmup"], home["reviews_today"]) == (warmup, 0)

    redo(p, timezone.now(), "right")
    warmup = client.get("/api/session/").json()["warmup"]
    assert (warmup["missed"], warmup["missed_next"]) == NOTHING


def test_the_list_costs_the_same_queries_whatever_the_history(owner, django_assert_num_queries):
    objective(owner, (MONDAY, False))
    practice(owner, (MONDAY, "wrong"))
    # Three read the answers and the open questions, three the person's day (D-083).
    with django_assert_num_queries(6):
        missed_today(owner, now=TUESDAY)

    for n in range(8):
        objective(owner, *[(day(-m), True) for m in range(1, 5)])
        practice(owner, *[(day(-m), "wrong") for m in range(n)])
    with django_assert_num_queries(6):
        missed_today(owner, now=TUESDAY)


# The measures (D-076)


def test_the_measures_count_recovered_misses_and_distinct_right_days(owner):
    objective(owner)  # never answered: in no count
    objective(owner, (day(0), False), (day(1), True), (day(2), False))  # recovered
    objective(owner, (day(0), True), (day(1), False))  # right only before the miss
    # The same day is one day: neither recovered nor a right day.
    objective(owner, (day(0), False), (day(0) + timedelta(hours=1), True))
    objective(owner, (day(0), False), (day(1), True, True))  # a guess is not right
    objective(owner, *[(day(n) + timedelta(hours=h), True) for n in range(4) for h in (0, 1)])
    objective(owner, (day(0), True), (day(0) + timedelta(hours=1), True))
    practice(owner, (day(0), "wrong"), (day(1), "partial"))
    practice(owner, (day(0), "right"), (day(1), "right"))
    for status in ("reported", "discarded"):
        objective(owner, (day(0), False), status=status)
    practice(owner, (day(0), "wrong"), archived=True)

    assert redo_measures(owner, today=day(9).date()) == {
        "objective": {
            "missed": {"recovered": 1, "not_yet": 1, "never_redone": 2},
            "right_days": [2, 3, 0, 1],
        },
        "open": {
            "missed": {"recovered": 0, "not_yet": 1, "never_redone": 0},
            "right_days": [1, 0, 1, 0],
        },
    }
    # Read as of an earlier day, what came later did not exist yet.
    assert redo_measures(owner, today=day(0).date())["objective"]["missed"] == {
        "recovered": 0,
        "not_yet": 0,
        "never_redone": 3,
    }


def test_the_command_prints_one_persons_measures(owner, capsys):
    other = get_user_model().objects.create_user("bruna")
    objective(owner, (day(0), False), (day(1), True))
    practice(other, (day(0), "wrong"))

    call_command("study_measures", "--today", "2026-11-09", "--user", "bruna")
    out = capsys.readouterr().out
    assert out.startswith("Study measures (D-076), read on 2026-11-09.")
    assert "| objective | 0 | 0 | 0 | 0 |" in out
    assert "| open | 1 | 0 | 0 | 1 |" in out
    assert "| open | 1 | 0 | 0 | 0 |" in out

    call_command("study_measures", "--user", owner.username)
    out = capsys.readouterr().out
    assert "| objective | 1 | 1 | 0 | 0 |" in out
    assert "| objective | 0 | 1 | 0 | 0 |" in out
    assert "| open | 0 | 0 | 0 | 0 |" in out

    with pytest.raises(CommandError, match="name one with --user"):
        call_command("study_measures")
    with pytest.raises(CommandError, match="No account named caio"):
        call_command("study_measures", "--user", "caio")


@pytest.mark.django_db(transaction=True)
def test_the_command_cannot_write(monkeypatch):
    def write_instead(owner, *, today):
        Area.objects.create(name="Programação")

    monkeypatch.setattr("activity.management.commands.study_measures.redo_measures", write_instead)
    with pytest.raises(DatabaseError, match="read-only transaction"):
        call_command("study_measures", "--today", str(date(2026, 11, 9)))
    assert not Area.objects.exists()
