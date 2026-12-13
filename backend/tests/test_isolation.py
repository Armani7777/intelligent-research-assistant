"""FR-01: user B can neither see nor change user A's projects by guessed ids. Extended in every phase."""

import pytest

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice_project(alice, client_for):
    return client_for(alice).post("/api/v1/projects", {"title": "Alice secret"}, format="json").data["id"]


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("get", "/api/v1/projects/{id}", None),
        ("patch", "/api/v1/projects/{id}", {"title": "pwned"}),
        ("post", "/api/v1/projects/{id}/archive", None),
        ("post", "/api/v1/projects/{id}/restore", None),
    ],
)
def test_foreign_project_is_404(bob, client_for, alice_project, method, path, body):
    c = client_for(bob)
    r = getattr(c, method)(path.format(id=alice_project), body, format="json")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_foreign_projects_not_listed(alice, bob, client_for, alice_project):
    assert client_for(bob).get("/api/v1/projects").data["results"] == []
    assert client_for(bob).get("/api/v1/projects?status=archived").data["results"] == []
    assert client_for(alice).get(f"/api/v1/projects/{alice_project}").data["title"] == "Alice secret"
