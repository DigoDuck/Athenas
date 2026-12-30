"""The profile page: days of study and a level per theme (spec 4.13, DECISIONS.md D-088).

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent
from activity.profile import SUMMED, mastered, profile, theme_level
from activity.services import (
    choose_in_exam,
    complete_activity,
    finish_exam,
    record_objective_answer,
    record_review,
    start_activity,
)
from content import questions
from content.models import (
    Attempt,
    Flashcard,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
    ReviewLog,
)
from content.services import create_manual_card
from django.contrib.auth import get_user_model
from django.utils import timezone
from organization.models import Area, Concept, Settings, Step, Subtopic, Track

pytestmark = pytest.mark.django_db

BAHIA = ZoneInfo("America/Bahia")
NOW = datetime(2026, 12, 30, 10, 0, tzinfo=BAHIA)  # a Wednesday


def ago(days, hour=10):
    return NOW.replace(hour=hour) - timedelta(days=days)


def concept(name="Funções", area="Programação", **owner):
    return Concept.objects.create(area=Area.objects.get_or_create(name=area, **owner)[0], name=name)


def theme(name, *concepts, **owner):
    track = Track.objects.create(name=name, **owner)
    for order, row in enumerate(concepts):
        Step.objects.create(track=track, concept=row, order=order)
    return track


def parts(subject, done, todo=0):
    return [
        Subtopic.objects.create(
            concept=subject,
            name=f"Parte {n}",
            order=n,
            study_status="completed" if n < done else "not_started",
        )
        for n in range(done + todo)
    ]


def objective(concept, *results, status="active"):
    """One question; each result is (days ago, right) or (days ago, right, hour)."""
    question = ObjectiveQuestion.objects.create(
        concept=concept, format="true_false", statement="Item.", key="C", status=status
    )
    for days, right, *hour in results:
        ObjectiveAnswer.objects.create(
            question=question, choice="C", correct=right, answered_at=ago(days, *hour)
        )
    return question


def only(owner):
    """The one assunto in no theme."""
    (row,) = profile(owner, now=NOW)["loose"]
    return row


def themes(owner):
    return {row["name"]: row for row in profile(owner, now=NOW)["themes"]}


def counts(row):
    return row["answered"], row["right"], row["twice"], row["firm"]


def needs(theme):
    return {need["key"]: need for need in theme["next"]["needs"]}


# The rule, on facts made by hand


def assunto(pk=1, **facts):
    """An assunto that meets everything, unless told otherwise."""
    row = {
        "id": pk,
        "subtopics": 3,
        "subtopics_done": 3,
        "seconds": 3600,
        "answered": 10,
        "right": 8,
        "twice": 3,
        "firm": 5,
        "material": 10,
        "material_answered": 8,
    } | facts
    return row | {"mastered": mastered(row)}


def facts_of(*assuntos, passed=True, ready=True):
    row = {key: sum(c[key] for c in assuntos) for key in SUMMED}
    return row | {"concepts": list(assuntos), "proof": {"passed": passed, "ready": ready}}


def level_of(*assuntos, **proof):
    return theme_level(facts_of(*assuntos, **proof))[0]


def test_a_theme_that_meets_every_ask_is_expert_and_has_nothing_next():
    assert theme_level(facts_of(assunto(1), assunto(2))) == ("expert", None)


@pytest.mark.parametrize(
    "lacking, expected",
    [
        ({"firm": 4}, "advanced"),  # one assunto not mastered: too few firm items
        ({"right": 7, "answered": 10}, "intermediate"),  # 15 of 20 right in the theme: under 80%
        ({"twice": 2}, "intermediate"),  # nothing recalled on a second day in one assunto
        ({"material_answered": 1}, "intermediate"),  # 9 of 20 of the material: under half
        ({"material": 40, "material_answered": 4}, "basic"),  # 12 of 50: under a quarter
        ({"right": 4, "answered": 10}, "basic"),  # 12 of 20 right: 60%
        ({"right": 0, "answered": 10}, "beginner"),  # 8 of 20 right: under half
        ({"seconds": -1}, "intermediate"),  # 59 min 59 s: the 6 subtopics of "advanced" ask 60
        ({"seconds": -1801}, "basic"),  # 29 min 59 s: the 3 of "intermediate" ask 30
    ],
)
def test_one_ask_not_met_holds_the_theme_at_the_level_below(lacking, expected):
    assert level_of(assunto(1), assunto(2, **lacking)) == expected


def test_progress_asks_a_share_of_the_theme_and_never_fewer_than_a_set_number():
    def at(done):
        rows = [
            assunto(n, subtopics=4, subtopics_done=min(4, max(0, done - 4 * n))) for n in range(3)
        ]
        return level_of(*rows)

    # 12 subtopics: a quarter is 3, half is 6, two thirds is 8 with one done in every assunto.
    assert [at(done) for done in (2, 3, 5, 6, 8, 9, 11)] == [
        "beginner",
        "basic",
        "basic",
        "intermediate",
        "intermediate",
        "advanced",
        "advanced",
    ]
    assert at(12) == "expert"


def test_a_theme_too_small_for_a_level_says_the_material_is_what_lacks():
    level, following = theme_level(facts_of(assunto(1, subtopics=2, subtopics_done=2)))
    progress = following["needs"][0]
    assert (level, following["level"]) == ("basic", "intermediate")
    assert (progress["have"], progress["need"], progress["blocked"]) == (2, 3, True)


def test_expert_is_blocked_by_an_assunto_without_depth_or_a_proof_that_cannot_be_sat():
    shallow = assunto(2, subtopics=2, subtopics_done=2)
    theme = facts_of(assunto(1, subtopics=4, subtopics_done=4), shallow, passed=False, ready=False)
    level, following = theme_level(theme)
    asks = {need["key"]: need for need in following["needs"]}
    assert (level, following["level"]) == ("advanced", "expert")
    assert (asks["depth"]["have"], asks["depth"]["need"], asks["depth"]["blocked"]) == (1, 2, True)
    assert asks["mastered"]["have"] == 1 and "blocked" not in asks["mastered"]
    assert asks["proof"]["blocked"] is True
    # With the questions there, the proof is the person's to sit.
    ready = theme_level(facts_of(assunto(1), assunto(2), passed=False))[1]["needs"]
    assert [need["blocked"] for need in ready if need["key"] == "proof"] == [False]


def test_a_theme_with_no_card_or_open_question_is_not_asked_to_cover_them():
    bare = assunto(1, material=0, material_answered=0, twice=0)
    assert level_of(bare) == "intermediate"
    assert "coverage" not in {need["key"] for need in theme_level(facts_of(bare))[1]["needs"]}


def test_an_assunto_still_being_prepared_stays_out_of_every_ask():
    planned = assunto(2, subtopics=0, subtopics_done=0, answered=0, right=0, twice=0, firm=0)
    assert level_of(assunto(1, subtopics=6, subtopics_done=6), planned) == "expert"


@pytest.mark.parametrize(
    "lacking",
    [
        {"subtopics": 2, "subtopics_done": 2},
        {"subtopics": 4},
        {"answered": 9, "right": 9},
        {"right": 7},
        {"material_answered": 7},
        {"firm": 4},
    ],
)
def test_mastery_of_an_assunto_asks_depth_all_completed_and_answers_that_held(lacking):
    assert assunto()["mastered"] is True
    assert assunto(**lacking)["mastered"] is False


# The facts, read from the history


def test_a_theme_gathers_its_assuntos_and_an_assunto_in_no_theme_has_facts_and_no_level(owner):
    first, second, outside = concept("Laços"), concept("Funções"), concept("Verbos", "Inglês")
    theme("Lógica", first, second)
    parts(first, done=2, todo=1)
    parts(second, done=0, todo=2)
    objective(first, (1, True))
    objective(outside, (1, False))
    data = profile(owner, now=NOW)
    (row,) = data["themes"]
    assert (row["name"], row["level"]) == ("Lógica", "beginner")
    assert [c["name"] for c in row["concepts"]] == ["Laços", "Funções"]
    assert (row["subtopics_done"], row["subtopics"], row["answered"], row["right"]) == (2, 5, 1, 1)
    assert needs(row)["progress"]["need"] == 2  # a quarter of 5, rounded up
    assert [(c["name"], "level" in c) for c in data["loose"]] == [("Verbos", False)]


def test_an_assunto_in_two_themes_counts_in_both_and_a_theme_not_begun_has_no_row(owner):
    shared, other = concept("Laços"), concept("Funções")
    theme("Lógica", shared)
    theme("Python", shared, other)
    theme("Sem estudo", concept("Classes"))
    parts(shared, done=1)
    assert {name: row["subtopics_done"] for name, row in themes(owner).items()} == {
        "Lógica": 1,
        "Python": 1,
    }


def test_the_last_day_decides_whether_an_item_is_right_and_a_miss_lowers_it(owner):
    subject = concept()
    for _ in range(4):
        objective(subject, (9, False), (2, True))
    objective(subject, (9, True), (2, False))
    assert counts(only(owner)) == (5, 4, 0, 0)


def test_a_day_counts_by_its_worst_answer_as_on_the_memory_panel(owner):
    subject = concept()
    objective(subject, (1, False, 9), (1, True, 11))
    # 23:30 in Bahia is the next day in UTC, and still the same day here.
    objective(subject, (1, True, 9), (1, False, 23))
    assert counts(only(owner)) == (2, 0, 0, 0)


def test_an_item_is_recalled_after_two_days_right_and_firm_after_three(owner):
    subject = concept()
    objective(subject, (9, True), (5, True), (1, True))
    objective(subject, (9, True), (5, True), (5, True, 12))
    objective(subject, (9, True), (5, True), (3, True), (1, False))
    assert counts(only(owner)) == (3, 2, 3, 2)


def test_open_questions_and_cards_count_and_are_the_material_a_theme_asks_to_cover(owner):
    subject = concept()
    subtopic = Subtopic.objects.create(concept=subject, name="Parâmetros", level="especialista")
    for n, result in enumerate(["right", "partial", "wrong", None]):
        question = PracticeQuestion.objects.create(
            subtopic=subtopic, label=f"P{n}", prompt="?", reference_answer="R"
        )
        if result:
            Attempt.objects.create(
                subtopic=subtopic, kind="question", question=question, self_assessment=result
            )
    # "Explicar com minhas palavras" repeats no item, so it has nothing to compare with.
    Attempt.objects.create(subtopic=subtopic, kind="explanation", self_assessment="right")
    on_subtopic = {"subtopic": subtopic, "label": "C1"}
    on_concept = {"concept": subject, "origin": "manual"}
    for place, rating in [(on_subtopic, "hard"), (on_concept, "again")]:
        card = Flashcard.objects.create(state="active", front="F", back="V", **place)
        ReviewLog.objects.create(flashcard=card, rating=rating)
    Flashcard.objects.create(state="pending", front="F", back="V", subtopic=subtopic, label="C2")
    objective(subject, (1, True))
    row = only(owner)
    # Right: the open question rated right, the card recalled with effort, the objective one.
    assert counts(row) == (6, 3, 0, 0)
    # Four open questions and two active cards; the objective bank has no fixed size.
    assert (row["material_answered"], row["material"]) == (5, 6)


def test_a_card_counts_by_the_first_rating_of_each_day(owner):
    subject = concept()

    def card(*ratings):
        row = Flashcard.objects.create(
            state="active", front="F", back="V", concept=subject, origin="manual"
        )
        for days, hour, rating in ratings:
            ReviewLog.objects.create(flashcard=row, rating=rating, reviewed_at=ago(days, hour))

    # Missed and then repeated on one day: the repeat came right after the answer was shown.
    card((1, 9, "again"), (1, 10, "good"))
    card((9, 9, "good"), (9, 10, "again"), (5, 9, "hard"))
    card((9, 9, "good"), (5, 9, "good"), (1, 9, "easy"))
    assert counts(only(owner)) == (3, 2, 2, 1)


def test_what_is_no_longer_offered_leaves_the_count(owner):
    subject = concept()
    subtopic = Subtopic.objects.create(concept=subject, name="Parâmetros")
    objective(subject, (1, True), status="reported")
    archived = PracticeQuestion.objects.create(
        subtopic=subtopic, label="P1", prompt="?", reference_answer="R", archived=True
    )
    Attempt.objects.create(
        subtopic=subtopic, kind="question", question=archived, self_assessment="right"
    )
    card = Flashcard.objects.create(subtopic=subtopic, label="C1", state="suspended")
    ReviewLog.objects.create(flashcard=card, rating="good")
    assert profile(owner, now=NOW)["loose"] == []


def test_assuntos_in_no_theme_come_by_area_and_name(owner):
    for name, area in [("Verbos", "inglês"), ("Laços", "Programação"), ("Artigos", "inglês")]:
        objective(concept(name, area), (1, True))
    rows = profile(owner, now=NOW)["loose"]
    assert [row["name"] for row in rows] == ["Artigos", "Verbos", "Laços"]


# Study time


def test_study_time_is_the_time_between_marks_in_a_row_and_a_long_silence_is_not_study(owner):
    subject = concept()
    (subtopic,) = parts(subject, done=0, todo=1)
    start = ago(1)

    def reading(after, minutes=None, **subject):
        began = start + timedelta(minutes=after)
        ended = began + timedelta(minutes=minutes) if minutes is not None else None
        SessionEvent.objects.create(
            kind="reading", block_order=0, started_at=began, completed_at=ended, **subject
        )

    reading(0, 4, subtopic=subtopic)  # 4 min
    reading(5, 3, subtopic=subtopic)  # 1 min to reach it and 3 min in it
    reading(60, 20, subtopic=subtopic)  # after a silence, and itself longer than one: nothing
    reading(200, subtopic=subtopic)  # left open: a mark with nothing near it
    assert only(owner)["seconds"] == 8 * 60


def test_an_objective_answer_and_a_card_review_give_their_time_to_their_assunto(owner):
    subject, other = concept("Laços"), concept("Funções")
    question = objective(subject)
    card = create_manual_card(front="F", back="V", concept=other)

    def began(kind, minutes):
        event = start_activity(kind, owner=owner)
        SessionEvent.objects.filter(pk=event.pk).update(
            started_at=timezone.now() - timedelta(minutes=minutes)
        )
        return event

    review = began("review_session", 12)
    answer = began("objective", 10)
    # Completed with no answer: it names nothing, so it leaves no mark and no time.
    complete_activity(began("objective", 14))
    record_objective_answer(answer, question=question, choice="C")
    record_review(review, flashcard=card, rating="good")
    seconds = {row["name"]: row["seconds"] for row in profile(owner, now=NOW)["loose"]}
    # Marks in order: the review began (12 min ago), the question began (10 min ago), then the
    # answer and the rating, now. Each stretch goes to the assunto of the mark that ends it.
    assert seconds["Laços"] in range(718, 722)  # 2 min to reach the question, 10 min on it
    assert seconds["Funções"] in range(0, 2)


def test_a_simulado_gives_its_time_once_and_at_most_two_minutes_for_each_answer(owner):
    subject = concept("Laços")
    track = theme("Lógica", subject)
    (subtopic,) = parts(subject, done=1)
    bank(subject, 20)
    now = timezone.now()
    # A reading that ended a minute before the simulado began: its answers, all saved as the
    # simulado ends, must not also count the stretch back to the reading.
    SessionEvent.objects.create(
        kind="reading",
        block_order=0,
        subtopic=subtopic,
        started_at=now - timedelta(minutes=12),
        completed_at=now - timedelta(minutes=11),
    )
    sit(track, owner, right=10, size=10, minutes=10, at=now)
    # And one that began a minute after it ended: no stretch runs across the simulado.
    SessionEvent.objects.create(
        kind="reading",
        block_order=0,
        subtopic=subtopic,
        started_at=now + timedelta(minutes=1),
        completed_at=now + timedelta(minutes=2),
    )
    assert themes(owner)["Lógica"]["seconds"] == 60 + 600 + 120
    # Left open for three hours with five answers chosen: ten minutes.
    began = now + timedelta(days=1)
    exam = questions.start_exam(owner, size=10, track=track, now=began)
    for item in exam.items.all()[:5]:
        choose_in_exam(item, "C", now=began)
    finish_exam(exam, now=began + timedelta(hours=3))
    assert themes(owner)["Lógica"]["seconds"] == 60 + 600 + 120 + 600


# The proof


def bank(subject, count, **answers):
    return [objective(subject, *answers.get("answered", ())) for _ in range(count)]


def sit(track, owner, *, right, size=20, minutes=30, at=NOW):
    """A simulado of the theme, with `right` questions answered by the key and the rest wrong."""
    began = at - timedelta(minutes=minutes)
    exam = questions.start_exam(owner, size=size, track=track, now=began)
    for n, item in enumerate(exam.items.all()):
        choose_in_exam(item, "C" if n < right else "E", now=began)
    return finish_exam(exam, now=at)


def proof(owner, name="Lógica"):
    return themes(owner)[name]["proof"]


def test_a_simulado_of_the_theme_is_its_proof_when_most_of_its_questions_are_right(owner):
    first, second = concept("Laços"), concept("Funções")
    track = theme("Lógica", first, second)
    for subject in (first, second):
        parts(subject, done=1)
        bank(subject, 10)
    assert proof(owner) == {"passed": False, "size": 20, "ready": True, "enough": True}
    sit(track, owner, right=15)
    assert proof(owner)["passed"] is False
    # The questions were just answered: a second sitting proves little and does not count.
    sit(track, owner, right=20, at=timezone.now() + timedelta(hours=2))
    # The bank still has the questions: they count again once the two weeks pass.
    assert proof(owner) == {"passed": False, "size": 20, "ready": False, "enough": True}


def test_a_proof_passes_at_eighty_percent_and_gives_its_time_to_the_assuntos(owner):
    first, second = concept("Laços"), concept("Funções")
    track = theme("Lógica", first, second)
    for subject in (first, second):
        parts(subject, done=1)
        bank(subject, 10)
    sit(track, owner, right=16, minutes=30)
    row = themes(owner)["Lógica"]
    assert row["proof"]["passed"] is True
    # 30 minutes shared by the questions each assunto had, ten and ten.
    assert [c["seconds"] for c in row["concepts"]] == [900, 900]


def test_a_proof_needs_questions_that_count_from_every_assunto(owner):
    first, second = concept("Laços"), concept("Funções")
    track = theme("Lógica", first, second)
    for subject in (first, second):
        parts(subject, done=1)
    bank(first, 18)
    bank(second, 2)
    assert proof(owner)["ready"] is False
    sit(track, owner, right=20)
    assert proof(owner)["passed"] is False


@pytest.mark.parametrize("days, counts", [(13, False), (15, True)])
def test_a_question_answered_in_the_two_weeks_before_does_not_count_in_a_proof(owner, days, counts):
    subject = concept("Laços")
    track = theme("Lógica", subject)
    parts(subject, done=1)
    bank(subject, 19)
    bank(subject, 1, answered=[(days, True)])
    assert proof(owner)["ready"] is counts
    sit(track, owner, right=20)
    assert proof(owner)["passed"] is counts


def test_a_proof_the_page_offers_can_be_passed_whatever_the_theme_holds(owner):
    first, second, planned = concept("Laços"), concept("Funções"), concept("Classes")
    track = theme("Lógica", first, second, planned)
    parts(first, done=1)
    parts(second, done=1)
    # Uneven: few questions not seen lately in one assunto, and a concept still with no subtopic,
    # whose questions count in no proof.
    bank(first, 6)
    bank(first, 10, answered=[(2, True)])
    bank(second, 14)
    bank(planned, 10)
    assert proof(owner) == {"passed": False, "size": 20, "ready": True, "enough": True}
    sit(track, owner, right=20)
    assert proof(owner)["passed"] is True


def test_a_simulado_handed_in_blank_showed_its_keys_so_the_next_one_does_not_count(owner):
    subject = concept("Laços")
    track = theme("Lógica", subject)
    parts(subject, done=1)
    bank(subject, 20)
    finish_exam(questions.start_exam(owner, size=20, track=track, now=ago(1)), now=ago(1, 11))
    assert proof(owner)["ready"] is False
    sit(track, owner, right=20)
    assert proof(owner)["passed"] is False


def test_a_timed_simulado_that_ran_out_unread_already_spent_its_questions(owner):
    subject = concept("Laços")
    track = theme("Lógica", subject)
    parts(subject, done=1)
    bank(subject, 20)
    questions.start_exam(owner, size=20, track=track, time_limit=30, now=ago(1))
    # Reading it ends it at its limit, yesterday, and shows every key.
    assert proof(owner)["ready"] is False


def test_a_blank_whose_question_left_the_bank_does_not_count_in_a_proof(owner):
    subject = concept("Laços")
    track = theme("Lógica", subject)
    parts(subject, done=1)
    bank(subject, 20)
    end = timezone.now() + timedelta(hours=1)
    exam = questions.start_exam(owner, size=20, track=track, now=end - timedelta(minutes=30))
    items = list(exam.items.all())
    for item in items[:16]:
        choose_in_exam(item, "C", now=end - timedelta(minutes=30))
    for item in items[16:]:
        questions.report(item.question)
    finish_exam(exam, now=end)
    # 16 of 16 on the simulado's page (D-091), and 16 is not the 20 a proof asks.
    assert proof(owner)["passed"] is False


def test_two_simulados_open_at_once_do_not_make_two_proofs(owner):
    subject = concept("Laços")
    track = theme("Lógica", subject)
    parts(subject, done=1)
    bank(subject, 20)
    later = timezone.now() + timedelta(hours=2)
    second = questions.start_exam(owner, size=20, track=track, now=later - timedelta(minutes=50))
    sit(track, owner, right=10, minutes=40, at=later - timedelta(minutes=10))
    # The first one to end showed every key; the other, still open, was answered after that.
    for item in second.items.all():
        choose_in_exam(item, "C", now=later - timedelta(minutes=5))
    finish_exam(second, now=later)
    assert proof(owner)["passed"] is False


def test_a_proof_holds_for_the_theme_as_it_is_and_a_new_assunto_asks_a_new_one(owner):
    first, added = concept("Laços"), concept("Funções")
    track = theme("Lógica", first)
    parts(first, done=1)
    bank(first, 20)
    sit(track, owner, right=20)
    Step.objects.create(track=track, concept=added, order=1)
    assert proof(owner)["passed"] is True  # still being prepared: out of every ask
    parts(added, done=0, todo=1)
    assert proof(owner)["passed"] is False


def test_a_simulado_of_a_theme_takes_turns_between_assuntos_and_fresh_questions_first(owner):
    first, second, outside = concept("Laços"), concept("Funções"), concept("Verbos", "Inglês")
    track = theme("Lógica", first, second)
    parts(first, done=1)
    parts(second, done=1)
    stale = bank(first, 3, answered=[(2, True)])
    fresh = bank(first, 5)
    few = bank(second, 2)
    bank(outside, 5)
    exam = questions.start_exam(owner, size=6, track=track, now=NOW)
    drawn = [item.question for item in exam.items.all()]
    assert exam.source == "Lógica"
    assert set(few) < set(drawn) and len(set(drawn) & set(fresh)) == 4
    assert not set(drawn) & set(stale)
    # In turns: the first two places hold one question of each assunto.
    assert {question.concept for question in drawn[:2]} == {first, second}


def test_a_simulado_can_start_from_a_theme_of_the_person_only(client, owner):
    subject = concept("Laços")
    track = theme("Lógica", subject)
    bank(subject, 6)
    theirs = theme("Alheio", owner=get_user_model().objects.create_user("bruno"))

    def start(track):
        return client.post(
            "/api/mock-exams/", {"track": track.pk, "size": 5}, content_type="application/json"
        )

    assert start(theirs).status_code == 400
    created = start(track)
    assert created.status_code == 201
    assert (created.json()["source"], len(created.json()["items"])) == ("Lógica", 5)


# The days and the page


def test_days_count_completed_activities_on_the_persons_days(owner):
    def event(moment, kind="reading", done=True):
        SessionEvent.objects.create(
            kind=kind, started_at=moment, completed_at=moment if done else None
        )

    event(ago(0))
    event(ago(1).replace(hour=23, minute=30))
    event(ago(1), kind="objective")
    event(ago(3), done=False)
    event(ago(4), kind="app_opened", done=False)
    event(ago(500))
    days = profile(owner, now=NOW)["days"]
    assert days["grid"] == {"2026-12-30": 1, "2026-12-29": 2}
    assert (days["total"], days["first"]) == (3, ago(500).date())
    # 53 columns from Monday to Sunday, the last one holding today.
    assert days["start"] == date(2025, 12, 29) and days["start"].weekday() == 0
    assert days["today"] - days["start"] < timedelta(weeks=53)


def test_a_day_of_study_starts_at_the_hour_the_person_set(owner):
    Settings.objects.create(owner=owner, day_start_hour=4)
    SessionEvent.objects.create(kind="reading", completed_at=NOW.replace(hour=2))
    assert profile(owner, now=NOW)["days"]["grid"] == {"2026-12-29": 1}


def test_another_persons_study_changes_nothing_on_the_page(owner):
    def study(who):
        named = {"owner": who} if who != owner else {}
        subject = concept("Laços", **named)
        track = theme("Lógica", subject, **named)
        (subtopic,) = parts(subject, done=1)
        bank(subject, 20)
        card = create_manual_card(front="F", back="V", concept=subject)
        record_review(start_activity("review_session", owner=who), flashcard=card, rating="good")
        SessionEvent.objects.create(
            owner=who, kind="reading", block_order=0, subtopic=subtopic, completed_at=NOW
        )
        sit(track, who, right=20)

    study(owner)
    before = profile(owner, now=NOW)
    study(get_user_model().objects.create_user("bruno"))
    assert profile(owner, now=NOW) == before


def test_the_page_is_empty_for_a_new_account_and_never_shows_another_persons_study(client, owner):
    other = get_user_model().objects.create_user("bruno")
    subject = concept(owner=other)
    theme("Alheio", subject, owner=other)
    objective(subject, (1, True))
    Subtopic.objects.create(concept=subject, name="Parâmetros", study_status="completed")
    SessionEvent.objects.create(owner=other, kind="reading", completed_at=NOW)
    data = client.get("/api/profile/").json()
    assert (data["themes"], data["loose"]) == ([], [])
    assert (data["days"]["total"], data["days"]["first"], data["days"]["grid"]) == (0, None, {})
    assert data["rules"]["levels"]["expert"]["proof"] is True


def test_the_number_of_queries_does_not_grow_with_the_history(
    client, owner, django_assert_max_num_queries
):
    subjects = [concept(f"Assunto {n}") for n in range(6)]
    track = theme("Lógica", *subjects)
    for subject in subjects:
        parts(subject, done=1)
        bank(subject, 4, answered=[(30, True), (20, True)])
    sit(track, owner, right=20)
    with django_assert_max_num_queries(24):
        client.get("/api/profile/")
