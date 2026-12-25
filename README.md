# PDC Shop

A small microservices shop used to demonstrate a CI/CD pipeline with Jenkins, Docker, Kubernetes, Prometheus and Grafana.

| Service | Port | Purpose |
|---|---|---|
| frontend | 5000 | Web page used by customers |
| user-service | 5001 | Registers users |
| product-service | 5002 | Manages products and stock |
| order-service | 5003 | Places orders by calling the user and product services |
| database | 5432 | PostgreSQL storage |

Every Flask service has `/health` and `/metrics`. Services that use the database also have `/ready`.

## Run the unit tests

From inside a service folder:

    pip install -r requirements-dev.txt
    python -m pytest

## Run the application

    docker compose up --build

Then open http://localhost:5000

## CI/CD pipeline

Every push to `main` triggers Jenkins through a GitHub webhook. The stages are defined in `Jenkinsfile`.
