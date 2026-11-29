# ddns-cloudflare

[favonia/cloudflare-ddns](https://github.com/favonia/cloudflare-ddns) is a DDNS client for Cloudflare. It
automatically updates your DNS records when your IP address changes.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| cloudflare-ddns | `cloudflare-ddns` | `favonia/cloudflare-ddns` | host network, no web UI |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `CLOUDFLARE_API_TOKEN` - Cloudflare API token (User -> My Profile -> API tokens).
- `DOMAINS` - the domains to keep updated (Cloudflare zone, Dashboard -> Web Sites).

## Deploy

Komodo stack `ddns-cloudflare`, run directory `core/ddns-cloudflare`. Updates arrive as Renovate pull requests.

Without Komodo: create `.env` from `.env.example`, set `CLOUDFLARE_API_TOKEN` and `DOMAINS`,
then run `docker compose up -d`.

## Notes

After starting, the DDNS client automatically updates your Cloudflare DNS records; no further setup is needed.
