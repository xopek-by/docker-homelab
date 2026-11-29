# vaultwarden

[Vaultwarden](https://github.com/dani-garcia/vaultwarden) is a free and open-source password manager that is an
alternative implementation of the Bitwarden server. It is written in the Rust programming language and is
designed to be lightweight and efficient, making it suitable for running on low-powered devices like a
Raspberry Pi. Formerly known as Bitwarden_RS, Vaultwarden is not associated with Bitwarden, Inc.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| vaultwarden | `vaultwarden` | `vaultwarden/server` | 8033 -> 80; served at the `DOMAIN` you set |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `DOMAIN` - public URL of the server.
- `PATH_TO_DATA` - host path for the data.

## Deploy

Komodo stack `vaultwarden`, run directory `core/vaultwarden`. Updates arrive as Renovate pull requests.

Without Komodo: create `.env` from `.env.example`, set `DOMAIN` and `PATH_TO_DATA`,
then run `docker compose up -d`.

## Notes

After starting, open the web interface and create a new user. You can then use the official Bitwarden clients
to connect to your self-hosted server. Do not put Vaultwarden behind Authelia forward auth (clients are not browsers).
