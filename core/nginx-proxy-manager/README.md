# nginx-proxy-manager

Nginx Proxy Manager (NPM) is an open-source tool that provides a simple, web-based graphical user interface (GUI)
for managing Nginx reverse proxies. It's designed to simplify the complexities of configuring web servers,
SSL certificates, and reverse proxies, making it accessible even for users without deep expertise in Nginx or
command-line operations.

[Nginx Proxy Manager Website](https://nginxproxymanager.com/)

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| app | `nginx-proxy-manager` | `jc21/nginx-proxy-manager` | 80 and 443 (proxy), 81 (admin UI, `http://localhost:81`); ports are overridable with `NPM_HTTP_PORT`, `NPM_ADMIN_PORT`, `NPM_HTTPS_PORT` |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `NGINX_DATA` - where the proxy data is stored (on apps `/opt/docker_data/nginx-proxy/data`).
- `NGINX_LETSENCRYPT` - where the Let's Encrypt data is stored.

The snippets in `snippets/` are mounted at `/snippets` (used for Authelia forward auth, see the
[authelia](../authelia/README.md) stack).

## Deploy

Komodo stack `nginx-proxy-manager`, run directory `core/nginx-proxy-manager`. Updates arrive as Renovate pull requests.

Without Komodo: create `.env` from `.env.example`, set `NGINX_DATA` and `NGINX_LETSENCRYPT`,
then run `docker compose up -d`.

## Notes

After the first start, log in to the admin UI with the default credentials:

-   **Email**: `admin@example.com`
-   **Password**: `changeme`

You will be prompted to change the password after your first login.

### Origin firewall (host `apps`, not part of the stack)

The router forwards WAN 80/443 straight to apps, so NPM is reachable without
Cloudflare. `host/origin-firewall.sh` (installed to `/usr/local/sbin/`, run by
`origin-firewall.service`, re-applied on every Docker restart) adds rules to
`DOCKER-USER`:

- 80/443: only LAN `10.0.0.0/24`, Tailscale `100.64.0.0/10`, Docker bridges
  on the VM and Cloudflare edge ranges (refreshed from cloudflare.com/ips-v4,
  cached in `/etc/origin-firewall/cf-ips-v4`). Drops are logged with prefix
  `origin-drop-web:`.
- 81 (NPM admin UI): LAN and Tailscale only.

Install / update:

    sudo install -m 755 host/origin-firewall.sh /usr/local/sbin/
    sudo install -m 644 host/origin-firewall.service /etc/systemd/system/
    sudo systemctl daemon-reload && sudo systemctl enable --now origin-firewall

Because only Cloudflare (and LAN) can reach NPM, the public proxy hosts take
the client IP from `CF-Connecting-IP` (`real_ip_header CF-Connecting-IP;` at
the top of their Advanced config). Without it the apps behind them saw
Cloudflare edge IPs, and any client could inject `X-Real-IP` through
Cloudflare.
