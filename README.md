# Chargeweave

[![CI](https://github.com/abdullahrather/chargeweave/actions/workflows/ci.yml/badge.svg)](https://github.com/abdullahrather/chargeweave/actions/workflows/ci.yml)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)

An open-source platform for running electric-car charging networks: from the messages a charger sends to the invoice a driver gets, with an energy engine that decides how much power each car gets and when.

**Status: early development.** The groundwork is here: the API server, the website and the local set-up. It can't manage chargers yet.

## Run it locally

You need Docker, and Node.js 24 for the website. No paid service is needed.

```sh
docker compose up -d
curl localhost:8400/healthz   # {"database":"ok"}

cd web
npm ci
npm run dev                   # http://localhost:3000, in English and German
```

## What's where

| Folder | What |
|---|---|
| `api/` | the API contract (OpenAPI 3.1); the server's types are generated from it |
| `server/` | the API server, in Go with PostgreSQL |
| `web/` | the website, in Next.js and TypeScript |

## Settings

The server reads its settings from the environment.

| Variable | Meaning | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | required |
| `ADDR` | where the server listens | `:8400` |

## Checks

```sh
cd server && go generate ./... && go vet ./... && golangci-lint run && go test ./...
cd web && npm run lint && npm run typecheck && npm test && npm run build
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security problems go through [SECURITY.md](SECURITY.md).

## Licence

[AGPL-3.0](LICENSE). You may use, study, change and share it. If you run a changed version for others over a network, you must offer them its source code.
