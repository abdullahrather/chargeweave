# <picture><source media="(prefers-color-scheme: dark)" srcset="brand/logo-on-dark.svg"><img src="brand/logo.svg" width="40" alt=""></picture> Chargeweave

[![CI](https://github.com/abdullahrather/chargeweave/actions/workflows/ci.yml/badge.svg)](https://github.com/abdullahrather/chargeweave/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/abdullahrather/chargeweave)](https://github.com/abdullahrather/chargeweave/releases)
[![Documentation](https://img.shields.io/badge/docs-guides%20and%20results-2350F0)](https://chargeweave.abdullahrather.com/)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/abdullahrather/chargeweave)](https://github.com/abdullahrather/chargeweave/commits/main)

![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

An open-source platform for running electric-car charging networks: from the messages a charger sends to the invoice a driver gets, with an energy engine that decides how much power each car gets and when.

**[Documentation](https://chargeweave.abdullahrather.com)** · [What it does](docs/features.md) · [What was measured](https://chargeweave.abdullahrather.com/results/) · [Run it locally](#run-it-locally)

[![Play the video: Hanover with simulated charging stations on a live map](docs/screenshots/video.webp)](https://chargeweave.abdullahrather.com/#video)

**Status:** every planned part is built and tested, but only with simulated stations and cars, and on one computer. It has never run a real network, and no physical charger has been connected yet. Try it with your own stations before you rely on it.

## What it does

- **Connects stations** over OCPP 1.6, 2.0.1 and 2.1, and shows live on a map what each one does.
- **Shares the power:** cars get what the fuses of a site allow, phase by phase, and every session says why it gets that much.
- **Charges when it's cheap:** a planner uses exchange prices, solar power and a battery, and still has every vehicle ready when it leaves.
- **Takes care of the money:** price lists, guests who pay by card without an account, invoices, and a ledger in double entry.
- **Keeps stations running:** alarms, tickets, spare parts, firmware in waves, and an app for technicians that works without a signal.
- **Answers questions:** analytics and forecasts, and an AI model that looks things up and explains faults with the messages that show them.
- **Works with others:** roaming over OCPI, Plug and Charge for your own cars, an API with an SDK, and webhooks.
- **Fits into a company:** own roles, single sign-on, SCIM, passkeys, an audit log, and organisations that the database itself keeps apart.

[All of it in detail, with pictures](docs/features.md)

| | |
|---|---|
| ![Departures of a depot in dark colours: each van with its battery level, when it leaves, and when it will have enough](docs/screenshots/17-departures.webp) | ![Thirty days of a network: energy, charging sessions, revenue and uptime, and bars for each day](docs/screenshots/27-analytics.webp) |
| ![A report in dark colours about a station that became too hot: what it rests on, each point with the messages that show it, and what isn't known](docs/screenshots/29-why-faulty.webp) | ![Three phones: a checklist, six changes that wait for a connection, and the finished ticket in German and in dark colours](docs/screenshots/25-technician.webp) |

The people, companies and addresses are made up.

## Run it locally

You need Docker, and Node.js 24 for the website. No paid service is needed.

```sh
docker compose up -d
cd web && npm ci && npm run dev   # http://localhost:3000, in English and German
```

Emails don't leave your computer: read them at http://localhost:8027, for example to confirm a new account. No charger at hand? The [simulator](simulator/README.md) is one, or [a whole city](simulator/README.md#a-whole-city) of them. [More about running it](docs/development.md), with all settings and checks. Every [release](https://github.com/abdullahrather/chargeweave/releases/latest) has the Android apps [for drivers](app/README.md#download-it) and [for technicians](technician/README.md#download-it) to download.

## Run it on your own server

[`deploy/`](deploy/README.md) starts everything with ready-made images on one server, with TLS certificates that renew themselves. It can [back itself up](deploy/README.md#back-it-up) all the time and go back to any moment of the last two weeks. If you like, it also [watches itself](deploy/README.md#watch-it): a dashboard shows how the stations, load management, the API and the database are doing, and an email says when something is wrong. There is also [a Helm chart](deploy/helm/README.md) for Kubernetes.

## What's where

| Folder | What |
|---|---|
| `docs/` | guides on [planning](docs/planning.md), [costs](docs/costs.md), [the assistant](docs/assistant.md), [personal data](docs/personal-data.md), [security](docs/security.md) and more |
| `brand/` | the logo; `npm run brand` in `web/` draws the icons of the website and the apps, the picture for shared links and the logo in emails from it |
| `api/` | the API contract (OpenAPI 3.1), generated from the server's code |
| `server/` | the API server, the gateway for charging stations, load management and the planner, each a process of its own, in Python with FastAPI and PostgreSQL |
| `web/` | the website, in Next.js and TypeScript |
| `app/` | [the app for drivers](app/README.md), for Android and iOS, in Expo and TypeScript |
| `technician/` | [the app for technicians](technician/README.md), for Android and iOS, also in Expo and TypeScript |
| `deploy/` | [everything on one server of your own](deploy/README.md), with TLS, or [on Kubernetes](deploy/helm/README.md) |
| `sdk/` | [the API from TypeScript and JavaScript](sdk/README.md), with a check for the signatures of webhooks |
| `simulator/` | charging stations and cars to try it with, in Python |
| `interop/` | charging sessions with charger software written by others, the SDK with a real server, and roaming between two servers and with an OCPI library by others |
| `site/` | the [documentation](https://chargeweave.abdullahrather.com/), made from the Markdown files here: `npm ci && npm run dev` |
| `bench/` | [what the optimiser saves](bench/README.md), compared with simpler rules on real prices |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security problems go through [SECURITY.md](SECURITY.md).

## Licence

[AGPL-3.0](LICENSE). You may use, study, change and share it. If you run a changed version for others over a network, you must offer them its source code. The simulator and the SDK have a licence of their own, [Apache-2.0](simulator/LICENSE).
