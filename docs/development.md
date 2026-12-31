# Run it locally

You need Docker, and Node.js 24 for the website. No paid service is needed.

```sh
docker compose up -d
curl localhost:8400/healthz   # {"database":"ok"}

cd web
npm ci
npm run dev                   # http://localhost:3000, in English and German
```

The API is described at http://localhost:3000/en/developers, and can be tried out at http://localhost:8400/docs. Emails don't leave your computer: read them at http://localhost:8027, for example to open the link that confirms a new account.

No charger at hand? The [simulator](../simulator/README.md) is one, and brings the cars too. It can also fill an organisation with [a whole city](../simulator/README.md#a-whole-city) of them.

A charging station connects to `ws://localhost:8401/ocpp/<organisation id>/<identity>` and signs in with its identity and password (Basic authentication, OCPP security profile 1). [HAProxy](../server/haproxy.cfg) shares the stations out between two gateways. Outside your own computer, it or another proxy in front of it has to speak TLS.

## Settings

The server reads its settings from the environment.

| Variable | Meaning | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string, for the role `chargeweave_app` | required |
| `WEB_URL` | where the website runs, for links in emails and the way back after paying | `http://localhost:3000` |
| `SMTP_HOST`, `SMTP_PORT` | the mail server | `localhost`, `1025` |
| `SMTP_FROM` | the sender of emails | `Chargeweave <no-reply@chargeweave.example>` |
| `STRIPE_KEY`, `STRIPE_WEBHOOK_SECRET` | the Stripe account that guests pay to | none, so no payments |
| `FIREBASE_CREDENTIALS` | the key file of a Firebase service account, for [messages to drivers' phones](../app/README.md#messages-when-the-car-is-full) | none, so no messages |
| `STRIPE_URL` | where Stripe answers, or the stand-in for it | `https://api.stripe.com` |
| `SECRETS_KEY` (`ROAMING_KEY` until v0.13, which still works) | encrypts the tokens of roaming partners and the secrets of webhooks, single sign-on and Plug and Charge, the same for the API and the gateway; make one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` | none, so no roaming, webhooks, single sign-on or Plug and Charge |
| `ANTHROPIC_API_KEY` | lets [Claude](https://platform.claude.com) answer questions about the network; paid for by the owner of the key | none, so no questions |
| `AI_URL`, `AI_KEY` | instead of Claude, any model behind the interface of OpenAI, such as `http://localhost:11434/v1` for [Ollama](https://ollama.com) | none |
| `AI_MODEL` | which model; needed with `AI_URL` | `claude-opus-5-6` |
| `AI_QUESTIONS_A_DAY` | how many questions each organisation may ask within a day | `200` |
| `ROAMING_URL` | where partners reach the server's `/ocpi` | `http://localhost:8400/ocpi` |
| `ROAMING_PRIVATE_PARTNERS` | `true` lets partners be on this machine or network and without TLS, only for trying it out | `false` |
| `SCIM_URL` | where identity providers reach the server's `/scim/v2` | `http://localhost:8400/scim/v2` |
| `SSO_PRIVATE_PROVIDERS` | `true` lets organisations sign in with an identity provider on this machine or network and without TLS; every owner of an organisation can then make the server ask there | `false` |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | sign-in for the mail server; with them, the connection has to be encrypted | none |
| `OTEL_EXPORTER_OTLP_ENDPOINT` and [the others of OpenTelemetry](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) | where measures and traces go, over HTTP | none, so nothing is measured |
| `FORWARDED_ALLOW_IPS` | proxies whose `X-Forwarded-For` is trusted; rate limits need the visitor's real address | `127.0.0.1` |

The website reads `API_URL`, where it reaches the API (default `http://localhost:8400`), and `GATEWAY_URL`, the address it tells people to enter in their chargers (default `ws://localhost:8401`). Set `WEB_URL` when building it too, so shared links show their picture and the codes on the stations lead to it; the image in `deploy/` takes it when it starts. The background of the map comes from [OpenFreeMap](https://openfreemap.org), which needs no key; to use a server of your own with the same files, set `NEXT_PUBLIC_MAP_URL` when building. Run it behind a proxy that sets `X-Forwarded-For`: without one, visitors can make the header up and get around the rate limits.

`python -m chargeweave.migrate` creates and updates the tables; Docker Compose runs it before the server starts. It also needs `MIGRATION_DATABASE_URL`, for the owner of the database, and creates the role `chargeweave_app` if it is missing.

## Checks

```sh
docker compose up -d postgres   # the server's tests use it
(cd server && uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest)
(cd simulator && uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest)
(cd bench && uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest)
(cd app && npm run lint && npm run typecheck && npm test)
(cd technician && npm run lint && npm run typecheck && npm test)
(cd sdk && npm run typecheck && npm test)
cd web && npm run lint && npm run typecheck && npm test && npm run build
```

The browser checks go through the website as two people would, and look at every page for accessibility problems and for content wider than the screen. They need the Docker Compose set-up and the website running (`npm run build && npm start`):

```sh
docker compose -f compose.yaml -f web/e2e/compose.yaml up -d --build   # with an AI model that only pretends
cd web && npx playwright install chromium && npm run test:e2e
```

## Releases

Every pull request merged into `main` makes a release, with both Android apps attached. They are signed with Chargeweave's key. `scripts/create-signing-key.sh` creates it once and stores it as GitHub secrets. Back up the folder it makes: Android only installs updates signed with the same key.
