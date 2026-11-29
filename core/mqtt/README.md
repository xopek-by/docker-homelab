# mqtt

Mosquitto broker for Home Assistant plus MQTT bridges.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| mosquitto | `mosquitto` | `eclipse-mosquitto` | broker on :1883, users in `/opt/docker_data/mqtt/passwd` (no anonymous) |
| ps5-mqtt | `ps5-mqtt` | `ghcr.io/funkeyflo/ps5-mqtt` | PS5 `PS5-540` (10.0.0.39, id B41F4D7028ED): power state, wake/standby. Web UI http://10.0.0.101:8645 (LAN only), host network |

## Configuration

- Data under `/opt/docker_data/mqtt` (`passwd`, `data`, `ps5`); config in git: `mosquitto.conf`.
- Users: `homeassistant` (HA MQTT integration), `ps5` (ps5-mqtt). Passwords are in
  `/opt/docker_data/mqtt/users.txt` (600, root); ps5's is also `PS5_MQTT_PASSWORD` in the Komodo stack environment.
- "Now playing" comes from PSN: `PSN_ACCOUNTS` (JSON with the NPSSO token) in the Komodo stack environment;
  refreshed tokens persist in `/opt/docker_data/mqtt/ps5/psn-auth.json`.

## Deploy

Komodo stack `mqtt`, run directory `core/mqtt`. Updates arrive as Renovate pull requests.

## Notes

Add a user:

    docker exec mosquitto mosquitto_passwd -b /tmp/p user pass   # or regenerate passwd, then
    docker restart mosquitto

PS5 setup, once: open the web UI, sign in with the PSN account (Remote Play registration),
then the PS5 shows up in HA via MQTT discovery.

The broker port is not bound to 10.0.0.101: Docker starts before the VM gets its address after a reboot.
LAN clients (ESPHome, Zigbee2MQTT, car-dash later) may connect; anonymous access is off.
