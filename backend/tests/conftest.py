import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.services import register_user

PASSWORD = "correct-horse-battery-9"  # noqa: S105 - test fixture


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    cache.clear()


@pytest.fixture
def make_user(db):
    def _make(email: str):
        return register_user(email=email, password=PASSWORD)

    return _make


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.org")


@pytest.fixture
def bob(make_user):
    return make_user("bob@example.org")


@pytest.fixture
def client_for():
    def _client(user):
        c = APIClient()
        c.force_authenticate(user)
        return c

    return _client
