# homeassistant

Home Assistant on `apps` (VM 101) as a plain Docker container (no Supervisor, so no
add-ons: anything an add-on would do runs as its own container/stack).

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| homeassistant | `homeassistant` | `ghcr.io/home-assistant/home-assistant` | https://home.mbuz.dev (NPM proxy host 34, LAN + Tailscale only, no Authelia); direct `http://10.0.0.101:8123` (host network) |

## Configuration

- Config: `/opt/docker_data/homeassistant` on apps (backed up with the VM by PBS).
- Tokens and keys needed to re-add local devices: `/opt/docker_data/homeassistant/local_devices.yaml`
  (600, not in git; copy on CT112 in `~/.config/homelab-local-devices.yaml`).
- Since 2026.x the `http:` settings are not in `configuration.yaml` any more: they live in `.storage/http`
  and are edited in the UI (Settings -> System -> Network). A change there is "pending" and is reverted
  after 5 minutes unless confirmed in the UI. Current values: `use_x_forwarded_for: true`,
  `trusted_proxies` 172.26.0.0/16 (nginx-proxy-manager_default) and 172.18.0.0/16 (proxy),
  `ip_ban_enabled`, `login_attempts_threshold: 10`.
  If NPM's Docker network gets another subnet, HA answers 400 through the proxy.

## Deploy

Komodo stack `homeassistant`, run directory `core/homeassistant`.

Version is pinned; Renovate opens PRs. HA versions are `YYYY.M.patch`, so
monthly releases count as "minor" and are merged automatically after the
3-day soak. Read the release notes' "Backward-incompatible changes" if
something breaks after an update.

## Notes

### Why host network

Discovery of local devices (mDNS/zeroconf, SSDP, Yeelight multicast,
Bambu Lab printer SSDP) does not cross a Docker bridge. So the container
uses `network_mode: host` and NPM proxies to `10.0.0.101:8123`.

### Why no Authelia

The HA mobile apps and the companion API do not survive a forward-auth
redirect. HA uses its own users (enable TOTP in the profile). Access from
outside the LAN goes through Tailscale only; `home.mbuz.dev` is not published
via Cloudflare.

### Devices

| Device | IP | Integration |
| --- | --- | --- |
| Bambu Lab A1 (LAN-only mode) | 10.0.0.25 (static lease) | built-in Marketplace -> `greghesp/ha-bambulab` (no HACS needed): serial + LAN access code from the printer screen |
| Yeelight color bulb (`yeelink.light.color5`) | 10.0.0.19 (static lease `yeelight-bulb` on the Pi) | core `yeelight`; "LAN Control" must be on in the Yeelight app |

### Local-only devices and Wi-Fi changes

All devices are controlled locally; vendor clouds are blocked in AdGuard or
were used only once for pairing.

Changing the router: keep the same SSID and password on 2.4 GHz and nothing
needs to be redone. DHCP reservations are on the AdGuard Pi, not on the router.
Otherwise:

- Yeelight bulb: `tools/yeelight_wifi.py <ip> <token>` while it is still online
  (or against `192.168.4.1` after a reset), then nothing else changes.
- NOUS plug (Tuya): re-pair in Smart Life, which changes its local key; fetch the
  new key and update the LocalTuya device.
- Bambu A1: enter the new Wi-Fi on the printer screen.
- Reolink E1 Pro "Baby camera" (10.0.0.40, Bedroom): Wi-Fi only through the
  Reolink app without an account (it shows a QR code to the camera). HA uses the
  core `reolink` integration over the Baichuan port 9000 and RTSP 554; the HTTP
  port is not needed. Camera password: only `a-z A-Z 0-9 @$*~_-+=!?.,:;'()[]`,
  at most 31 characters, or HA rejects it. Reolink cloud (`p2p`/`pushx.reolink.com`)
  is blocked in AdGuard for 10.0.0.40 except `pool.ntp.org`; push, email and SD
  recording are off.
