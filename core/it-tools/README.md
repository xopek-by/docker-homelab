# it-tools

[IT-Tools](https://it-tools.tech/) is a collection of over 80 developer utilities in one place. This
includes tools for cryptography, data conversion, web development, and more.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| it-tools | `it-tools` | `corentinth/it-tools` | 8182 -> 80 (`http://localhost:8182`) |

## Configuration

No variables or secrets.

## Deploy

Komodo stack `it-tools`, run directory `core/it-tools`. Updates arrive as Renovate pull requests.

Without Komodo: run `docker compose up -d`.

## Notes

No special setup is required. Just open the web interface and you will have access to all the tools.
