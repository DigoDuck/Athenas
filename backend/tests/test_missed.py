"""What was missed on another day returns in the warm-up (DECISIONS.md D-067).

Written by the agent; `tests/acceptance/` stays Diogo's. Answers are placed on explicit Bahia days
and read as of an explicit `now`, except where the test goes through the API.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent
from activity.services import open_home, session_state
from content.models import Attempt, ObjectiveAnswer, ObjectiveQuestion, PracticeQuestion
from content.questions import bank, facets, missed_today, report, save_collection
from django.contrib.auth import get_user_model
from django.utils import timezone
from organization.models import Area, Concept, Subtopic

pytestmark = pytest.mark.django_db

BAHIA = ZoneInfo("America/Bahia")
MONDAY = datetime(2026, 11, 2, 9, 0, tzinfo=BAHIA)
TUESDAY, WEDNESDAY, THURSDAY = (MONDAY + timedelta(days=n) for n in (1, 2, 3))
NOTHING = (0, None)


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


def test_answered_right_it_leaves_and_missed_again_it_returns_the_next_day(owner):
    recovered, again = objective(owner, (MONDAY, False)), objective(owner, (MONDAY, False))
    p_recovered, p_again = practice(owner, (MONDAY, "wrong")), practice(owner, (MONDAY, "wrong"))

    redo(recovered, TUESDAY, True)
    redo(again, TUESDAY, False)
    redo(p_recovered, TUESDAY, "right")
    redo(p_again, TUESDAY, "wrong")

    assert missed(owner, TUESDAY + timedelta(hours=1)) == ([], [])
    assert missed(owner, WEDNESDAY) == ([again.pk], [p_again.pk])


def test_only_the_latest_answer_decides(owner):
    objective(owner, (MONDAY, False), (MONDAY + timedelta(hours=1), True))
    q = objective(owner, (MONDAY, True), (MONDAY + timedelta(hours=1), False))
    # Two answers at the same instant: the one saved last.
    tied = objective(owner, (MONDAY, True), (MONDAY, False))

    assert missed(owner, TUESDAY) == ([tied.pk, q.pk], [])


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

    assert missed(owner, TUESDAY) == ([], [])


def test_partial_answers_and_explanations_do_not_return(owner):
    p = practice(owner, (MONDAY, "partial"), (MONDAY, "partial"))
    practice(owner, (MONDAY, "right"))
    Attempt.objects.create(
        subtopic=p.subtopic,
        kind="explanation",
        text="Com minhas palavras",
        self_assessment="wrong",
        created_at=MONDAY,
    )

    assert missed(owner, TUESDAY) == ([], [])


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


def test_a_return_session_has_only_its_reviews(owner):
    objective(owner, (MONDAY, False))
    practice(owner, (MONDAY, "wrong"))
    SessionEvent.objects.create(
        owner=owner, kind="objective", started_at=MONDAY, completed_at=MONDAY
    )
    friday = MONDAY + timedelta(days=4)

    assert warmup(owner, THURSDAY)[0] == 2
    assert warmup(owner, friday) == NOTHING
    assert open_home(owner, now=friday)["warmup"]["missed"] == 0
    assert not bank(owner, state="refazer", now=friday).exists()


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
    for minutes in reversed(range(5)):
        objective(owner, (MONDAY + timedelta(minutes=minutes), False))

    def ids(**filters):
        return list(bank(owner, now=WEDNESDAY, **filters).values_list("id", flat=True))

    capped = ids(state="refazer")
    assert capped == missed(owner, WEDNESDAY)[0]
    assert len(capped) == 5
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


def test_the_list_costs_two_queries_whatever_the_history(owner, django_assert_num_queries):
    for n in range(8):
        objective(owner, *[(MONDAY + timedelta(minutes=n * m), False) for m in range(4)])
        practice(owner, (MONDAY, "wrong"))

    with django_assert_num_queries(2):
        missed_today(owner, now=TUESDAY)
