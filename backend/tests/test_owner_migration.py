"""The D-046 migration gives every row from before it to Diogo's account and loses nothing.

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

import pytest
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

BEFORE = [
    ("organization", "0003_subtopic_completed_at"),
    ("content", "0007_dailyreviewqueue"),
    ("activity", "0001_initial"),
]


def migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return executor.loader.project_state(targets).apps


@pytest.fixture
def old_rows(transactional_db):
    """Rows as the app stored them before D-046; the latest schema is back afterwards."""
    apps = migrate(BEFORE)
    area = apps.get_model("organization", "Area").objects.create(name="Programação")
    concept = apps.get_model("organization", "Concept").objects.create(area=area, name="POO")
    apps.get_model("organization", "Subtopic").objects.create(concept=concept, name="Herança")
    apps.get_model("organization", "Track").objects.create(name="Fundamentos")
    apps.get_model("organization", "Settings").objects.create(pk=1, review_cap=12)
    apps.get_model("content", "Image").objects.create(
        name="ciclo", media_type="image/png", data=b"x"
    )
    apps.get_model("content", "DailyReviewQueue").objects.create(day="2026-10-18", offered=3)
    apps.get_model("activity", "SessionEvent").objects.create(kind="app_opened")
    yield apps
    migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


ROOTS = [
    ("organization", "Area"),
    ("organization", "Track"),
    ("organization", "Settings"),
    ("content", "Image"),
    ("content", "DailyReviewQueue"),
    ("activity", "SessionEvent"),
]


def owners(apps):
    return {
        model: {r.owner.username for r in apps.get_model(*model).objects.all()} for model in ROOTS
    }


def test_existing_rows_go_to_the_first_superuser(old_rows, django_user_model):
    django_user_model.objects.create(username="outra")
    django_user_model.objects.create(username="diogo", is_superuser=True)

    apps = migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())

    assert owners(apps) == {model: {"diogo"} for model in ROOTS}
    assert apps.get_model("organization", "Subtopic").objects.get().name == "Herança"
    assert apps.get_model("organization", "Settings").objects.get().review_cap == 12


def test_with_no_account_yet_one_is_made_and_gets_its_password_on_start(
    old_rows, monkeypatch, django_user_model
):
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "diogo")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "senha-sintetica-longa")

    apps = migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())
    made = django_user_model.objects.get()

    assert owners(apps) == {model: {"diogo"} for model in ROOTS}
    assert made.is_superuser and not made.has_usable_password()
    call_command("ensure_superuser")
    made.refresh_from_db()
    assert made.check_password("senha-sintetica-longa")
