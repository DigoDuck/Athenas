"""Study status and completion (spec 4.4, 4.5.1, 4.8.5, DECISIONS.md D-024, D-087).

Scenario numbers 20 to 24 match section 8 of docs/spec.md; the letter suffixes cover D-024. The
check before reading (D-087) has no scenario there, so its tests, at the end, have no number.
Written by the agent at Diogo's request, outside tests/acceptance/, so they check the agent's own
reading of the spec.
"""

from datetime import timedelta

import pytest
from activity.models import SessionEvent
from activity.services import (
    complete_activity,
    open_home,
    record_attempt,
    start_activity,
    subtopic_station,
)
from content.models import Block
from content.parser import parse_markdown
from content.services import import_content
from django.utils import timezone
from organization.models import Area, Concept, Step, Subtopic, Track
from organization.services import (
    complete_subtopic,
    completion_reason,
    completion_suggested,
    concept_status,
    knowledge_check,
    next_step,
    reopen_subtopic,
)

pytestmark = pytest.mark.django_db

Status = Subtopic.StudyStatus
Kind = SessionEvent.Kind

DOC = """## Ideia central
Esconder o estado interno.

## Prática
### P1: Qual problema resolve?
Resposta de referência: Evita acesso direto.
"""


@pytest.fixture
def concept():
    area = Area.objects.create(name="Programação")
    return Concept.objects.create(area=area, name="Orientação a objetos")


@pytest.fixture
def subtopic(concept):
    subtopic = Subtopic.objects.create(concept=concept, name="Encapsulamento")
    import_content(subtopic, parse_markdown(DOC))
    return subtopic


def read_all(subtopic):
    owner = subtopic.concept.area.owner
    for block in Block.objects.filter(content__subtopic=subtopic):
        complete_activity(
            start_activity(Kind.READING, owner=owner, subtopic=subtopic, block_order=block.order)
        )
    subtopic.refresh_from_db()


def attempt(subtopic, rating):
    owner = subtopic.concept.area.owner
    event = start_activity(Kind.EXPLANATION, owner=owner, subtopic=subtopic)
    record_attempt(event, text="Minha explicação.", self_assessment=rating)


def status_of(subtopic):
    subtopic.refresh_from_db()
    return subtopic.study_status


def test_20_the_four_classification_fields_change_independently(owner, subtopic, client):
    url = f"/api/subtopics/{subtopic.pk}/"
    client.patch(url, {"level": "avancado"}, content_type="application/json")
    client.patch(url, {"perceived_difficulty": "hard"}, content_type="application/json")
    client.patch(url, {"review_needed": True}, content_type="application/json")
    assert status_of(subtopic) == Status.NOT_STARTED

    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)

    subtopic.refresh_from_db()
    assert subtopic.study_status == Status.COMPLETED
    assert subtopic.level == "avancado"
    assert subtopic.perceived_difficulty == "hard"
    assert subtopic.review_needed is True


def test_20a_the_api_does_not_change_study_status(subtopic, client):
    response = client.patch(
        f"/api/subtopics/{subtopic.pk}/",
        {"study_status": "completed"},
        content_type="application/json",
    )

    assert response.status_code == 200
    assert status_of(subtopic) == Status.NOT_STARTED


def test_21_all_blocks_read_and_one_partial_attempt_is_suggested_complete(owner, subtopic):
    read_all(subtopic)
    attempt(subtopic, "wrong")
    attempt(subtopic, "partial")

    assert completion_suggested(subtopic)


def test_21a_one_unread_block_is_not_suggested(owner, subtopic):
    read_all(subtopic)
    attempt(subtopic, "right")
    Block.objects.filter(content__subtopic=subtopic, order=0).update(read_at=None)

    assert not completion_suggested(subtopic)


def test_22_all_blocks_read_and_only_wrong_attempts_is_not_suggested(owner, subtopic):
    read_all(subtopic)
    attempt(subtopic, "wrong")
    attempt(subtopic, "wrong")

    assert not completion_suggested(subtopic)


def test_22a_a_subtopic_without_blocks_is_not_suggested(owner, concept):
    empty = Subtopic.objects.create(concept=concept, name="Sem conteúdo")
    attempt(empty, "right")

    assert not completion_suggested(empty)


