import os

os.environ["DATABASE_URL"] = "sqlite:///test_users.db"

import pytest

from app import Base, app, engine


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return app.test_client()


def test_health(client):
    assert client.get("/health").status_code == 200


def test_ready_checks_database(client):
    assert client.get("/ready").status_code == 200


def test_create_and_get_user(client):
    created = client.post("/users", json={"name": "Ali", "email": "ali@test.com"})
    assert created.status_code == 201
    found = client.get(f"/users/{created.get_json()['id']}")
    assert found.get_json()["name"] == "Ali"


def test_invalid_email_rejected(client):
    assert client.post("/users", json={"name": "Ali", "email": "bad"}).status_code == 400


def test_duplicate_email_rejected(client):
    user = {"name": "Ali", "email": "ali@test.com"}
    client.post("/users", json=user)
    assert client.post("/users", json=user).status_code == 409


def test_missing_user_returns_404(client):
    assert client.get("/users/999").status_code == 404
