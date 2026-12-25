#!/bin/bash
# Checks the site twice a second during a deployment and reports any downtime.
url=${TARGET:-http://$(minikube ip):30080}/health
log=$(mktemp)
image() { kubectl -n pdc-shop get deployment frontend -o jsonpath='{.spec.template.spec.containers[0].image}'; }
before=$(image); last=""; done_checks=0
echo "Current image: $before"
echo "Watching the site. Waiting for a new version (up to 20 minutes)..."
end=$(( $(date +%s) + 1200 ))
while [ "$(date +%s)" -lt "$end" ] && [ "$done_checks" -lt 10 ]; do
    reply=$(curl -s -m 5 -w ' HTTP%{http_code}' "$url")
    code=${reply##*HTTP}
    version=$(sed -n 's/.*"version":"\([^"]*\)".*/\1/p' <<< "$reply")
    echo "$code ${version:-none}" >> "$log"
    if [ "$code $version" != "$last" ]; then
        echo "$(date +%T)  HTTP $code  version ${version:-none}"
        last="$code $version"
    fi
    n=$((n + 1))
    if [ $((n % 10)) = 0 ] && [ "$(image)" != "$before" ] &&
        kubectl -n pdc-shop rollout status deployment/frontend --timeout=1s >/dev/null 2>&1; then
        done_checks=$((done_checks + 5))
    fi
    sleep 0.5
done
after=$(image)
[ "$after" = "$before" ] && echo "No new version was deployed while this was running."
echo; echo "===== Result ====="
echo "Before: $before"; echo "After : $after"
echo "Checks by HTTP status and version (200 = working):"
sort "$log" | uniq -c
echo; kubectl -n pdc-shop rollout history deployment/frontend
kubectl -n pdc-shop get pods -l app=frontend
rm -f "$log"
