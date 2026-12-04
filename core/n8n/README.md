# n8n

Automation platform. Runs on docker-apps as a Komodo stack.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| n8n | `n8n` | `n8nio/n8n` | `https://automate.mbuz.dev` (NPM host protected by Authelia); LAN `http://10.0.0.101:5678` (webhooks from other hosts) |

## Configuration

- Data: `/opt/docker_data/n8n/app` (SQLite DB + `config` with the credentials encryption key, must stay `chmod 600`),
  files in `/opt/docker_data/n8n/files`.
- No secrets in this stack's environment.

## Deploy

Komodo stack `n8n`, run directory `core/n8n`. Renovate does not merge n8n updates automatically:
the newest minor is always a beta, so merge by hand after checking the release channel.

## Notes

- `/webhook/*` and `/webhook-test/*` bypass Authelia so external services (Telegram, Komodo, ...) can call workflows.
- Losing `config` makes all saved credentials unreadable - keep it in backups together with the DB.
- Role: automations, notification hub, homelab assistant.
