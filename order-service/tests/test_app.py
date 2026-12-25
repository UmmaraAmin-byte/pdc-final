import os

os.environ["DATABASE_URL"] = "sqlite:///test_orders.db"

from unittest.mock import Mock, patch

import pytest
import requests

from app import Base, app, engine

ORDER = {"user_id": 1, "product_id": 1, "quantity": 2}


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return app.test_client()


def reply(status, body):
    return Mock(status_code=status, json=lambda: body, raise_for_status=lambda: None)


def test_health(client):
    assert client.get("/health").status_code == 200


@patch("app.requests.post", return_value=reply(200, {"name": "Mouse", "price": 1500.0}))
@patch("app.requests.get", return_value=reply(200, {"name": "Ali"}))
def test_create_order_calculates_total(_get, _post, client):
    response = client.post("/orders", json=ORDER)
    assert response.status_code == 201
    assert response.get_json()["total"] == 3000.0
    assert len(client.get("/orders").get_json()) == 1


@patch("app.requests.get", return_value=reply(404, {}))
def test_unknown_user_rejected(_get, client):
    assert client.post("/orders", json=ORDER).status_code == 404


@patch("app.requests.post", return_value=reply(409, {"error": "Not enough stock"}))
@patch("app.requests.get", return_value=reply(200, {"name": "Ali"}))
def test_out_of_stock_rejected(_get, _post, client):
    assert client.post("/orders", json=ORDER).status_code == 409
    assert client.get("/orders").get_json() == []


@patch("app.requests.get", side_effect=requests.ConnectionError)
def test_service_down_returns_503(_get, client):
    assert client.post("/orders", json=ORDER).status_code == 503


def test_missing_fields_rejected(client):
    assert client.post("/orders", json={}).status_code == 400
