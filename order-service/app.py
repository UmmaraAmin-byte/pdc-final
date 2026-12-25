"""Order service: checks the user, reserves stock, then stores the order."""
import os
import time

import requests
from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics
from sqlalchemy import Column, Float, Integer, String, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///orders.db")
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:5001")
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:5002")
TIMEOUT = 5

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(bind=engine)
Base = declarative_base()


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    user_name = Column(String(80), nullable=False)
    product_name = Column(String(80), nullable=False)
    quantity = Column(Integer, nullable=False)
    total = Column(Float, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "user_name": self.user_name,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "total": self.total,
        }


def init_db(retries=15, delay=2):
    """Create tables, waiting for the database if it is still starting."""
    for attempt in range(retries):
        try:
            Base.metadata.create_all(engine)
            return
        except SQLAlchemyError:
            if attempt == retries - 1:
                raise
            time.sleep(delay)


init_db()
app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")


@app.get("/health")
def health():
    return jsonify(status="ok", service="order-service")


@app.get("/ready")
def ready():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return jsonify(status="ready")
    except SQLAlchemyError:
        return jsonify(status="database unavailable"), 503


@app.get("/orders")
def list_orders():
    with Session() as db:
        return jsonify([o.to_dict() for o in db.query(Order).order_by(Order.id)])


@app.post("/orders")
def create_order():
    data = request.get_json(silent=True) or {}
    try:
        user_id = int(data.get("user_id"))
        product_id = int(data.get("product_id"))
        quantity = int(data.get("quantity"))
    except (TypeError, ValueError):
        return jsonify(error="User, product and quantity are required"), 400
    if quantity < 1:
        return jsonify(error="Quantity must be at least 1"), 400

    try:
        user = requests.get(f"{USER_SERVICE_URL}/users/{user_id}", timeout=TIMEOUT)
        if user.status_code == 404:
            return jsonify(error="User not found"), 404
        user.raise_for_status()

        product = requests.post(
            f"{PRODUCT_SERVICE_URL}/products/{product_id}/reserve",
            json={"quantity": quantity},
            timeout=TIMEOUT,
        )
        if product.status_code in (404, 409):
            return jsonify(product.json()), product.status_code
        product.raise_for_status()
    except requests.RequestException:
        return jsonify(error="A required service is unavailable"), 503

    item = product.json()
    with Session() as db:
        order = Order(
            user_name=user.json()["name"],
            product_name=item["name"],
            quantity=quantity,
            total=round(item["price"] * quantity, 2),
        )
        db.add(order)
        db.commit()
        return jsonify(order.to_dict()), 201
