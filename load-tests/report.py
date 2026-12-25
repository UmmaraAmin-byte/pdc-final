"""Prints one table from the Locust results of compare.sh."""
import csv
from pathlib import Path

RUNS = [
    ("Normal load, 1 pod", "1-normal-one-pod"),
    ("Normal load, autoscaled", "3-normal-autoscaled"),
    ("Heavy load, 1 pod", "2-heavy-one-pod"),
    ("Heavy load, autoscaled", "5-heavy-autoscaled"),
]
results = Path(__file__).parent / "results"

print("===== PERFORMANCE COMPARISON =====")
print(f"{'Test':<25}{'Pods':>6}{'Requests':>10}{'Failed':>8}{'Req/s':>8}{'Avg ms':>8}{'95% ms':>8}")
for title, folder in RUNS:
    with open(results / folder / "locust_stats.csv", newline="") as f:
        total = next(row for row in csv.DictReader(f) if row["Name"] == "Aggregated")
    lines = (results / folder / "scaling.txt").read_text().splitlines()[1:]
    pods = [int(p[3]) for p in (line.split() for line in lines) if len(p) > 3 and p[3].isdigit()]
    pod_range = "?" if not pods else str(pods[0]) if min(pods) == max(pods) else f"{min(pods)}-{max(pods)}"
    print(
        f"{title:<25}{pod_range:>6}{total['Request Count']:>10}{total['Failure Count']:>8}"
        f"{float(total['Requests/s']):>8.1f}{float(total['Average Response Time']):>8.0f}"
        f"{float(total['95%']):>8.0f}"
    )
