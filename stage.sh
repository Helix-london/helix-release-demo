#!/usr/bin/env bash
set -euo pipefail
image=$1
start() {
  docker rm -f handover >/dev/null 2>&1 || true
  docker run -d --name handover -p 127.0.0.1:18080:8080 -e RELEASE="$1" -e STAGING_CONFIG="$2" "$image" >/dev/null
}
probe() {
  for attempt in {1..8}; do
    if curl -fsS --max-time 2 http://localhost:18080/health > health.json &&
       jq -e --arg release "$1" '.ready and .release == $release' health.json >/dev/null; then
      cat health.json; echo; return 0
    fi
    sleep 1
  done
  return 1
}
deploy() {
  local next=$1 config=$2 previous
  previous=$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' handover | sed -n 's/^RELEASE=//p')
  start "$next" "$config"
  if probe "$next"; then return 0; fi
  echo "Health check failed for $next. Restoring $previous."
  start "$previous" valid
  probe "$previous" || exit 2
  return 1
}
start baseline valid
probe baseline
deploy release-2 valid
if deploy release-3 invalid; then echo 'Fault injection unexpectedly passed'; exit 1; fi
curl -fsS http://localhost:18080/handover | tee result.json
jq -e '.release == "release-2" and .invoice_ready == true' result.json
echo 'Rollback verified by a fresh business request.'
