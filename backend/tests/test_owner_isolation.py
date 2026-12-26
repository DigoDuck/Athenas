"""Each person sees and changes only their own data (slice T3, DECISIONS.md D-046).

Ana owns a whole study setup; Bruno, signed in, tries every endpoint with her ids. Written by the
agent; `tests/acceptance/` stays Diogo's.
"""

import base64
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from activity.models import SessionEvent
from activity.services import complete_activity, session_state, start_activity
from content.models import DailyReviewQueue, Flashcard, Image, PracticeQuestion, ReviewLog
from content.parser import parse_markdown
from content.services import approve_card, import_content, rate_card, save_image
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import Client
from organization.models import Area, Concept, Settings, Step, Subtopic, Track

pytestmark = pytest.mark.django_db

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
DOC = """## Ideia central
Esconder o estado interno.

![Diagrama](/api/images/diagrama/)

## Prática
### P1: Qual problema resolve?
Resposta de referência: Evita acesso direto.

## Flashcards
- C1: O que se esconde? :: O estado interno.
"""


def study_setup(username):
    """A person's whole study setup, made through the services as the screens would."""
    user = get_user_model().objects.create_user(username)
    area = Area.objects.create(owner=user, name="Programação")
    concept = Concept.objects.create(area=area, name="Orientação a objetos")
    subtopic = Subtopic.objects.create(concept=concept, name="Encapsulamento")
    save_image(user, "diagrama", PNG, generated_by="claude")
    import_content(subtopic, parse_markdown(DOC))
    card = Flashcard.objects.get(subtopic=subtopic)
    approve_card(card)
    rate_card(card, "good")
    track = Track.objects.create(owner=user, name="Fundamentos")
    step = Step.objects.create(track=track, concept=concept)
    event = start_activity(SessionEvent.Kind.EXPLANATION, owner=user, subtopic=subtopic)
    settings = Settings.load(user)
    settings.review_cap = 7
    settings.save()
    return {
        "user": user,
        "area": area,
        "concept": concept,
        "subtopic": subtopic,
        "question": PracticeQuestion.objects.get(subtopic=subtopic),
        "card": card,
        "track": track,
        "step": step,
        "event": event,
    }


@pytest.fixture
def ana(db):
    return study_setup("ana")


@pytest.fixture
def bruno(db):
    user = get_user_model().objects.create_user("bruno")
    browser = Client()
    browser.force_login(user)
    browser.user = user
    return browser


def send(browser, method, url, body=None):
    return getattr(browser, method)(url, body or {}, content_type="application/json")


def test_lists_show_none_of_another_persons_rows(ana, bruno):
    for url in ["/api/areas/", "/api/concepts/", "/api/subtopics/", "/api/tracks/"]:
        assert bruno.get(url).json() == [], url
    assert bruno.get("/api/flashcards/").json() == []
    assert bruno.get("/api/nav-summary/").json() == {
        "reviews_today": 0,
        "pending_cards": 0,
        "studied_pending_cards": 0,
    }
    # Ana needs something of her own to leak: a card for today, a reading to resume and an activity
    # completed today.
    Flashcard.objects.create(subtopic=ana["subtopic"], front="F", back="V", state="active")
    start_activity(
        SessionEvent.Kind.READING, owner=ana["user"], subtopic=ana["subtopic"], block_order=0
    )
    complete_activity(ana["event"])
    state = session_state(ana["user"])
    assert (state["warmup"]["reviews"], state["studied_today"]) == (1, True)
    assert bruno.get("/api/session/").json() == {
        "warmup": {"reviews": 0, "missed": 0, "missed_next": None},
        "resume": None,
        "studied_today": False,
    }
    assert not DailyReviewQueue.objects.filter(owner=bruno.user).exists()
    assert bruno.get("/api/reviews/today/").json() == {"count": 0, "cards": []}
    home = send(bruno, "post", "/api/home/").json()
    assert (home["last_stop"], home["next_steps"], home["reviews_today"]) == (None, [], 0)
    assert (home["resume"], home["flagged_subtopics"]) == (None, [])
    assert (home["has_subtopics"], home["studied_today"]) == (False, False)
    assert bruno.get("/api/settings/").json()["review_cap"] == 20


