import uuid

import pytest

from apps.projects.models import Project

pytestmark = pytest.mark.django_db


def test_create_list_get_patch(alice, client_for):
    c = client_for(alice)
    r = c.post("/api/v1/projects", {"title": "  Thesis  ", "question": "Q?"}, format="json")
    assert r.status_code == 201
    pid = r.data["id"]
    assert r.data["title"] == "Thesis" and r.data["status"] == "active"
    assert [p["id"] for p in c.get("/api/v1/projects").data["results"]] == [pid]
    r = c.patch(f"/api/v1/projects/{pid}", {"description": "D"}, format="json")
    assert r.status_code == 200 and r.data["description"] == "D"
    assert c.get(f"/api/v1/projects/{pid}").data["question"] == "Q?"


def test_validation_errors_use_envelope(alice, client_for):
    r = client_for(alice).post("/api/v1/projects", {"title": ""}, format="json")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "validation_error"
    assert "title" in r.json()["error"]["fields"]


def test_status_is_read_only(alice, client_for):
    c = client_for(alice)
    pid = c.post("/api/v1/projects", {"title": "T"}, format="json").data["id"]
    c.patch(f"/api/v1/projects/{pid}", {"status": "archived"}, format="json")
    assert Project.objects.get(pk=pid).status == "active"


def test_archive_restore_idempotent_and_filters(alice, client_for):
    c = client_for(alice)
    pid = c.post("/api/v1/projects", {"title": "T"}, format="json").data["id"]
    for _ in range(2):
        r = c.post(f"/api/v1/projects/{pid}/archive")
        assert r.status_code == 200 and r.data["status"] == "archived" and r.data["archived_at"]
    assert c.get("/api/v1/projects").data["results"] == []
    assert len(c.get("/api/v1/projects?status=archived").data["results"]) == 1
    r = c.post(f"/api/v1/projects/{pid}/restore")
    assert r.data["status"] == "active" and r.data["archived_at"] is None


def test_no_delete_endpoint(alice, client_for):
    c = client_for(alice)
    pid = c.post("/api/v1/projects", {"title": "T"}, format="json").data["id"]
    assert c.delete(f"/api/v1/projects/{pid}").status_code == 405
    assert Project.objects.filter(pk=pid).exists()


def test_unknown_and_malformed_ids_are_404(alice, client_for):
    c = client_for(alice)
    assert c.get(f"/api/v1/projects/{uuid.uuid4()}").status_code == 404
    assert c.get("/api/v1/projects/not-a-uuid").status_code == 404


def test_anonymous_is_rejected():
    from rest_framework.test import APIClient

    r = APIClient().get("/api/v1/projects")
    assert r.status_code == 403 and r.json()["error"]["code"] == "not_authenticated"


def test_pagination(alice, client_for):
    c = client_for(alice)
    for i in range(30):
        c.post("/api/v1/projects", {"title": f"P{i}"}, format="json")
    first = c.get("/api/v1/projects?page_size=20").data
    assert len(first["results"]) == 20 and first["next"]
    second = c.get(first["next"]).data
    assert len(second["results"]) == 10
    assert not {p["id"] for p in first["results"]} & {p["id"] for p in second["results"]}