def test_23_a_suggestion_changes_the_status_only_when_diogo_confirms(owner, subtopic, client):
    read_all(subtopic)
    attempt(subtopic, "right")
    detail = client.get(f"/api/subtopics/{subtopic.pk}/").json()
    assert detail["completion_suggested"] is True
    assert status_of(subtopic) == Status.IN_PROGRESS

    response = client.post(
        f"/api/subtopics/{subtopic.pk}/complete/", content_type="application/json"
    )

    assert response.status_code == 200
    assert response.json()["study_status"] == Status.COMPLETED
    assert status_of(subtopic) == Status.COMPLETED


def test_23a_confirming_a_subtopic_that_is_not_suggested_is_refused(owner, subtopic, client):
    read_all(subtopic)

    response = client.post(
        f"/api/subtopics/{subtopic.pk}/complete/", content_type="application/json"
    )

    assert response.status_code == 409
    assert status_of(subtopic) == Status.IN_PROGRESS


def test_23a_confirming_twice_is_refused(owner, subtopic, client):
    read_all(subtopic)
    attempt(subtopic, "right")
    url = f"/api/subtopics/{subtopic.pk}/complete/"
    client.post(url, content_type="application/json")

    assert client.post(url, content_type="application/json").status_code == 409


def test_23b_reopening_moves_back_to_in_progress_and_the_concept_too(owner, subtopic, client):
    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)
    assert concept_status(subtopic.concept) == Status.COMPLETED

    response = client.post(f"/api/subtopics/{subtopic.pk}/reopen/", content_type="application/json")

    assert response.status_code == 200
    assert status_of(subtopic) == Status.IN_PROGRESS
    assert concept_status(subtopic.concept) == Status.IN_PROGRESS


def test_23b_only_a_completed_subtopic_can_be_reopened(subtopic):
    with pytest.raises(ValueError):
        reopen_subtopic(subtopic)
    assert status_of(subtopic) == Status.NOT_STARTED


def test_23c_completing_and_reopening_keep_attempts_and_read_marks(owner, subtopic):
    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)
    reopen_subtopic(subtopic)

    assert subtopic.attempts.count() == 1
    assert not Block.objects.filter(content__subtopic=subtopic, read_at=None).exists()


def test_23c_a_reimport_does_not_change_a_completed_status(owner, subtopic):
    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)

    import_content(subtopic, parse_markdown(DOC.replace("Esconder", "Proteger")))

    assert status_of(subtopic) == Status.COMPLETED


def test_24_a_concept_is_completed_when_all_subtopics_are_and_in_progress_when_some_are(
    owner, subtopic, concept
):
    other = Subtopic.objects.create(concept=concept, name="Herança")
    import_content(other, parse_markdown(DOC))
    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)

    assert concept_status(concept) == Status.IN_PROGRESS

    read_all(other)
    attempt(other, "partial")
    complete_subtopic(other)

    assert concept_status(concept) == Status.COMPLETED


def test_24_a_concept_is_not_started_while_all_subtopics_are(subtopic, concept, client):
    Subtopic.objects.create(concept=concept, name="Herança")

    assert concept_status(concept) == Status.NOT_STARTED
    assert client.get("/api/concepts/").json()[0]["study_status"] == Status.NOT_STARTED


def test_24a_a_concept_without_subtopics_is_not_started(concept):
    assert concept_status(concept) == Status.NOT_STARTED


def test_24b_the_next_step_is_the_first_concept_that_is_not_completed(
    owner, subtopic, concept, client
):
    area = concept.area
    later = Concept.objects.create(area=area, name="Padrões de projeto")
    track = Track.objects.create(name="Back-end")
    first = Step.objects.create(track=track, concept=concept, order=0)
    second = Step.objects.create(track=track, concept=later, order=1)
    assert next_step(track) == first

    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)

    assert next_step(track) == second
    data = client.get("/api/tracks/").json()[0]
    assert data["next_step"] == second.pk
    assert [s["concept_status"] for s in data["steps"]] == [Status.COMPLETED, Status.NOT_STARTED]


# "Já conheço isto": the check before reading (D-087).


def with_questions(count, first=1):
    """The document with `count` questions, from `P<first>` on."""
    questions = "".join(
        f"### P{n}: Pergunta {n}?\nResposta de referência: Resposta {n}.\n"
        for n in range(first, first + count)
    )
    return parse_markdown(f"## Ideia central\nEsconder o estado.\n\n## Prática\n{questions}")