DETAIL = [
    ("get", "/api/areas/{area}/"),
    ("patch", "/api/areas/{area}/"),
    ("delete", "/api/areas/{area}/"),
    ("get", "/api/concepts/{concept}/"),
    ("put", "/api/concepts/{concept}/"),
    ("delete", "/api/concepts/{concept}/"),
    ("get", "/api/subtopics/{subtopic}/"),
    ("patch", "/api/subtopics/{subtopic}/"),
    ("delete", "/api/subtopics/{subtopic}/"),
    ("post", "/api/subtopics/{subtopic}/complete/"),
    ("post", "/api/subtopics/{subtopic}/reopen/"),
    ("get", "/api/subtopics/{subtopic}/content/"),
    ("put", "/api/subtopics/{subtopic}/content/"),
    ("post", "/api/subtopics/{subtopic}/content/preview/"),
    ("get", "/api/subtopics/{subtopic}/reading/"),
    ("get", "/api/subtopics/{subtopic}/notebook/"),
    ("get", "/api/subtopics/{subtopic}/practice/"),
    ("get", "/api/tracks/{track}/"),
    ("patch", "/api/tracks/{track}/"),
    ("delete", "/api/tracks/{track}/"),
    ("post", "/api/steps/{step}/move/"),
    ("delete", "/api/steps/{step}/"),
    ("patch", "/api/flashcards/{card}/"),
    ("post", "/api/flashcards/{card}/approve/"),
    ("post", "/api/flashcards/{card}/reject/"),
    ("post", "/api/events/{event}/complete/"),
    ("get", "/api/images/diagrama/"),
]


@pytest.mark.parametrize("method, url", DETAIL)
def test_another_persons_id_is_not_found(ana, bruno, method, url):
    ids = {name: getattr(row, "pk", None) for name, row in ana.items()}
    body = {"name": "Outro", "markdown": DOC, "direction": "up", "area": ids["area"]}

    response = send(bruno, method, url.format(**ids), body)

    assert response.status_code == 404
    assert Area.objects.get(pk=ids["area"]).name == "Programação"
    assert Subtopic.objects.filter(pk=ids["subtopic"]).exists()
    assert SessionEvent.objects.get(pk=ids["event"]).completed_at is None


def test_another_persons_ids_in_a_body_are_refused_and_nothing_is_created(ana, bruno):
    own_track = send(bruno, "post", "/api/tracks/", {"name": "Minha"}).json()["id"]
    own_event = send(bruno, "post", "/api/events/", {"kind": "review_session"}).json()["id"]
    attempts = (
        ("/api/concepts/", {"area": ana["area"].pk, "name": "Intrusa"}),
        ("/api/subtopics/", {"concept": ana["concept"].pk, "name": "Intruso"}),
        ("/api/steps/", {"track": own_track, "concept": ana["concept"].pk}),
        ("/api/flashcards/", {"subtopic": ana["subtopic"].pk, "front": "F", "back": "V"}),
        ("/api/events/", {"kind": "explanation", "subtopic": ana["subtopic"].pk}),
        ("/api/events/", {"kind": "question", "question": ana["question"].pk}),
        ("/api/attempts/", {"event": ana["event"].pk, "text": "x", "self_assessment": "right"}),
        ("/api/reviews/", {"event": own_event, "flashcard": ana["card"].pk, "rating": "good"}),
    )
    counts = [m.objects.count() for m in (Concept, Subtopic, Step, Flashcard, ReviewLog)]

    for url, body in attempts:
        assert send(bruno, "post", url, body).status_code == 400, url

    assert [m.objects.count() for m in (Concept, Subtopic, Step, Flashcard, ReviewLog)] == counts
    assert SessionEvent.objects.filter(owner=bruno.user).count() == 1
    assert not ana["subtopic"].attempts.exists()


def test_names_are_unique_per_person_and_new_rows_belong_to_who_made_them(ana, bruno):
    area = send(bruno, "post", "/api/areas/", {"name": "Programação"})
    track = send(bruno, "post", "/api/tracks/", {"name": "Fundamentos"})
    again = send(bruno, "post", "/api/areas/", {"name": "Programação"})

    assert (area.status_code, track.status_code, again.status_code) == (201, 201, 400)
    assert Area.objects.get(pk=area.json()["id"]).owner == bruno.user
    assert Track.objects.get(pk=track.json()["id"]).owner == bruno.user
    drawn = {"data": base64.b64encode(PNG + b"b").decode(), "generated_by": "claude"}
    assert send(bruno, "put", "/api/images/diagrama/", drawn).status_code == 201
    assert bytes(Image.objects.get(owner=ana["user"]).data) == PNG
    assert bruno.get("/api/images/diagrama/").content == PNG + b"b"


