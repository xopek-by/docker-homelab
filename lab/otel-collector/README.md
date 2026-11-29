# otel-collector

OpenTelemetry Collector. Runs on every Docker host (docker-apps, docker-cloud).

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| otel-collector | `otel-collector` | `otel/opentelemetry-collector-contrib` | OTLP from local applications on 4317 (gRPC) and 4318 (HTTP) |

What it does:

- reads the logs of all containers (`/var/lib/docker/containers/*/*-json.log`), one receiver per container
  via `docker_observer` + `receiver_creator`, so each record carries `container.name` and `container.image.name`
  (the telemetry containers themselves are skipped to avoid feedback loops);
- accepts OTLP from local applications on `:4317` (gRPC) and `:4318` (HTTP);
- sends everything to two backends in parallel:
  - [OpenObserve](../openobserve/README.md) on docker-apps (`otlphttp/openobserve`) for search and dashboards;
  - [Zabbix APM](../zabbix-apm/README.md) on the Oracle VM (`otlp/zabbix`): OTLP/gRPC to nginx on `:443`,
    mutual TLS with a client certificate from the private CA. The export queue is kept on disk, so short
    internet outages do not lose data.

## Configuration

Config file: `config.yaml`. Variables (see `.env.example`; set per host):

- `DATA_FOLDER` - offsets of the log files already sent, export queue.
- `TLS_FOLDER` - `ca.crt`, `client.crt`, `client.key` for this host (`client.key` mode 600), issued by the
  private CA on the Oracle VM (see [zabbix-apm](../zabbix-apm/README.md)).
- `HOST_NAME` - name of this Docker host as it appears in OpenObserve / Zabbix APM.
- `OPENOBSERVE_ENDPOINT`, `OPENOBSERVE_AUTH` (`echo -n 'email:password' | base64`).
- `ZABBIX_APM_ENDPOINT` - Zabbix APM proxy behind nginx on the Oracle VM.

File offsets are kept in `DATA_FOLDER`, so a restart does not resend old lines (`start_at: end` on first run).

## Deploy

Komodo stack `otel-collector`, run directory `lab/otel-collector` (one stack per Docker host). Lab stacks use
`:latest` and are updated by the Komodo Global Auto Update.

1. Create `.env` from `.env.example`; set `HOST_NAME` per host, `OPENOBSERVE_AUTH` and `ZABBIX_APM_ENDPOINT`.
2. Put `ca.crt`, `client.crt`, `client.key` for this host into `TLS_FOLDER`.
3. `docker compose up -d`.

## Notes

Check: `docker logs otel-collector` has no `error` lines; nginx on the Oracle VM logs
`POST /opentelemetry.proto.collector.logs.v1.LogsService/Export 200`.
