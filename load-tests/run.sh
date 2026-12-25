#!/bin/bash
# Usage: load-tests/run.sh NAME ["users:seconds users:seconds ..."]
# Generates load and records how the autoscaler reacts. Results go to load-tests/results/NAME.
set -u
cd "$(dirname "$0")"
name=${1:-autoscaling}
export STEPS=${2:-"5:60 15:90 30:150"}
cooldown=${COOLDOWN:-180}
target=${TARGET:-http://$(minikube ip):30080}
out=results/$name
mkdir -p "$out"

echo "Target: $target   Steps (users:seconds): $STEPS"
docker rm -f shop-load >/dev/null 2>&1
docker run -d --name shop-load --network host --cpus 0.5 --user "$(id -u):$(id -g)" \
    -e STEPS -e HOME=/tmp -v "$PWD:/load" -w /load locustio/locust \
    -f locustfile.py --headless --host "$target" --csv "$out/locust" --html "$out/report.html" >/dev/null || exit 1

start=$(date +%s)
finished=0
printf '%-9s %-9s %-14s %-10s %s\n' TIME PHASE CPU/TARGET PODS WANTED | tee "$out/scaling.txt"
while true; do
    now=$(( $(date +%s) - start ))
    phase=load
    if [ "$(docker inspect -f '{{.State.Running}}' shop-load)" != true ]; then
        [ "$finished" = 0 ] && finished=$now
        phase=cooldown
        [ $((now - finished)) -ge "$cooldown" ] && break
    fi
    read -r cpu pods wanted < <(kubectl -n pdc-shop get hpa frontend --no-headers -o custom-columns=\
C:.status.currentMetrics[0].resource.current.averageUtilization,P:.status.currentReplicas,W:.status.desiredReplicas)
    printf '%-9s %-9s %-14s %-10s %s\n' "${now}s" "$phase" "${cpu}%/50%" "$pods" "$wanted" | tee -a "$out/scaling.txt"
    sleep 15
done

echo; echo "===== Autoscaler events ====="
kubectl -n pdc-shop describe hpa frontend | grep -E "SuccessfulRescale" | tee "$out/events.txt"
echo; echo "===== Performance ====="
docker logs shop-load 2>&1 | tail -30 | tee "$out/summary.txt"
docker rm shop-load >/dev/null
echo "Saved in load-tests/$out"
