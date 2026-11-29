# mealie

[Mealie](https://mealie.io/) is a self-hosted, open-source application for managing recipes and planning meals.
It is designed to be a centralized place for your recipes, allowing you to store, organize, and access them
from any device.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| mealie | `mealie` | `ghcr.io/mealie-recipes/mealie` | 9925 -> 9000 (`http://localhost:9925`) |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `DATA_FOLDER` - where Mealie data is stored.
- `YOUR_DOMAIN` - URL for your domain; the compose file passes it to Mealie as `BASE_URL`.
  (`.env.example` currently names this variable `BASE_URL`, which the compose file does not read.)

## Deploy

Komodo stack `mealie`, run directory `lab/mealie`. Lab stacks use `:latest` and are updated by the
Komodo Global Auto Update.

Without Komodo: create `.env` from `.env.example`, set `DATA_FOLDER` and `YOUR_DOMAIN`,
then run `docker compose up -d`.

## Notes

After starting, open the web interface and create a new user. You can then start adding your recipes and
planning your meals. Login is done by Authelia forward-auth (NPM proxy host "Advanced" tab).
