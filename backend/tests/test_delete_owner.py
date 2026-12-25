"""Deleting one person's data on request (D-057, docs/plan-login.md 3.4). Written by the agent."""

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from organization.owners import owner_counts
from test_owner_isolation import study_setup

pytestmark = pytest.mark.django_db


def test_deleting_one_person_leaves_everyone_else_untouched():
    ana = study_setup("ana")["user"]
    bruno = study_setup("bruno")["user"]
    before = owner_counts(bruno)
    anas = owner_counts(ana)
    assert {"content.ReviewLog", "activity.SessionEvent"} <= anas.keys()  # history goes too

    call_command("delete_owner", "ana")  # without --confirm it only lists
    assert owner_counts(ana) == anas

    call_command("delete_owner", "ana", "--confirm")
    assert not get_user_model().objects.filter(username="ana").exists()
    assert owner_counts(ana) == {}
    assert owner_counts(bruno) == before


def test_the_admins_log_does_not_keep_the_username(admin_client):
    for name in ("ana", "bruno"):  # as Diogo makes them, with the password disabled
        admin_client.post("/admin/auth/user/add/", {"username": name, "usable_password": "false"})
    assert set(LogEntry.objects.values_list("object_repr", flat=True)) == {"ana", "bruno"}

    call_command("delete_owner", "ana", "--confirm")

    assert set(LogEntry.objects.values_list("object_repr", flat=True)) == {"bruno"}


def test_a_superuser_or_an_unknown_name_is_refused():
    get_user_model().objects.create_superuser("diogo", password="senha-sintetica-longa")
    with pytest.raises(CommandError, match="superuser"):
        call_command("delete_owner", "diogo", "--confirm")
    with pytest.raises(CommandError, match="No account"):
        call_command("delete_owner", "ninguem")