def test_a_pasted_theme_goes_into_the_persons_own_area_and_track(ana, bruno):
    answer = (
        "~~~~\n---\nconceito: Orientação a objetos\nsubtema: Herança\n---\n\n"
        "## Ideia central\nReusar comportamento.\n\n## Prática\n### P1: Para quê?\n"
        "Resposta de referência: Reuso.\n~~~~\n<!-- fim -->\n"
    )
    body = {"area": "Programação", "track": "Fundamentos", "origem": "gemini", "markdown": answer}

    report = send(bruno, "post", "/api/themes/", body)

    assert report.status_code == 201
    track = Track.objects.get(pk=report.json()["track"])
    assert track.owner == bruno.user
    assert Subtopic.objects.get(name="Herança").concept.area.owner == bruno.user
    assert list(ana["concept"].subtopics.values_list("name", flat=True)) == ["Encapsulamento"]


def test_reading_and_reviewing_record_history_for_who_did_it(ana, bruno):
    area = send(bruno, "post", "/api/areas/", {"name": "Inglês"}).json()["id"]
    concept = send(bruno, "post", "/api/concepts/", {"area": area, "name": "Verbos"}).json()["id"]
    card = send(bruno, "post", "/api/flashcards/", {"concept": concept, "front": "a", "back": "b"})
    queue = bruno.get("/api/reviews/today/").json()
    event = send(bruno, "post", "/api/events/", {"kind": "review_session"}).json()["id"]
    body = {"event": event, "flashcard": card.json()["id"], "rating": "good"}

    assert [c["id"] for c in queue["cards"]] == [card.json()["id"]]
    assert send(bruno, "post", "/api/reviews/", body).status_code == 201
    assert DailyReviewQueue.objects.get(owner=bruno.user).offered == 1
    assert not DailyReviewQueue.objects.filter(owner=ana["user"]).exists()
    send(bruno, "patch", "/api/settings/", {"review_cap": 30})
    assert Settings.load(ana["user"]).review_cap == 7


def test_the_day28_command_reads_one_person_and_asks_which_when_there_are_several(
    ana, bruno, capsys
):
    complete_activity(ana["event"])
    noon = datetime(2026, 12, 28, 12, tzinfo=ZoneInfo("America/Bahia"))
    next_day = noon + timedelta(days=1)
    # Everything of Ana's falls on a day inside both windows, so a leak would show in Bruno's.
    SessionEvent.objects.filter(pk=ana["event"].pk).update(started_at=noon, completed_at=next_day)
    Subtopic.objects.update(completed_at=noon - timedelta(days=20))
    ReviewLog.objects.update(reviewed_at=next_day)
    DailyReviewQueue.objects.create(owner=ana["user"], day=next_day.date(), offered=1)
    for person in (ana["user"], bruno.user):
        opened = start_activity(SessionEvent.Kind.APP_OPENED, owner=person)
        SessionEvent.objects.filter(pk=opened.pk).update(started_at=next_day)

    with pytest.raises(CommandError, match="--user"):
        call_command("day28", "--today", "2026-12-30")
    call_command("day28", "--today", "2026-12-30", "--user", "ana")
    call_command("day28", "--today", "2026-12-30", "--user", "bruno")

    ana_report, bruno_report = capsys.readouterr().out.split("Day 28 metric")[1:]
    assert "| 1 | 2026-12-28 to 2027-01-03 | 1 | 12-29 |" in ana_report
    assert "Reviews done: 1 of 1 cards" in ana_report
    assert "more than 14 days earlier: 1 of 1 recalled" in ana_report
    assert "| 1 | 2026-12-29 to 2027-01-04 | 0 | none |" in bruno_report
    assert "no opening led to an activity (openings: 1)" in bruno_report
    assert "Reviews done: no day had a review queue." in bruno_report
    assert "more than 14 days earlier: no such review yet." in bruno_report


def test_my_data_download_holds_my_rows_and_no_one_elses(ana, bruno):
    send(bruno, "post", "/api/areas/", {"name": "Programação"})
    mine = Client()
    mine.force_login(ana["user"])

    response = mine.get("/api/my-data/")

    assert response["Content-Disposition"].startswith('attachment; filename="athenas-ana-')
    rows = {(row["model"], row["pk"]) for row in response.json()}
    for model, row in [
        ("organization.area", ana["area"]),
        ("organization.step", ana["step"]),
        ("content.flashcard", ana["card"]),
        ("activity.sessionevent", ana["event"]),
    ]:
        assert (model, row.pk) in rows
    assert ("content.reviewlog", ReviewLog.objects.get().pk) in rows
    assert ("content.image", Image.objects.get().pk) in rows
    assert ("organization.settings", Settings.load(ana["user"]).pk) in rows
    assert not any(model == "auth.user" for model, _ in rows)
    bruno_area = Area.objects.get(owner=bruno.user)
    assert ("organization.area", bruno_area.pk) not in rows
    assert [row["model"] for row in bruno.get("/api/my-data/").json()] == ["organization.area"]
