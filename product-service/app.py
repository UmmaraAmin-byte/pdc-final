"""Product service: manages products and their stock."""
import os
import time

from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics
from sqlalchemy import Column, Float, Integer, String, create_engine, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///products.db")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(bind=engine)
Base = declarative_base()


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    price = Column(Float, nullable=False)
    stock = Column(Integer, nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "price": self.price, "stock": self.stock}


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
    return jsonify(status="ok", service="product-service")


@app.get("/ready")
def ready():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return jsonify(status="ready")
    except SQLAlchemyError:
        return jsonify(status="database unavailable"), 503


@app.get("/products")
def list_products():
    with Session() as db:
        return jsonify([p.to_dict() for p in db.query(Product).order_by(Product.id)])


@app.get("/products/<int:product_id>")
def get_product(product_id):
    with Session() as db:
        product = db.get(Product, product_id)
        if product is None:
            return jsonify(error="Product not found"), 404
        return jsonify(product.to_dict())


@app.post("/products")
def create_product():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    try:
        price, stock = float(data.get("price")), int(data.get("stock"))
    except (TypeError, ValueError):
        return jsonify(error="Price and stock must be numbers"), 400
    if not name or not 0 < price < 1e9 or not 0 <= stock < 1e9:
        return jsonify(error="A name, positive price and valid stock are required"), 400
    with Session() as db:
        product = Product(name=name, price=price, stock=stock)
        db.add(product)
        db.commit()
        return jsonify(product.to_dict()), 201


@app.post("/products/<int:product_id>/reserve")
def reserve(product_id):
    """Reduce stock in one atomic UPDATE, so parallel orders cannot oversell."""
    data = request.get_json(silent=True) or {}
    quantity = data.get("quantity")
    if type(quantity) is not int or quantity < 1:
        return jsonify(error="Quantity must be a positive whole number"), 400
    with Session() as db:
        result = db.execute(
            update(Product)
            .where(Product.id == product_id, Product.stock >= quantity)
            .values(stock=Product.stock - quantity)
        )
        db.commit()
        product = db.get(Product, product_id)
        if product is None:
            return jsonify(error="Product not found"), 404
        if result.rowcount == 0:
            return jsonify(error="Not enough stock"), 409
        return jsonify(product.to_dict())
