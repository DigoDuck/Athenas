"""First access and recovery by a one-time link (D-057, docs/plan-login.md 3.2).

Written by the agent; `tests/acceptance/` stays Diogo's.
"""

import json
import re
from datetime import datetime, timedelta

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.test import Client

pytestmark = pytest.mark.django_db

PASSWORD = "senha-sintetica-longa"


@pytest.fixture
def ana(django_user_model):
    return django_user_model.objects.create_user("ana")  # no usable password, as Diogo makes it


def link_for(django_user_model, user):
    """The link the admin action shows Diogo, split into uid and token."""
    diogo = django_user_model.objects.create_superuser("diogo", password=PASSWORD)
    admin = Client()
    admin.force_login(diogo)
    body = {"action": "make_access_link", "_selected_action": [user.pk]}
    page = admin.post("/admin/auth/user/", body, follow=True).content.decode()
    uid, token = re.search(r"Link de ana: https?://[^/]+/#/acesso/([^/]+)/([^<\s]+)", page).groups()
    return {"uid": uid, "token": token}


def browser():
    client = Client(enforce_csrf_checks=True)
    client.get("/api/auth/me/")
    return client


def access(client, body):
    token = client.cookies["csrftoken"].value
    return client.post(
        "/api/auth/access/",
        json.dumps(body),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
    )


def test_the_link_shows_the_username_then_sets_the_password_once(ana, django_user_model):
    link = link_for(django_user_model, ana)
    client = browser()
    assert access(client, link).json() == {"username": "ana"}

    weak = access(client, {**link, "password": "123"})
    assert weak.status_code == 400
    assert "senha" in weak.json()["detail"].lower()
    ana.refresh_from_db()
    assert not ana.has_usable_password()

    assert access(client, {**link, "password": PASSWORD}).status_code == 200
    assert client.get("/api/auth/me/").json() == {"username": "ana"}
    again = access(browser(), {**link, "password": "outra-senha-sintetica"})
    assert again.status_code == 400
    assert again.json() == {"detail": "Este link não vale mais. Peça um novo ao Diogo."}


def test_an_altered_expired_or_inactive_link_is_refused(ana, django_user_model, monkeypatch):
    link = link_for(django_user_model, ana)
    assert access(browser(), {**link, "token": link["token"][:-1] + "x"}).status_code == 400
    assert access(browser(), {**link, "uid": "bm9wZQ"}).status_code == 400

    later = datetime.now() + timedelta(days=2, minutes=1)
    with monkeypatch.context() as patch:
        patch.setattr(default_token_generator, "_now", lambda: later)
        assert access(browser(), link).status_code == 400

    ana.is_active = False
    ana.save()
    assert access(browser(), link).status_code == 400


def test_signing_in_kills_an_older_link(ana, django_user_model):
    ana.set_password(PASSWORD)
    ana.save()
    link = link_for(django_user_model, ana)
    client = browser()
    body = json.dumps({"username": "ana", "password": PASSWORD})
    token = client.cookies["csrftoken"].value
    signed = client.post(
        "/api/auth/login/", body, content_type="application/json", HTTP_X_CSRFTOKEN=token
    )
    assert signed.status_code == 200
    assert access(browser(), link).status_code == 400


def test_the_link_endpoint_checks_csrf(ana, django_user_model):
    link = link_for(django_user_model, ana)
    no_token = Client(enforce_csrf_checks=True).post(
        "/api/auth/access/", json.dumps(link), content_type="application/json"
    )
    assert no_token.status_code == 403
