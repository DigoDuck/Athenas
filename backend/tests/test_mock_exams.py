"""Cadernos de questões and simulados (DECISIONS.md D-056).

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

import json
from datetime import timedelta

from activity.models import SessionEvent
from content import questions
from content.models import MockExam, ObjectiveAnswer, ObjectiveQuestion
from django.contrib.auth import get_user_model
from django.utils import timezone
from organization.models import Area, Concept
from organization.owners import owner_export


def make(owner, subject="Crase", **fields):
    area = Area.objects.get_or_create(owner=owner, name="Português")[0]
    concept = Concept.objects.get_or_create(area=area, name=subject)[0]
    values = {
        "format": "choices",
        "statement": "Assinale a frase correta.",
        "options": ["a", "b", "c", "d", "e"],
        "key": "A",
        "explanation": "Porque sim.",
        "basis": "Gramática, cap. 3",
        "board": "FGV",
        "difficulty": "facil",
    }
    return ObjectiveQuestion.objects.create(concept=concept, **values | fields)


def send(client, url, body=None):
    return client.post(url, body or {}, content_type="application/json")


def bank_ids(client, query):
    return client.get(f"/api/objective-questions/?{query}").json()["ids"]


def start(client, **body):
    response = send(client, "/api/mock-exams/", {"size": 5} | body)
    assert response.status_code == 201, response.json()
    return response.json()


def choose(client, exam, position, choice):
    return send(
        client, f"/api/mock-exams/{exam['id']}/choose/", {"position": position, "choice": choice}
    )


def test_a_caderno_freezes_the_questions_its_filters_showed(client, owner):
    first, second = make(owner), make(owner)
    make(owner, "Regência")
    url = "/api/question-collections/"

    created = send(client, url, {"name": "Só crase", "subject": first.concept_id})
    make(owner)  # after the caderno: never joins it

    assert created.status_code == 201
    assert created.json()["size"] == 2
    caderno = created.json()["id"]
    assert bank_ids(client, f"collection={caderno}&state=todas") == [first.id, second.id]
    assert send(client, url, {"name": "SÓ CRASE"}).status_code == 409
    assert send(client, url, {"name": "Nada", "q": "inexistente"}).status_code == 409
    assert send(client, url, {"name": "x" * 81}).status_code == 400

    send(client, f"/api/objective-questions/{first.id}/report/", {"note": "B"})
    assert client.get(url).json() == [{"id": caderno, "name": "Só crase", "size": 1}]
    assert client.delete(f"{url}{caderno}/").status_code == 204
    assert client.get(url).json() == []
    assert ObjectiveQuestion.objects.filter(pk__in=[first.id, second.id]).count() == 2


def test_a_simulado_hides_the_key_until_it_ends_and_then_records_answers(client, owner):
    for _ in range(6):
        make(owner)

    exam = start(client)
    shown = json.dumps(exam)

    assert len(exam["items"]) == 5 and exam["result"] is None
    assert "explanation" not in shown and '"key"' not in shown and "Gramática" not in shown
    assert choose(client, exam, 1, "A").status_code == 204
    assert choose(client, exam, 2, "B").status_code == 204
    assert choose(client, exam, 3, "A").status_code == 204
    assert choose(client, exam, 3, "B").status_code == 204  # a draft can change
    assert choose(client, exam, 4, "Z").status_code == 400
    assert choose(client, exam, 9, "A").status_code == 404
    assert not ObjectiveAnswer.objects.exists()

    done = send(client, f"/api/mock-exams/{exam['id']}/finish/").json()
    again = send(client, f"/api/mock-exams/{exam['id']}/finish/").json()

    assert done["result"] == {
        "correct": 1,
        "total": 5,
        "dropped": 0,
        "disciplines": [{"name": "Português", "correct": 1, "total": 5}],
    }
    assert [i["choice"] for i in done["items"]] == ["A", "B", "B", "", ""]
    assert [i["correct"] for i in done["items"]] == [True, False, False, False, False]
    assert {i["key"] for i in done["items"]} == {"A"}
    assert again["finished_at"] == done["finished_at"]
    assert ObjectiveAnswer.objects.count() == 3
    assert not ObjectiveAnswer.objects.filter(guessed=True).exists()  # no "Chutei" here (D-071)
    events = SessionEvent.objects.filter(kind="objective")
    assert events.count() == 3 and not events.filter(completed_at=None).exists()
    wrong = {i["question"]["id"] for i in done["items"][1:3]}
    assert set(bank_ids(client, "state=erradas")) == wrong
    assert choose(client, exam, 5, "A").status_code == 409
    listed = client.get("/api/mock-exams/").json()
    assert [(e["source"], e["size"], e["correct"], e["counted"]) for e in listed] == [
        ("Todo o banco", 5, 1, 5)
    ]


def test_a_simulado_shows_the_line_on_each_wrong_choice_only_after_it_ends(client, owner):
    notes = ["Nota A.", "Nota B.", "Nota C.", "Nota D.", "Nota E."]
    for _ in range(5):
        make(owner, option_notes=notes)
    exam = start(client)
    for position, choice in enumerate("ABCD", start=1):
        choose(client, exam, position, choice)
    contested = exam["items"][3]["question"]["id"]
    send(client, f"/api/objective-questions/{contested}/report/")

    running = client.get(f"/api/mock-exams/{exam['id']}/").json()
    done = send(client, f"/api/mock-exams/{exam['id']}/finish/").json()

    for shown in (exam, running):
        assert "Nota" not in json.dumps(shown) and "_note" not in json.dumps(shown)
    # Right, wrong, wrong, contested on the way and blank.
    assert [i["choice_note"] for i in done["items"]] == ["", "Nota B.", "Nota C.", "", ""]
    assert "option_notes" not in json.dumps(done)


def test_a_simulado_ends_when_its_time_runs_out(client, owner):
    for _ in range(5):
        make(owner)
    began = timezone.now() - timedelta(minutes=31)
    exam = questions.start_exam(owner, size=5, time_limit=30, now=began)
    exam.items.filter(position=1).update(choice="A")

    shown = client.get(f"/api/mock-exams/{exam.id}/").json()

    exam.refresh_from_db()
    assert exam.finished_at == exam.ends_at == began + timedelta(minutes=30)
    assert shown["result"]["correct"] == 1
    assert ObjectiveAnswer.objects.count() == 1
    assert choose(client, shown, 2, "A").status_code == 409


def test_a_question_reported_during_a_simulado_does_not_count(client, owner):
    for _ in range(5):
        make(owner)
    exam = start(client)
    for item in exam["items"]:
        choose(client, exam, item["position"], "A")
    reported = exam["items"][0]["question"]["id"]
    send(client, f"/api/objective-questions/{reported}/report/", {"note": "Gabarito duvidoso."})

    done = send(client, f"/api/mock-exams/{exam['id']}/finish/").json()

    assert (done["result"]["correct"], done["result"]["total"], done["result"]["dropped"]) == (
        4,
        4,
        1,
    )
    assert done["items"][0]["counted"] is False
    assert ObjectiveAnswer.objects.count() == 4


def test_a_simulado_draws_from_a_caderno_up_to_what_it_has(client, owner):
    crase = [make(owner) for _ in range(3)]
    for _ in range(4):
        make(owner, "Regência")
    caderno = send(
        client, "/api/question-collections/", {"name": "Crase", "subject": crase[0].concept_id}
    )

    exam = start(client, collection=caderno.json()["id"], size=10, time_limit=60)

    assert exam["source"] == "Crase"
    assert {i["question"]["id"] for i in exam["items"]} == {q.id for q in crase}
    assert exam["ends_at"] is not None
    assert send(client, "/api/mock-exams/", {"size": 3}).status_code == 400
    assert send(client, "/api/mock-exams/", {"size": 5, "time_limit": 1}).status_code == 400


def test_an_empty_bank_has_no_simulado(client, owner):
    assert send(client, "/api/mock-exams/", {"size": 5}).status_code == 409


def test_another_persons_cadernos_and_simulados_are_not_found(client, owner):
    bruno = get_user_model().objects.create_user("bruno")
    for _ in range(5):
        make(bruno)
    caderno = questions.save_collection(bruno, name="Dele")
    exam = questions.start_exam(bruno, size=5)
    make(owner)

    assert client.get("/api/question-collections/").json() == []
    assert client.delete(f"/api/question-collections/{caderno.id}/").status_code == 404
    assert bank_ids(client, f"collection={caderno.id}&state=todas") == []
    assert (
        send(client, "/api/mock-exams/", {"size": 5, "collection": caderno.id}).status_code == 400
    )
    assert client.get("/api/mock-exams/").json() == []
    assert client.get(f"/api/mock-exams/{exam.id}/").status_code == 404
    assert (
        send(
            client, f"/api/mock-exams/{exam.id}/choose/", {"position": 1, "choice": "A"}
        ).status_code
        == 404
    )
    assert send(client, f"/api/mock-exams/{exam.id}/finish/").status_code == 404
    assert MockExam.objects.get().finished_at is None


def test_cadernos_and_simulados_go_into_the_persons_export(client, owner):
    for _ in range(5):
        make(owner)
    questions.save_collection(owner, name="Tudo")
    questions.start_exam(owner, size=5)
    bruno = get_user_model().objects.create_user("bruno")
    make(bruno)
    questions.save_collection(bruno, name="Dele")

    models = [row["model"] for row in json.loads(owner_export(owner))]

    assert models.count("content.questioncollection") == 1
    assert models.count("content.questioncollectionitem") == 5
    assert models.count("content.mockexam") == 1
    assert models.count("content.mockexamitem") == 5
