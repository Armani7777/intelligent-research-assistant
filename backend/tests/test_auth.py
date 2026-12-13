import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User, Workspace

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db


def csrf_client() -> APIClient:
    c = APIClient(enforce_csrf_checks=True)
    r = c.get("/api/v1/auth/csrf")
    assert r.status_code == 204
    c.credentials(HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)
    return c


def test_register_creates_user_workspace_and_session():
    c = csrf_client()
    r = c.post(
        "/api/v1/auth/register", {"email": "New@Example.org", "password": PASSWORD, "display_name": "N"}, format="json"
    )
    assert r.status_code == 201, r.content
    assert r.data["email"] == "new@example.org"
    assert Workspace.objects.filter(owner__email="new@example.org").count() == 1
    assert c.get("/api/v1/auth/me").status_code == 200


def test_register_requires_csrf():
    c = APIClient(enforce_csrf_checks=True)
    r = c.post("/api/v1/auth/register", {"email": "x@example.org", "password": PASSWORD}, format="json")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"
    assert not User.objects.filter(email="x@example.org").exists()


def test_register_rejects_duplicate_email_and_weak_password(alice):
    c = csrf_client()
    r = c.post("/api/v1/auth/register", {"email": "ALICE@example.org", "password": "123"}, format="json")
    assert r.status_code == 400
    err = r.json()["error"]
    assert err["code"] == "validation_error"
    assert "email" in err["fields"]
    assert err["request_id"]


def test_weak_password_rejected():
    c = csrf_client()
    r = c.post("/api/v1/auth/register", {"email": "w@example.org", "password": "password1"}, format="json")
    assert r.status_code == 400
    assert "password" in r.json()["error"]["fields"]


def test_login_logout_cycle(alice):
    c = csrf_client()
    r = c.post("/api/v1/auth/login", {"email": "Alice@example.org", "password": PASSWORD}, format="json")
    assert r.status_code == 200
    assert r.data["workspace_id"] == str(alice.workspace.id)
    # Django rotates the CSRF token on login: refresh it like the SPA does.
    c.credentials(HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)
    assert c.post("/api/v1/auth/logout").status_code == 204
    r = c.get("/api/v1/auth/me")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "not_authenticated"


def test_login_failure_does_not_reveal_which_part_is_wrong(alice):
    c = csrf_client()
    a = c.post("/api/v1/auth/login", {"email": "alice@example.org", "password": "wrong-password-1"}, format="json")
    b = c.post("/api/v1/auth/login", {"email": "nobody@example.org", "password": "wrong-password-1"}, format="json")
    assert a.status_code == b.status_code == 400
    assert a.json()["error"]["code"] == b.json()["error"]["code"] == "invalid_credentials"
    assert a.json()["error"]["message"] == b.json()["error"]["message"]


def test_login_is_throttled(alice, settings):
    c = csrf_client()
    codes = [
        c.post("/api/v1/auth/login", {"email": "a@b.org", "password": "x"}, format="json").status_code
        for _ in range(12)
    ]
    assert 429 in codes


def test_authenticated_unsafe_request_requires_csrf(alice):
    c = APIClient(enforce_csrf_checks=True)
    c.login(email="alice@example.org", password=PASSWORD)
    r = c.post("/api/v1/projects", {"title": "x"}, format="json")
    assert r.status_code == 403


def test_request_id_is_echoed_or_generated():
    c = APIClient()
    assert c.get("/health/live", HTTP_X_REQUEST_ID="abcdef12-test").headers["X-Request-ID"] == "abcdef12-test"
    generated = c.get("/health/live", HTTP_X_REQUEST_ID="bad id!").headers["X-Request-ID"]
    assert generated != "bad id!" and len(generated) == 32


def test_health_ready_checks_database():
    r = APIClient().get("/health/ready")
    assert r.status_code == 200 and r.json()["database"] == "ok"


def test_openapi_schema_is_served():
    r = APIClient().get("/api/v1/schema", HTTP_ACCEPT="application/vnd.oai.openapi+json")
    assert r.status_code == 200
    assert b"/api/v1/projects/{id}/archive" in r.content
