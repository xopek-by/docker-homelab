# Homelab Docker

Docker Compose stacks for my homelab, deployed by [Komodo](https://komo.do/) from this repository.
Each stack lives in its own directory with a `docker-compose.yaml`, a `.env.example` (where variables are
needed) and a README.

The repository is hosted on Gitea at http://10.0.0.108:3000/homelab/docker.

## Layout

### `core/` - services in daily use

- Image versions are pinned to exact tags.
- Updates arrive as [Renovate](https://docs.renovatebot.com/) pull requests: patch, minor and digest updates are
  auto-merged after 3 days, major updates are merged manually. Some images are excluded or never auto-merged
  (see `renovate.json`: n8n, Immich, Komodo and MongoDB).
- Stacks are deployed by Komodo from this repository.

| Stack | Purpose | Host |
| --- | --- | --- |
| [adguardhome-sync](core/adguardhome-sync/README.md) | AdGuard Home sync: keeps the Pi and CT104 AdGuard instances in sync | - |
| [authelia](core/authelia/README.md) | Authelia: SSO and 2FA in front of NPM proxy hosts | apps |
| [ddns-cloudflare](core/ddns-cloudflare/README.md) | Cloudflare DDNS: dynamic DNS updates | - |
| [homeassistant](core/homeassistant/README.md) | Home Assistant in Docker (host network, no Supervisor) | apps |
| [homepage](core/homepage/README.md) | Homepage: dashboard | apps |
| [immich](core/immich/README.md) | Immich: photo and video library | - |
| [it-tools](core/it-tools/README.md) | IT-Tools: handy tools for developers | - |
| [komodo](core/komodo/README.md) | Komodo: deployment and management of the stacks (bootstrap, not deployed by Komodo itself) | apps (`agent-compose.yaml`: cloud) |
| [mqtt](core/mqtt/README.md) | Mosquitto broker for Home Assistant plus the PS5 MQTT bridge | apps |
| [n8n](core/n8n/README.md) | n8n: automations, notification hub, homelab assistant | apps |
| [nginx-proxy-manager](core/nginx-proxy-manager/README.md) | Nginx Proxy Manager: reverse proxy | apps |
| [transmission](core/transmission/README.md) | Transmission (haugene-openvpn): BitTorrent client behind OpenVPN | - |
| [vaultwarden](core/vaultwarden/README.md) | Vaultwarden: password manager | - |

### `lab/` - experiments

- May use `:latest` and unpinned images.
- Updated automatically every night by the Komodo Global Auto Update.
- Renovate ignores `lab/**`.

| Stack | Purpose | Host |
| --- | --- | --- |
| [books](lab/books/README.md) | Calibre-Web Automated and LazyLibrarian with Send-to-Kindle | apps |
| [bookstack](lab/bookstack/README.md) | BookStack: wiki | - |
| [gdrive-sync](lab/gdrive-sync/README.md) | Google Drive: one-way sync to Seafile (rclone) | cloud |
| [guacamole](lab/guacamole/README.md) | Apache Guacamole: remote desktop gateway | - |
| [mealie](lab/mealie/README.md) | Mealie: recipe manager | - |
| [media](lab/media/README.md) | Plex, Seerr, Prowlarr, Radarr, Sonarr | apps |
| [memos](lab/memos/README.md) | Memos: diary | apps |
| [openobserve](lab/openobserve/README.md) | OpenObserve: logs, traces and metrics UI over OpenTelemetry | apps |
| [otel-collector](lab/otel-collector/README.md) | OpenTelemetry Collector: container logs and OTLP from each Docker host to OpenObserve and Zabbix APM | apps, cloud |
| [seafile](lab/seafile/README.md) | Seafile: file sync and share | cloud |
| [semaphore-ui](lab/semaphore-ui/README.md) | Semaphore UI: Ansible UI | - |
| [zabbix-apm](lab/zabbix-apm/README.md) | ClickHouse and APM proxy for Zabbix 8.0 APM | Oracle VM |

## Conventions

- Compose file: `docker-compose.yaml` in the stack directory, named after the stack (lowercase, hyphenated).
- YAML: 2-space indentation.
- Key order inside a service: `image`, `container_name`, `restart`, then the rest.
- `restart: unless-stopped`.
- Timezone: `TZ: ${TZ:-Europe/Warsaw}`.
- Container names are hyphenated (`immich-server`, not `immich_server`).
- Secrets live only in the Environment section of the Komodo stack, never in the repository. `.env.example`
  documents the variables and uses `change-me` placeholders. Persistent data goes under `/opt/docker_data/<stack>`.
- Every stack has a `README.md` with the same headings: `# <stack>`, a short summary, `## Services`,
  `## Configuration`, `## Deploy`, `## Notes`.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): subject`, where the
  scope is the stack name, e.g. `fix(authelia): ...`.

## Configuration

Environment variables are stored in the Environment section of each Komodo stack, not in the repository. The
`.env.example` file in each stack documents the variables it needs.

## Manual usage

Without Komodo, a stack can be started with Docker Compose. Create a `.env` file from `.env.example` and run:

```
cd core/<stack>
docker compose up -d
```