@pytest.fixture
def known(concept):
    subtopic = Subtopic.objects.create(concept=concept, name="Polimorfismo")
    import_content(subtopic, with_questions(4))
    return subtopic


def answer(subtopic, label, rating):
    owner = subtopic.concept.area.owner
    question = subtopic.questions.get(label=label)
    event = start_activity(Kind.QUESTION, owner=owner, question=question)
    return record_attempt(event, text="De memória.", self_assessment=rating)


def answer_right(subtopic, *labels):
    for label in labels:
        answer(subtopic, label, "right")


def state(subtopic):
    return knowledge_check(subtopic)["state"]


def test_three_first_answers_right_before_reading_complete_a_subtopic_from_not_started(
    known, client
):
    assert state(known) == "open"
    answer_right(known, "P1", "P2")
    assert (state(known), completion_suggested(known)) == ("open", False)
    answer_right(known, "P3")

    detail = client.get(f"/api/subtopics/{known.pk}/").json()
    assert (detail["completion_suggested"], detail["completion_reason"]) == (True, "check")
    assert status_of(known) == Status.NOT_STARTED
    assert not Block.objects.filter(content__subtopic=known).exclude(read_at=None).exists()

    url = f"/api/subtopics/{known.pk}/complete/"
    assert client.post(url, content_type="application/json").status_code == 200
    assert status_of(known) == Status.COMPLETED


def test_the_check_is_the_first_three_questions_pratica_offers(known):
    labels = ["P1", "P2", "P3"]
    ids = [known.questions.get(label=label).pk for label in labels]
    assert knowledge_check(known) == {"state": "open", "questions": ids}


@pytest.mark.parametrize("rating", ["partial", "wrong"])
def test_one_first_answer_that_is_not_right_asks_for_the_reading_again(known, rating):
    answer_right(known, "P1")
    answer(known, "P2", rating)
    assert state(known) == "failed"
    answer_right(known, "P3")

    assert (state(known), completion_suggested(known)) == ("failed", False)

    read_all(known)
    assert completion_reason(known) == "read"


def test_a_later_right_answer_does_not_repair_a_first_wrong_one(known):
    answer(known, "P1", "wrong")
    answer_right(known, "P1", "P2", "P3")

    assert (state(known), completion_suggested(known)) == ("failed", False)


def test_a_later_wrong_answer_does_not_undo_a_passed_check(known):
    answer_right(known, "P1", "P2", "P3")
    answer(known, "P1", "wrong")

    assert completion_reason(known) == "check"


def test_a_first_answer_after_a_block_was_read_does_not_count_for_the_check(owner, known):
    answer_right(known, "P1", "P2")
    reading = start_activity(Kind.READING, owner=owner, subtopic=known, block_order=0)
    # Opening the text is not reading it: only a finished reading closes the check.
    assert state(known) == "open"
    complete_activity(reading)
    answer_right(known, "P3")

    assert (state(known), completion_suggested(known)) == ("none", False)


def test_reading_after_a_passed_check_keeps_it_passed(owner, known):
    answer_right(known, "P1", "P2", "P3")
    complete_activity(start_activity(Kind.READING, owner=owner, subtopic=known, block_order=0))

    assert completion_reason(known) == "check"


def test_an_explanation_is_not_part_of_the_check(known):
    attempt(known, "wrong")
    answer_right(known, "P1", "P2", "P3")

    assert state(known) == "passed"


def test_two_questions_make_a_check_of_two_and_one_makes_none(known, subtopic):
    import_content(known, with_questions(2))
    answer_right(known, "P1", "P2")
    assert completion_reason(known) == "check"

    answer_right(subtopic, "P1")
    assert knowledge_check(subtopic) == {"state": "none", "questions": []}
    assert not completion_suggested(subtopic)


def test_a_new_text_changes_the_check_and_the_rule_follows_the_current_questions(known):
    answer_right(known, "P1", "P2", "P3")

    # Without P1, P4 enters the check, and nobody answered it yet.
    import_content(known, with_questions(3, first=2))
    assert not known.questions.filter(label="P1", archived=False).exists()
    assert (state(known), completion_suggested(known)) == ("open", False)

    answer(known, "P4", "partial")
    assert state(known) == "failed"
    import_content(known, with_questions(4))
    assert completion_reason(known) == "check"


