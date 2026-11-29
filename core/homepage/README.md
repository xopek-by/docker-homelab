# homepage

[Homepage](https://gethomepage.dev/) dashboard, deployed as a Komodo stack, with a read-only
`socket-proxy` sidecar so Homepage needs no direct `docker.sock` mount.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| homepage | `homepage` | `ghcr.io/gethomepage/homepage` | LAN start page `http://<docker-apps>:3001` (3001 -> 3000) |
| socket-proxy | `homepage-socket-proxy` | `lscr.io/linuxserver/socket-proxy` | internal, `socket-proxy:2375` |

## Configuration

- `config/` - homepage config tracked in git, mounted at `/app/config`. Secrets are never stored here;
  they are `{{HOMEPAGE_VAR_*}}` templates resolved from environment variables.
- `.env` - not in git, holds the `HOMEPAGE_VAR_*` values (see `.env.example`); in Komodo it is the stack environment.

## Deploy

Komodo stack `homepage`, run directory `core/homepage`.

1. Create `.env` from `.env.example` (in Komodo: stack environment).
2. Deploy the stack; edit files in `config/` via git and redeploy/restart to apply.

## Notes

- Homepage talks to `socket-proxy:2375`, which exposes only `CONTAINERS`, `INFO`, `PING`, `VERSION`
  (no POST, no EVENTS).
- Docker integration: only `apps` (through the local sidecar). docker-cloud is not connected on purpose:
  a Docker API reachable over the LAN, even read-only, leaks container env vars; services there use `siteMonitor`.
