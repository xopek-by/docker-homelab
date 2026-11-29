# transmission

[haugene/transmission-openvpn](https://github.com/haugene/docker-transmission-openvpn) bundles the Transmission
BitTorrent client with an OpenVPN client, which ensures that all of Transmission's traffic is routed through a
VPN tunnel, enhancing privacy and security.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| transmission-openvpn | `transmission-openvpn` | `haugene/transmission-openvpn` | 9091 (web interface, `http://localhost:9091`) |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `PATH_TO_CONFIG`, `PATH_TO_DOWNLOADS`, `PATH_TO_WATCH_FOLDER` - host paths for config, downloads
  (`/data` in the container) and the watch folder.
- `LOCAL_NETWORK` - LAN allowed to reach the web interface.
- `OPENVPN_PROVIDER`, `OPENVPN_CONFIG`, `NORDVPN_COUNTRY`, `OPENVPN_USERNAME`, `OPENVPN_PASSWORD` - VPN provider and credentials.
- `TRANSMISSION_WEB_UI` - web UI (combustion, kettu, transmission-web-control, flood-for-transmission, shift, transmissionic).

## Deploy

Komodo stack `transmission`, run directory `core/transmission`. Updates arrive as Renovate pull requests.

Without Komodo: create `.env` from `.env.example`, set the variables including your VPN provider and
credentials, then run `docker compose up -d`.

## Notes

After starting, open the Transmission web interface to manage your torrents. The OpenVPN client connects to
your VPN provider automatically. The [media](../../lab/media/README.md) and [books](../../lab/books/README.md)
stacks use this container over the `transmission_default` network.
