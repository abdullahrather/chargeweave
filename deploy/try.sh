#!/bin/sh
# Builds the images from this folder's repository, starts everything under localhost and looks
# whether it answers. Needs the ports 80 and 443. Afterwards all of it is gone again.
set -eu
cd "$(dirname "$0")"
if [ -e .env ]; then echo "There is an .env here already, so this might be a real one." >&2; exit 1; fi
images=ghcr.io/abdullahrather/chargeweave
docker build -t "$images-server:try" ../server
docker build -t "$images-web:try" -f ../web/Dockerfile ..

trap 'docker compose down -v; rm .env' EXIT
cat > .env <<SETTINGS
DOMAIN=localhost
VERSION=try
OWNER_PASSWORD=$(openssl rand -hex 24)
APP_PASSWORD=$(openssl rand -hex 24)
SECRETS_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
SMTP_HOST=localhost
COMPOSE_FILE=compose.yaml:watching.yaml
ALERTS_TO=nobody@charging.example
ALERTS_FROM=no-reply@charging.example
GRAFANA_PASSWORD=try
TRACED_SHARE=1
SETTINGS
docker compose up -d

get() { curl -sk --retry 30 --retry-delay 1 --retry-all-errors "$@"; }
check() { echo "$1"; [ "$2" = "$3" ] || { echo "expected $3, got $2" >&2; docker compose logs --tail 50; exit 1; }; }
check 'Only migrate knows the password of the owner' "$(docker compose exec -T server printenv OWNER_PASSWORD)" ''
check 'The API answers' "$(get -f https://api.localhost/healthz)" '{"database":"ok"}'
# The certificate is from Caddy's own authority here, so nobody else trusts it.
check 'The website answers' "$(get -fo /dev/null -w '%{http_code}' https://localhost/en)" 200
check 'Shared links show the picture' "$(get https://localhost/en | grep -c 'og:image" content="https://localhost/')" 1
station=$(get --http1.1 -o /dev/null -w '%{http_code}' -H 'Connection: Upgrade' -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Sec-WebSocket-Protocol: ocpp1.6' https://stations.localhost/ocpp/nobody/nowhere)
check 'The gateway turns away a station it does not know' "$station" 404
check 'Only stations get to the gateway' "$(get -o /dev/null -w '%{http_code}' https://stations.localhost/healthz)" 404

# Prometheus gets the measures every 15 seconds.
inside() { docker compose exec -T prometheus wget -qO- "$@"; }
traces() { inside 'http://tempo:3200/api/search?limit=20' | grep -o 'GET /organisations' | head -1; }
processes() { inside 'http://localhost:9090/api/v1/query?query=count(count+by(job)(chargeweave_tick_delay_seconds_count))' | grep -o '"4"' || true; }
for _ in $(seq 40); do [ -n "$(processes)" ] && break; sleep 1; done
check 'All four processes send measures' "$(processes)" '"4"'
measured=$(inside 'http://localhost:9090/api/v1/query?query=chargeweave_network_gateways' | grep -o '"2"' || true)
check 'The network is measured' "$measured" '"2"'
# They can be found after half a minute or so.
get -o /dev/null https://api.localhost/organisations
for _ in $(seq 60); do [ -n "$(traces)" ] && break; sleep 1; done
check 'Traces arrive' "$(traces)" "GET /organisations"
check 'The dashboard is there' "$(get -o /dev/null -w '%{http_code}' http://admin:try@127.0.0.1:3210/api/dashboards/uid/chargeweave)" 200
check 'So are the alerts' "$(get http://admin:try@127.0.0.1:3210/api/ruler/grafana/api/v1/rules | grep -o 'chargeweave-[a-z]*' | sort -u | wc -l)" 11