def test_a_question_without_a_reference_answer_is_not_in_the_check(known):
    known.questions.filter(label="P1").update(reference_answer="")
    answer_right(known, "P2", "P3", "P4")

    assert completion_reason(known) == "check"


def test_the_suggestion_says_read_when_the_text_was_read(known):
    answer_right(known, "P1", "P2", "P3")
    read_all(known)

    assert completion_reason(known) == "read"


def test_the_station_and_home_lead_to_completion_when_the_check_is_passed(owner, known):
    # Opened, never read through: where the resume would go back to.
    start_activity(Kind.READING, owner=owner, subtopic=known, block_order=0)
    assert open_home(owner)["resume"]["action"] == "read"
    answer_right(known, "P1", "P2", "P3")

    station = subtopic_station(known, owner)
    assert (station["completion_suggested"], station["completion_reason"]) == (True, "check")
    assert station["check"]["state"] == "passed"
    resume = open_home(owner)["resume"]
    assert (resume["action"], resume["subtopic"]) == ("complete", known.pk)
    assert resume["completion_reason"] == "check"


def test_home_confirms_a_known_subtopic_before_starting_a_track_with_it(owner, known):
    track = Track.objects.create(name="Back-end")
    Step.objects.create(track=track, concept=known.concept)
    assert open_home(owner)["resume"]["action"] == "start_track"
    answer_right(known, "P1", "P2", "P3")

    resume = open_home(owner)["resume"]
    assert (resume["action"], resume["subtopic"]) == ("complete", known.pk)


def test_home_confirms_a_known_subtopic_that_comes_next(owner, known, subtopic):
    answer_right(known, "P1", "P2", "P3")
    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)
    resume = open_home(owner)["resume"]
    assert (resume["action"], resume["subtopic"]) == ("complete", known.pk)


def test_the_station_says_when_the_next_subtopic_only_waits_to_be_confirmed(owner, known, subtopic):
    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)
    assert subtopic_station(subtopic, owner)["next_up"]["completion_reason"] is None

    answer_right(known, "P1", "P2", "P3")

    next_up = subtopic_station(subtopic, owner)["next_up"]
    assert (next_up["subtopic"], next_up["completion_reason"]) == (known.pk, "check")


def test_the_station_says_it_too_for_the_next_step_of_a_track(owner, subtopic):
    later = Concept.objects.create(area=subtopic.concept.area, name="Arquitetura")
    ahead = Subtopic.objects.create(concept=later, name="Camadas")
    import_content(ahead, with_questions(3))
    track = Track.objects.create(name="Back-end")
    Step.objects.create(track=track, concept=subtopic.concept, order=0)
    Step.objects.create(track=track, concept=later, order=1)
    read_all(subtopic)
    attempt(subtopic, "right")
    complete_subtopic(subtopic)
    answer_right(ahead, "P1", "P2", "P3")

    next_up = subtopic_station(subtopic, owner)["next_up"]

    assert (next_up["kind"], next_up["subtopic"]) == ("track_subtopic", ahead.pk)
    assert next_up["completion_reason"] == "check"


def test_a_return_session_shows_only_the_last_stop_even_when_its_check_is_passed(owner, known):
    start_activity(Kind.READING, owner=owner, subtopic=known, block_order=0)
    answer_right(known, "P1", "P2", "P3")

    home = open_home(owner, now=timezone.now() + timedelta(days=6))

    assert home["return_session"] is True
    assert (home["resume"]["action"], home["resume"]["subtopic"]) == ("read", known.pk)


def test_one_persons_answers_never_pass_anothers_check(known, django_user_model, client):
    other = django_user_model.objects.create_user("outra")
    area = Area.objects.create(owner=other, name="Programação")
    concept = Concept.objects.create(area=area, name="Orientação a objetos")
    theirs = Subtopic.objects.create(concept=concept, name="Polimorfismo")
    import_content(theirs, with_questions(4))
    answer_right(theirs, "P1", "P2", "P3")

    assert (state(theirs), state(known)) == ("passed", "open")
    assert not completion_suggested(known)
    reading = client.get(f"/api/subtopics/{known.pk}/reading/").json()
    assert reading["check"]["state"] == "open"
    assert client.get(f"/api/subtopics/{theirs.pk}/reading/").status_code == 404
