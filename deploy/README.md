# Running it on your own server

This starts everything on one Linux server: the website, the API, two gateways for the charging stations, load management, the planner and PostgreSQL. [Caddy](https://caddyserver.com) stands in front and gets TLS certificates by itself. For Kubernetes there is [a Helm chart](helm/README.md).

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

## Back it up

[backup.yaml](backup.yaml) writes down every change of the database within a moment, and copies all of it once a day. With both, you can go back to any time in the last 14 days. Put this into `.env`, with a folder on another disk, then run `docker compose up -d`:

```sh
COMPOSE_FILE=compose.yaml:backup.yaml
BACKUPS=/mnt/backups/chargeweave
```

Each copy is checked when it is made. The backups use PostgreSQL's own tools. `KEEP_DAYS` changes the 14 days.

Two things are up to you:

- **Take the folder somewhere else too**, or a fire takes the server and its backups. Any program that copies files will do, at any time, such as [restic](https://restic.net), which also encrypts them: `sudo restic -r sftp:you@elsewhere:chargeweave backup /mnt/backups/chargeweave`. The backups themselves aren't encrypted, and they hold everything about your drivers.
- **Keep a copy of `.env`** apart from the backups. Without its `SECRETS_KEY`, the tokens of roaming partners and other secrets in the database can't be read.

### Get it back

```sh
./restore.sh                          # to the last change
./restore.sh '2026-12-24 18:30:00'    # to a time in UTC, such as just before a mistake
```

Everything stops until the database is back. The restored one only takes the place of the old one when it is complete, and the old one is kept beside it; `docker compose exec postgres ls /var/lib/postgresql` shows it as `before-…`, to be deleted when you no longer need it. So there has to be space for both.

On a new server, set everything up as under [Start](#start), with the old `.env` and the folder with the backups, but run `./restore.sh` instead of `docker compose up -d`.

What is lost: without the old disk, what happened in the last moment before it broke. If you go back to an earlier time, everything after it, also payments that Stripe has taken since. Stations send again what the server didn't answer, but not what it had already answered.

On a laptop, a database of 2 GB with 3 million messages of stations was copied in 10 seconds, into 161 MB, and was back after 23, with 300,000 messages from the time after the copy. The log took about 1 kB for each message of a station, and a sixth of that once it is an hour old and compressed.

CI does all this for every change: [drill.py](drill.py) lets simulated stations charge cars, kills the database, deletes it, restores it to the last moment and to an earlier time, and compares every row of every table.

## Watch it

With [watching.yaml](watching.yaml), every process of the server measures itself, and [Grafana](https://grafana.com/oss/grafana/) shows it and sends an email when something is wrong. Put this into `.env`, with a password made like the others, then run `docker compose up -d`:

```sh
COMPOSE_FILE=compose.yaml:backup.yaml:watching.yaml
GRAFANA_PASSWORD=…
ALERTS_TO=you@charging.example
```

![A dashboard in dark colours: 300 stations connected, 166 charging sessions, and charts of the messages of stations, how long they wait for an answer and how late load management is](../docs/screenshots/26-watching.webp)

Grafana listens on the server itself only. From your computer, `ssh -L 3210:localhost:3210 charging.example` brings it to <http://localhost:3210>, with the user `admin`. The password counts from the first start on; change it in Grafana after that.

You get an email when

- a process, or a fifth of the stations, has gone silent
- load management is late, or stations wait too long for answers
- requests fail, errors pile up in the log, or a process has too much to do
- sessions stay without a cost, or webhooks aren't told
- the database hasn't been copied for a day, or changes aren't added to the backups (with [backup.yaml](#back-it-up))

The emails come from `no-reply@` your domain, or from `ALERTS_FROM`. If the whole server is down, nobody sends one, so let something outside look at `https://api.charging.example/healthz` too.

Traces show what a request, a station's message or a round of load management spent its time on: *Explore*, then *Tempo*. One in ten is kept, for a week; `TRACED_SHARE=1` keeps all. Measures stay for 90 days. Neither says who did something or holds card numbers, names or email addresses, only the ids of stations and sites.

You can send all this somewhere else instead, to anything that speaks [OpenTelemetry](https://opentelemetry.io) over HTTP: leave `watching.yaml` out and set `OTEL_EXPORTER_OTLP_ENDPOINT`.

## A new version

Write its number into `.env` as `VERSION`, then:

```sh
git pull
docker compose pull && docker compose up -d
```

`migrate` updates the tables first. The gateways restart one after the other or together, depending on Docker; stations connect again by themselves, and the sessions go on. Going back to an older version isn't supported once the tables have changed, so note the time before you begin: with [backups](#back-it-up), `./restore.sh` brings that moment back, and then the older `VERSION` runs again.
