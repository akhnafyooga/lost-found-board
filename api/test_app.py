"""API contract tests. Run with:  cd api && pip install -r requirements-dev.txt && pytest -v"""

import pytest

from app import create_app

VALID = {"kind": "found", "title": "blue umbrella", "location": "Library desk", "observed_date": "2026-12-01"}


@pytest.fixture
def client(tmp_path):
    return create_app(str(tmp_path / "test.db")).test_client()


def create(client, **overrides):
    return client.post("/api/listings", json={**VALID, **overrides})


def test_list_is_empty_at_start(client):
    res = client.get("/api/listings")
    assert res.status_code == 200
    assert res.get_json() == []


def test_create_returns_201_with_id_and_open_status(client):
    res = create(client)
    assert res.status_code == 201
    body = res.get_json()
    assert body["id"] and body["status"] == "open"
    assert client.get("/api/listings").get_json()[0]["id"] == body["id"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": ""},
        {"title": "   "},
        {"title": None},
        {"kind": "stolen"},
        {"location": ""},
        {"observed_date": "01-12-2026"},
        {"observed_date": "2026-13-01"},
    ],
)
def test_create_rejects_invalid_fields_and_saves_nothing(client, overrides):
    res = create(client, **overrides)
    assert res.status_code == 400
    assert "error" in res.get_json()
    assert client.get("/api/listings").get_json() == []


def test_create_rejects_non_json(client):
    res = client.post("/api/listings", data="hello", content_type="text/plain")
    assert res.status_code == 400


def test_patch_location_and_status(client):
    listing_id = create(client).get_json()["id"]
    res = client.patch(f"/api/listings/{listing_id}", json={"location": "Main gate"})
    assert res.status_code == 200 and res.get_json()["location"] == "Main gate"
    res = client.patch(f"/api/listings/{listing_id}", json={"status": "resolved"})
    assert res.status_code == 200 and res.get_json()["status"] == "resolved"


@pytest.mark.parametrize("body", [{"status": "lost"}, {"location": ""}, {"kind": "lost"}, {}])
def test_patch_invalid_value_returns_400(client, body):
    listing_id = create(client).get_json()["id"]
    assert client.patch(f"/api/listings/{listing_id}", json=body).status_code == 400


def test_patch_unknown_id_returns_404(client):
    assert client.patch("/api/listings/does-not-exist", json={"status": "resolved"}).status_code == 404


def test_delete_then_update_returns_404(client):
    listing_id = create(client).get_json()["id"]
    res = client.delete(f"/api/listings/{listing_id}")
    assert res.status_code == 204 and res.data == b""
    assert client.patch(f"/api/listings/{listing_id}", json={"status": "resolved"}).status_code == 404
    assert client.delete(f"/api/listings/{listing_id}").status_code == 404


def test_data_survives_a_new_app_instance(tmp_path):
    db = str(tmp_path / "persist.db")
    listing_id = create(create_app(db).test_client()).get_json()["id"]
    listings = create_app(db).test_client().get("/api/listings").get_json()
    assert [item["id"] for item in listings] == [listing_id]


def test_sql_injection_text_is_stored_literally(client):
    title = "x'); DROP TABLE listings; --"
    assert create(client, title=title).status_code == 201
    assert client.get("/api/listings").get_json()[0]["title"] == title
