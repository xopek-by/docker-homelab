# semaphore-ui

[Semaphore UI](https://semaphoreui.com/) is a web UI for Ansible (and other tools).

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| semaphore | `semaphore-ui` | `semaphoreui/semaphore` | 3030 -> 3000 (`http://<host>:3030`) |

## Configuration

- `.env` (see `.env.example`; in Komodo it is the stack environment) is passed to the container with
  `env_file`. It holds the initial admin account: `SEMAPHORE_ADMIN`, `SEMAPHORE_ADMIN_PASSWORD`,
  `SEMAPHORE_ADMIN_NAME`, `SEMAPHORE_ADMIN_EMAIL`. Replace the `changeme` placeholder.
- Data lives in the named volumes `semaphore-data` (`/var/lib/semaphore`) and `semaphore-config` (`/etc/semaphore`).

## Deploy

Komodo stack `semaphore-ui`, run directory `lab/semaphore-ui`. Lab stacks use `:latest` and are updated by the
Komodo Global Auto Update.

Without Komodo, either `docker compose up -d` (after creating `.env` from `.env.example`) or the helper
script [`docker-run.sh`](docker-run.sh).

## Notes

`docker-run.sh` is a plain `docker run` equivalent of the compose file: it starts a container named
`semaphore` (restart `unless-stopped`) on port 3030 -> 3000 with `--env-file .env`, `SEMAPHORE_DB_DIALECT=sqlite`
and the same two volumes (`semaphore-data`, `semaphore-config`). Run it from this directory with `.env` present.
Do not run it together with the compose stack: both use port 3030 and the same volumes.
