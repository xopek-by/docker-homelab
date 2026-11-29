# guacamole

[Apache Guacamole](https://guacamole.apache.org/) is a free and open-source, clientless remote desktop gateway
that allows you to access remote computers and servers through a web browser. It supports standard protocols
like VNC, RDP, and SSH.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| guacamole | `guacamole` | `abesnier/guacamole` | 8080 (`http://localhost:8080`) |

## Configuration

Variables (see the compose file; in Komodo they go to the stack environment):

- `PATH_TO_CONFIG` - host path for the Guacamole config.

## Deploy

Komodo stack `guacamole`, run directory `lab/guacamole`. Lab stacks use `:latest` and are updated by the
Komodo Global Auto Update.

Without Komodo: set `PATH_TO_CONFIG` in `.env`, then run `docker compose up -d`.

## Notes

After starting, open the web interface and configure your connections.
