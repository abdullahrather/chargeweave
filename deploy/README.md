# Running it on your own server

This starts everything on one Linux server: the website, the API, two gateways for the charging stations, load management, the planner and PostgreSQL. [Caddy](https://caddyserver.com) stands in front and gets TLS certificates by itself.

Chargeweave is early software. It has been tested with simulators and charger software by others, but not in a network in operation.

## What you need

- a server with Docker, reachable from the internet on the ports 80 and 443
- a domain, with DNS records to that server for `charging.example`, `api.charging.example` and `stations.charging.example`
- a mail server that takes your emails, with STARTTLS

## Start

```sh
git clone https://github.com/abdullahrather/chargeweave && cd chargeweave/deploy
cp example.env .env && chmod 600 .env   # then fill it in
docker compose up -d
```

- The website is at `https://charging.example`. Sign up there.
- Stations connect to `wss://stations.charging.example/ocpp/<organisation id>/<identity>`. The page of a station shows the address.
- Programs and the apps use the API at `https://api.charging.example`.

`docker compose logs -f server` shows what the API does. The other processes are `gateway`, `balancer`, `planner` and `web`.

## A new version

Write its number into `.env` as `VERSION`, then:

```sh
git pull
docker compose pull && docker compose up -d
```

`migrate` updates the tables first. The gateways restart one after the other or together, depending on Docker; stations connect again by themselves, and the sessions go on. Going back to an older version isn't supported once the tables have changed, so make a backup first.
