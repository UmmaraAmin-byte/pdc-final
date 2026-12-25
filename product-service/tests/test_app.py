import os

os.environ["DATABASE_URL"] = "sqlite:///test_products.db"

import pytest

from app import Base, app, engine


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return app.test_client()


def add_product(client, stock=5):
    response = client.post("/products", json={"name": "Mouse", "price": 1500, "stock": stock})
    assert response.status_code == 201
    return response.get_json()["id"]


def test_health(client):
    assert client.get("/health").status_code == 200


def test_create_and_list_products(client):
    add_product(client)
    assert client.get("/products").get_json()[0]["name"] == "Mouse"


def test_invalid_price_rejected(client):
    response = client.post("/products", json={"name": "Mouse", "price": "abc", "stock": 1})
    assert response.status_code == 400


def test_reserve_reduces_stock(client):
    pid = add_product(client)
    response = client.post(f"/products/{pid}/reserve", json={"quantity": 2})
    assert response.get_json()["stock"] == 3


def test_cannot_reserve_more_than_stock(client):
    pid = add_product(client, stock=1)
    assert client.post(f"/products/{pid}/reserve", json={"quantity": 2}).status_code == 409
    assert client.get(f"/products/{pid}").get_json()["stock"] == 1


def test_missing_product_returns_404(client):
    assert client.get("/products/999").status_code == 404
