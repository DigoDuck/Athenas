import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models.signals import pre_save
from django.test import Client

TEST_USER = "estudante"


def _test_owner(sender, instance, raw=False, **kwargs):
    # Tests written before D-046 create rows without an owner; they belong to the signed-in test
    # account, so `tests/acceptance/` runs unchanged. Code under test that forgets the owner is
    # caught by backend/tests/test_owner_isolation.py, which acts as a second account.
    if not raw and "owner" in {f.name for f in sender._meta.concrete_fields}:
        if instance.owner_id is None:
            instance.owner = get_user_model().objects.get_or_create(username=TEST_USER)[0]


pre_save.connect(_test_owner, dispatch_uid="conftest-test-owner")


@pytest.fixture
def owner(db):
    """The test account: the owner of rows made without one, and who `client` signs in as."""
    return get_user_model().objects.get_or_create(username=TEST_USER)[0]


@pytest.fixture
def client(owner):
    """pytest-django's client, signed in: all but health and auth need a login (D-044)."""
    signed_in = Client()
    signed_in.force_login(owner)
    return signed_in


@pytest.fixture(autouse=True)
def _fresh_cache():
    """The login lock counts failures in the cache (docs/plan-login.md 3.5); no test inherits them."""
    cache.clear()
