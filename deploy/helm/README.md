# Running it on Kubernetes

The chart in [chargeweave/](chargeweave) starts the website, the API, the gateways for the charging stations, load management and the planner. The database, the ingress controller, certificates and the mail server are yours.

It has been tried in a small [kind](https://kind.sigs.k8s.io) cluster, which CI does for every change, but not in a cluster in operation. For one server, [Docker Compose](../README.md) is simpler.

## What you need

- Kubernetes 1.31 or later, Helm, and an ingress controller that lets WebSockets through
- PostgreSQL 18, with a user that may create roles. An operator such as [CloudNativePG](https://cloudnative-pg.io) also takes care of backups, which this chart doesn't.
- DNS records for `charging.example`, `api.charging.example` and `stations.charging.example`, and a certificate for all three
- a mail server

## Install

What nobody else may read goes into two Secrets. The second one is for the owner of the database, and only the job that changes the tables gets it. That job also creates the role `chargeweave_app` with the password from the first.

```sh
kubectl create secret generic chargeweave \
  --from-literal=DATABASE_URL='postgresql://chargeweave_app:…@postgres:5432/chargeweave' \
  --from-literal=SECRETS_KEY="$(openssl rand -base64 32 | tr '+/' '-_')" \
  --from-literal=SMTP_USERNAME=… --from-literal=SMTP_PASSWORD=…
kubectl create secret generic chargeweave-owner \
  --from-literal=MIGRATION_DATABASE_URL='postgresql://chargeweave:…@postgres:5432/chargeweave'
```

Keep a copy of `SECRETS_KEY` somewhere else: without it, some of what is in the database can't be read again.

The other settings go into a file, here `mine.yaml`. [values.yaml](chargeweave/values.yaml) has all of them.

```yaml
domain: charging.example
settings:
  SMTP_HOST: mail.example
  SMTP_PORT: 587
  SMTP_FROM: Chargeweave <no-reply@charging.example>
ingress:
  className: traefik
  tlsSecret: charging-example
```

`VERSION` is one of the [releases](https://github.com/abdullahrather/chargeweave/releases) without the `v`, like `0.17.0`.

```sh
git clone https://github.com/abdullahrather/chargeweave && cd chargeweave/deploy/helm
helm install chargeweave ./chargeweave -f mine.yaml --set images.tag=VERSION
```

## A new version

```sh
git pull
helm upgrade chargeweave ./chargeweave -f mine.yaml --set images.tag=VERSION
```

First the job updates the tables; if it fails, everything stays as it was. Then the pods are replaced one after the other. Stations lose their connection when their gateway goes, connect to another one and send what wasn't answered.

[try.py](try.py) checks that: while simulated stations charge cars, it replaces everything and then kills a gateway, and in the end the server has to know every session and reading that the stations know.

## Good to know

- The containers run without root, without any capabilities and without access to the Kubernetes API. All but the website can't write to their own files.
- `kubectl top pod` and the [measures](../README.md#watch-it) tell what the processes need. A gateway holds thousands of stations; [more about that](../../docs/load-test.md).
- Let the ingress controller refuse requests with more than 10 MB. The API has limits of its own, but the website reads a part first.
- To have measures and traces sent, set `OTEL_EXPORTER_OTLP_ENDPOINT` under `settings`.
