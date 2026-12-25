from unittest.mock import Mock, patch

import pytest
import requests

from app import app


@pytest.fixture
def client():
    return app.test_client()


def test_health(client):
    assert client.get("/health").status_code == 200


@patch("app.requests.get", side_effect=requests.ConnectionError)
def test_home_loads_when_services_are_down(_get, client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"PDC Shop" in response.data


@patch("app.requests.post", return_value=Mock(status_code=201))
def test_add_user_shows_success(_post, client):
    response = client.post("/users", data={"name": "Ali", "email": "ali@test.com"})
    assert response.status_code == 302
    assert "message=" in response.location


@patch("app.requests.post", return_value=Mock(status_code=409, json=lambda: {"error": "Not enough stock"}))
def test_failed_order_shows_error(_post, client):
    response = client.post("/orders", data={"user_id": 1, "product_id": 1, "quantity": 9})
    assert "error=" in response.location
