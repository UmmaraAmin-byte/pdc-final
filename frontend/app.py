"""Frontend: web page that talks to the user, product and order services."""
import os

import requests
from flask import Flask, jsonify, redirect, render_template, request, url_for
from prometheus_flask_exporter import PrometheusMetrics

USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:5001")
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:5002")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://localhost:5003")
APP_VERSION = os.getenv("APP_VERSION", "1.0")
POD_NAME = os.getenv("HOSTNAME", "local")  # Kubernetes sets this to the pod name
TIMEOUT = 15

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint")


def fetch(url):
    """Return a list from a service, or an empty list if it is down."""
    try:
        response = requests.get(url, timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return []


def send(url, data, success):
    """Post to a service, then return to the home page with the result."""
    try:
        response = requests.post(url, json=data, timeout=TIMEOUT)
        if response.status_code == 201:
            return redirect(url_for("home", message=success))
        error = response.json().get("error", "Request failed")
    except (requests.RequestException, ValueError):
        error = "Service unavailable, please try again"
    return redirect(url_for("home", error=error))


@app.get("/health")
def health():
    return jsonify(status="ok", service="frontend", version=APP_VERSION, pod=POD_NAME)


@app.get("/")
def home():
    return render_template(
        "index.html",
        users=fetch(f"{USER_SERVICE_URL}/users"),
        products=fetch(f"{PRODUCT_SERVICE_URL}/products"),
        orders=fetch(f"{ORDER_SERVICE_URL}/orders"),
        message=request.args.get("message"),
        error=request.args.get("error"),
        version=APP_VERSION,
        pod=POD_NAME,
    )


@app.post("/users")
def add_user():
    return send(f"{USER_SERVICE_URL}/users", request.form.to_dict(), "User registered")


@app.post("/products")
def add_product():
    return send(f"{PRODUCT_SERVICE_URL}/products", request.form.to_dict(), "Product saved")


@app.post("/orders")
def add_order():
    return send(f"{ORDER_SERVICE_URL}/orders", request.form.to_dict(), "Order placed")
