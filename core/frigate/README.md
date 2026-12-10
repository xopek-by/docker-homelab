# frigate

Baby monitor for the nursery camera (Reolink E1 Pro, 10.0.0.40): Frigate listens to the camera's
audio and reports crying to Home Assistant over MQTT. No object detection, no recording.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| frigate | `frigate` | `ghcr.io/blakeblackshear/frigate` | https://frigate.mbuz.dev (LAN + Tailscale, Frigate login), internal 8971 (TLS, auth) and 5000 (no auth, docker network only) |

## Data flow

camera sub stream (RTSP 554) → go2rtc inside Frigate (`baby_sub`, one connection) → audio model
(`crying`, `yell`) → MQTT `frigate/baby/audio/<label>` ON/OFF and `frigate/baby/audio/dBFS` on
mosquitto (`core/mqtt`, user `frigate`) → HA package `packages/baby_monitor.yaml`:
`binary_sensor.baby_crying`, `sensor.baby_camera_sound_level`, toggle `input_boolean.baby_cry_alerts`,
automation `baby_cry_alert` → Telegram topic My Home (one message, then 5 min cooldown).

Live view in HA goes straight to the camera (`reolink` integration), not through Frigate.

go2rtc also holds the main stream `baby` for the baby monitor page (`core/baby-cam`,
https://baby.mbuz.dev): it reaches go2rtc through Frigate's internal port 5000
(`/live/mse/api/ws`), and go2rtc opens the camera main stream only while the page is open.
A change of `config.yml` alone does not recreate the container on DeployStack: run
`docker restart frigate`.

## Storage and secrets

- `config.yml` in git, mounted read-only (UI edits do not persist). Frigate logs
  `ERROR Config file is read-only, unable to migrate` on every start: harmless, it checks write
  access before the version. Keep `version:` equal to `CURRENT_CONFIG_VERSION` after upgrades.
- `/opt/docker_data/frigate/db` (SQLite), `/opt/docker_data/frigate/media` (empty: no recording).
- Komodo stack environment: `FRIGATE_RTSP_PASSWORD` (camera admin), `FRIGATE_MQTT_PASSWORD`.
  Frigate UI user `admin`: password printed in the log on first start, kept on CT112 in
  `~/.config/secrets/frigate.env`.

## Publishing

NPM proxy host 38 `frigate.mbuz.dev` → `https://frigate:8971`, LAN + Tailscale only, no Authelia
(Frigate has its own login). Komodo stack `frigate`, `file_paths: docker-compose.yaml`.

## Tuning

- If crying is missed or false alerts come, adjust `audio.min_volume` / `audio.filters.crying.threshold`
  using the Debug → Audio view in the Frigate UI.
- CPU: about 0.3 core (the detect role still decodes video at 1 fps), RAM about 1 GB.
