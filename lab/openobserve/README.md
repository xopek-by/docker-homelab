# openobserve

[OpenObserve](https://openobserve.ai/docs/) is a logs, traces and metrics store with a web UI. It receives
OpenTelemetry (OTLP) data from the [OTel collectors](../otel-collector/README.md) on the Docker hosts.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| openobserve | `openobserve` | `openobserve/openobserve` | UI and OTLP/HTTP on 5080, OTLP/gRPC on 5081 (docker-apps) |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `DATA_FOLDER` - where OpenObserve keeps its data.
- `ZO_ROOT_USER_EMAIL`, `ZO_ROOT_USER_PASSWORD` - root user of the web UI, also used by the OTel collectors
  for ingestion. Set a strong password.
- `RETENTION_DAYS` - retention in days.

Endpoints on docker-apps:

- UI: `http://10.0.0.101:5080`.
- OTLP/HTTP: `http://10.0.0.101:5080/api/default` (organization `default`), Basic auth with the root user.
- OTLP/gRPC: `10.0.0.101:5081`.

## Deploy

Komodo stack `openobserve`, run directory `lab/openobserve` (on apps). Lab stacks use `:latest` and are updated
by the Komodo Global Auto Update.

Without Komodo: create `.env` from `.env.example`, set a strong `ZO_ROOT_USER_PASSWORD`, then run
`docker compose up -d`.

## Notes

- Docker container logs land in the `default` logs stream; filter by `container_name` or `host_name`.
- The same data is also sent to the Zabbix APM proxy, see [otel-collector](../otel-collector/README.md).
