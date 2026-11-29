# komodo

[Komodo](https://komo.do/) deploys and manages all the other stacks in this repository. This stack is the
bootstrap: it is not deployed by Komodo itself. It lives at `/opt/docker/komodo` on apps and is started
by hand with Docker Compose.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| mongo | `komodo-mongo` | `mongo` | internal (database of Core) |
| core | `komodo-core` | `ghcr.io/moghtech/komodo-core` | 9120 |
| periphery | `komodo-periphery` | `ghcr.io/moghtech/komodo-periphery` | internal; Core connects to it as `https://periphery:8120` |

`agent-compose.yaml` is a separate compose file with only the periphery agent, for the cloud host
(docker-cloud). It runs in inbound mode: Core connects to the agent on port 8120.

## Configuration

- `.env` next to the compose file on the host (not in git), created from `.env.example`. It is passed to
  Core and Periphery as `env_file`. `.env.example` holds only placeholders; the important variables are:
  - `COMPOSE_KOMODO_IMAGE_TAG` - Komodo version (compose default is pinned);
  - `COMPOSE_KOMODO_BACKUPS_PATH` - host path for dated database backups;
  - `KOMODO_DB_USERNAME`, `KOMODO_DB_PASSWORD`, `KOMODO_PASSKEY`, `KOMODO_WEBHOOK_SECRET`,
    `KOMODO_JWT_SECRET`, `KOMODO_INIT_ADMIN_PASSWORD` - set real random values;
  - `KOMODO_HOST`, `KOMODO_FIRST_SERVER`, `PERIPHERY_ROOT_DIRECTORY` (`/etc/komodo`),
    `PERIPHERY_CORE_PUBLIC_KEY` (public key of Core, from its logs or `core.pub`).
- Periphery key pairs must survive container re-creation: on the agent host `/etc/komodo/keys` is mounted at
  `/config/keys`.
- `agent-compose.yaml` reads its own `.env` with `PERIPHERY_CORE_PUBLIC_KEY`, which pins the trusted Core.

## Deploy

Not a Komodo stack. On apps, in `/opt/docker/komodo`:

```bash
docker compose pull && docker compose up -d
```

On the cloud host use `docker compose -f agent-compose.yaml up -d`.

Renovate opens pull requests for the images, but Komodo major updates (v1 to v2) and MongoDB are disabled
there: they are a manual migration.

## Notes

- All three containers carry the label `komodo.skip`, so Komodo does not stop them with
  `StopAllContainers`.
- Komodo webhooks can call n8n workflows; see the [n8n](../n8n/README.md) stack.
