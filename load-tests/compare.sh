#!/bin/bash
# Compares performance without scaling (1 frontend pod) and with autoscaling (2 to 5 pods).
set -u
cd "$(dirname "$0")"
normal="10:60"       # 10 customers
heavy="40:120"       # 40 customers
limits() { kubectl -n pdc-shop patch hpa frontend --type merge -p "{\"spec\":{\"minReplicas\":$1,\"maxReplicas\":$2}}"; }
trap 'limits 2 5 >/dev/null' EXIT
pods_become() {
    for _ in $(seq 40); do
        [ "$(kubectl -n pdc-shop get pods -l app=frontend --no-headers 2>/dev/null | wc -l)" = "$1" ] && break
        sleep 5
    done
    kubectl -n pdc-shop rollout status deployment/frontend --timeout=180s
}
run() { echo; echo "######## $1 ########"; COOLDOWN=0 ./run.sh "$1" "$2" | sed '/Autoscaler events/,$d'; }

echo "=== PART 1: scaling OFF, 1 pod ==="
limits 1 1; pods_become 1
run 1-normal-one-pod "$normal"
run 2-heavy-one-pod "$heavy"

echo; echo "=== PART 2: autoscaling ON, 2 to 5 pods ==="
limits 2 5; pods_become 2
run 3-normal-autoscaled "$normal"
run 4-warmup "40:150"           # gives the autoscaler time to add pods
run 5-heavy-autoscaled "$heavy" # measured after scaling

echo; python3 report.py | tee results/comparison.txt
