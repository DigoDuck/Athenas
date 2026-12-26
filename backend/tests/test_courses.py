"""Pre-built courses and "reportar erro" (DECISIONS.md D-045, D-048, D-059).

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

import importlib.util
import json
import shutil
from datetime import date
from pathlib import Path

import pytest
from content import questions
from content.models import Content, Flashcard, Image, ObjectiveQuestion
from content.parser import parse_markdown
from content.services import import_content, start_course
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.test import Client
from organization.models import Area, Concept, Subtopic, Track

TEST_CATALOG = Path(__file__).resolve().parent / "catalog"
REPO = Path(__file__).resolve().parents[2]


def theme_script():
    spec = importlib.util.spec_from_file_location("theme_script", REPO / "scripts" / "theme.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def catalog(settings, tmp_path):
    """A writable copy of the test catalog, so a test can publish a new version."""
    shutil.copytree(TEST_CATALOG, tmp_path, dirs_exist_ok=True)
    settings.CATALOG_DIR = tmp_path
    return tmp_path


def start(client, slug="fracoes"):
    return client.post(f"/api/courses/{slug}/start/", {}, content_type="application/json")


def report(client, card, note=""):
    body = {"note": note}
    return client.post(f"/api/flashcards/{card.id}/report/", body, content_type="application/json")


def person(username):
    signed_in = Client()
    signed_in.force_login(get_user_model().objects.create_user(username))
    return signed_in


@pytest.mark.parametrize(
    "folder",
    sorted(
        p.parent
        for p in (
            *django_settings.CATALOG_DIR.glob("*/tema.json"),
            *TEST_CATALOG.glob("*/tema.json"),
        )
    ),  # fmt: skip
    ids=lambda folder: folder.name,
)
def test_every_catalog_course_passes_the_theme_check(folder):
    theme, problems = theme_script().check(folder)
    assert problems == []
    assert theme["description"].strip()
    assert isinstance(theme["version"], int) and theme["version"] >= 1
    assert date.fromisoformat(theme["checked_on"]) <= date.today()
    rows = [
        ObjectiveQuestion(**row)
        for concept in theme["concepts"]
        if "questions" in concept
        for row in json.loads((folder / concept["questions"]).read_text(encoding="utf-8"))
    ]
    bad = {q.statement: questions._malformed(q) for q in rows if questions._malformed(q)}
    assert bad == {}
    assert len({q.statement for q in rows}) == len(rows)


def test_catalog_track_names_are_unique():
    names = [
        json.loads(p.read_text(encoding="utf-8"))["track"].lower()
        for p in django_settings.CATALOG_DIR.glob("*/tema.json")
    ]
    assert len(names) == len(set(names))


def test_starting_a_course_copies_it_with_its_cards_active(client, owner, catalog):
    listed = client.get("/api/courses/").json()
    assert listed == [
        {
            "slug": "fracoes",
            "name": "Frações",
            "area": "Matemática",
            "description": "Curso sintético dos testes: duas aulas e uma etapa planejada.",
            "subtopics": 3,
            "version": 1,
            "checked_on": "2026-12-10",
            "track": None,
            "track_version": None,
        }
    ]

    response = start(client)

    assert response.status_code == 201
    track = Track.objects.get(owner=owner, pk=response.json()["track"])
    assert (track.name, track.course, track.course_version) == ("Frações", "fracoes", 1)
    assert [s.concept.name for s in track.steps.all()] == ["Frações", "Operações com frações"]
    assert Concept.objects.get(name="Frações").objective == "Ler e comparar frações simples."
    contents = Content.objects.filter(subtopic__concept__area__owner=owner)
    assert sorted(c.subtopic.name for c in contents) == [
        "Frações equivalentes",
        "O que é uma fração",
    ]
    assert {c.generated_by for c in contents} == {"claude"}
    planned = Subtopic.objects.get(name="Soma de frações")
    assert not Content.objects.filter(subtopic=planned).exists()
    cards = Flashcard.objects.filter(subtopic__concept__area__owner=owner)
    assert sorted(cards.values_list("state", flat=True)) == ["active"] * 3
    assert all(card.due is not None for card in cards)
    image = Image.objects.get(owner=owner, name="fracoes-pizza")
    assert (image.media_type, image.generated_by) == ("image/svg+xml", "claude")
    assert len(client.get("/api/reviews/today/").json()["cards"]) > 0
    started = client.get("/api/courses/").json()[0]
    assert (started["track"], started["track_version"]) == (track.pk, 1)


def test_starting_again_adds_only_what_a_new_version_has(client, owner, catalog):
    track = start(client).json()["track"]
    first = Subtopic.objects.get(name="O que é uma fração")
    edited = first.content.raw_markdown.replace("pedaço: 1/4.", "pedaço: 1/4, um quarto.")
    assert client.put(f"/api/subtopics/{first.pk}/content/", {"markdown": edited},
                      content_type="application/json").status_code == 200  # fmt: skip
    Track.objects.filter(pk=track).update(name="Minhas frações")

    theme = json.loads((catalog / "fracoes" / "tema.json").read_text(encoding="utf-8"))
    theme["version"] = 2
    theme["concepts"][1]["subtopics"][0]["file"] = "03-soma.md"
    (catalog / "fracoes" / "tema.json").write_text(json.dumps(theme), encoding="utf-8")
    soma = (catalog / "fracoes" / "02-fracoes-equivalentes.md").read_text(encoding="utf-8")
    soma = soma.replace("conceito: Frações\n", "conceito: Operações com frações\n")
    (catalog / "fracoes" / "03-soma.md").write_text(
        soma.replace("subtema: Frações equivalentes", "subtema: Soma de frações"), encoding="utf-8"
    )
    original = (catalog / "fracoes" / "01-o-que-e-uma-fracao.md").read_text(encoding="utf-8")
    assert original != edited

    assert start(client).json()["track"] == track

    assert Track.objects.filter(owner=owner).count() == 1
    renamed = Track.objects.get(pk=track)
    assert (renamed.name, renamed.course_version) == ("Minhas frações", 2)
    assert renamed.steps.count() == 2
    assert Subtopic.objects.filter(concept__area__owner=owner).count() == 3
    first.content.refresh_from_db()
    assert first.content.raw_markdown == edited
    soma_cards = Flashcard.objects.filter(subtopic__name="Soma de frações")
    assert list(soma_cards.values_list("state", flat=True)) == ["active"]


def test_a_course_joins_the_persons_concepts_and_keeps_their_text(client, owner, catalog):
    area = Area.objects.create(owner=owner, name="matemática")
    concept = Concept.objects.create(area=area, name="FRAÇÕES")
    own = Subtopic.objects.create(concept=concept, name="o que é uma fração")
    mine = "## Ideia central\nMinha anotação.\n\n## Flashcards\n- C1: Minha frente :: Meu verso\n"
    import_content(own, parse_markdown(mine))

    start(client)

    assert Area.objects.filter(owner=owner).count() == 1
    assert Concept.objects.filter(area=area).count() == 2
    own.content.refresh_from_db()
    assert own.content.raw_markdown == mine
    # Their own card stays as it came: pending, their call (spec 4.3).
    assert own.flashcards.get().state == "pending"
    assert Subtopic.objects.get(name="Frações equivalentes").concept == concept


def test_each_person_gets_their_own_copy(client, owner, catalog):
    start(client)
    other = person("bruno")
    response = start(other)

    bruno = get_user_model().objects.get(username="bruno")
    assert Track.objects.get(pk=response.json()["track"]).owner == bruno
    assert Area.objects.filter(name="Matemática").count() == 2
    assert Image.objects.filter(name="fracoes-pizza").count() == 2
    assert Flashcard.objects.filter(subtopic__concept__area__owner=bruno).count() == 3
    mine = client.get("/api/courses/").json()[0]["track"]
    assert mine != response.json()["track"]


def test_a_course_brings_its_objective_questions_once(client, owner, catalog):
    start(client)

    bank = client.get("/api/objective-questions/").json()
    rows = ObjectiveQuestion.objects.filter(concept__area__owner=owner)
    assert len(bank["ids"]) == rows.count() == 2
    assert bank["boards"] == ["Cebraspe"]  # the A to E question claims no board (D-063)
    assert {(q.concept.name, q.generated_by, q.status) for q in rows} == {
        ("Frações", "claude", "active")
    }
    reported = f"/api/objective-questions/{rows.get(key='B').pk}/report/"
    assert client.post(reported, {}, content_type="application/json").status_code == 204

    Concept.objects.filter(area__owner=owner, name="Frações").update(name="Outro nome")
    start(client)

    assert sorted(rows.values_list("key", "status")) == [("B", "reported"), ("E", "active")]
    start(person("bruno"))
    assert ObjectiveQuestion.objects.count() == 4


def test_an_unknown_course_is_not_found(client, catalog):
    assert start(client, "nao-existe").status_code == 404
    assert not Track.objects.exists()


def test_an_image_the_person_already_has_is_kept(owner, catalog):
    mine = {"data": b"<svg/>", "media_type": "image/svg+xml", "generated_by": "claude"}
    Image.objects.create(owner=owner, name="fracoes-pizza", **mine)

    start_course(owner, "fracoes")

    assert bytes(Image.objects.get(owner=owner, name="fracoes-pizza").data) == b"<svg/>"


def queue(client):
    return [card["id"] for card in client.get("/api/reviews/today/").json()["cards"]]


def test_a_reported_card_leaves_review_until_its_text_changes(client, owner, catalog):
    start_course(owner, "fracoes")
    subtopic = Subtopic.objects.get(name="Frações equivalentes")
    card = subtopic.flashcards.get()
    assert card.id in queue(client)

    response = report(client, card, "Falta o porquê.")

    assert response.status_code == 200
    card.refresh_from_db()
    assert (card.state, card.report_note) == ("suspended", "Falta o porquê.")
    assert card.reported_at is not None
    assert card.id not in queue(client)
    assert report(client, card).status_code == 409

    # The same text again keeps it out; a fixed text brings it back as it was.
    text = subtopic.content.raw_markdown
    import_content(subtopic, parse_markdown(text))
    card.refresh_from_db()
    assert card.state == "suspended"
    fixed = text.replace(":: Sim.", ":: Sim: 1 x 2 = 2 e 2 x 2 = 4.")
    import_content(subtopic, parse_markdown(fixed))
    card.refresh_from_db()
    assert (card.state, card.reported_at, card.report_note) == ("active", None, "")
    assert card.id in queue(client)


def test_only_a_card_in_review_can_be_reported(client, owner, catalog):
    area = Area.objects.create(owner=owner, name="Inglês")
    subtopic = Subtopic.objects.create(concept=Concept.objects.create(area=area, name="Verbos"),
                                       name="Had better")  # fmt: skip
    import_content(subtopic, parse_markdown("## Flashcards\n- C1: Frente :: Verso\n"))
    pending = subtopic.flashcards.get()

    assert report(client, pending).status_code == 409
    assert report(person("bruno"), pending).status_code == 404
    pending.refresh_from_db()
    assert pending.state == "pending"
