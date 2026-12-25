"""Waits until Prometheus is collecting metrics from all four shop services."""
import json
import subprocess
import sys
import time

EXPECTED = {"frontend", "user-service", "product-service", "order-service"}
URL = (
    "/api/v1/namespaces/monitoring/services/prometheus-kube-prometheus-prometheus:9090"
    "/proxy/api/v1/query?query=up%7Bnamespace%3D%22pdc-shop%22%7D"
)

healthy = set()
for _ in range(30):
    reply = subprocess.run(["kubectl", "get", "--raw", URL], capture_output=True, text=True)
    if reply.returncode == 0:
        results = json.loads(reply.stdout)["data"]["result"]
        healthy = {r["metric"].get("service") for r in results if r["value"][1] == "1"}
        if EXPECTED <= healthy:
            print("Prometheus is monitoring:", ", ".join(sorted(EXPECTED)))
            sys.exit(0)
    time.sleep(10)
sys.exit(f"Prometheus is not collecting from: {sorted(EXPECTED - healthy)} {reply.stderr}")
