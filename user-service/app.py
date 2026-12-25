"""User service: registers and returns shop users."""
import os
import time

from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics
from sqlalchemy import Column, Integer, String, create_engine, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///users.db")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    email = Column(String(120), nullable=False, unique=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "email": self.email}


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
    return jsonify(status="ok", service="user-service")


@app.get("/ready")
def ready():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return jsonify(status="ready")
    except SQLAlchemyError:
        return jsonify(status="database unavailable"), 503


@app.get("/users")
def list_users():
    with Session() as db:
        return jsonify([u.to_dict() for u in db.query(User).order_by(User.id)])


@app.get("/users/<int:user_id>")
def get_user(user_id):
    with Session() as db:
        user = db.get(User, user_id)
        if user is None:
            return jsonify(error="User not found"), 404
        return jsonify(user.to_dict())


@app.post("/users")
def create_user():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    if not name or "@" not in email:
        return jsonify(error="A name and a valid email are required"), 400
    with Session() as db:
        user = User(name=name, email=email)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return jsonify(error="Email already registered"), 409
        return jsonify(user.to_dict()), 201
