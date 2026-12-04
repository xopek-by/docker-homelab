# seafile

[Seafile](https://www.seafile.com/) is an open-source, cross-platform file hosting and synchronization software
system. It allows you to store files on a central server and access them from personal computers and mobile
devices. Functionally similar to Dropbox or Google Drive, the primary difference is that Seafile is designed
to be self-hosted, giving users more control over their data and infrastructure. Runs on `cloud` (VM 102).

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| seafile | `seafile-server` | `seafileltd/seafile-mc` | 80 (`http://localhost`); NPM on docker-apps proxies `seafile.mbuz.dev` here |
| db | `seafile-database` | `mariadb` | internal; MariaDB for Seafile |
| memcached | `seafile-memcached` | `memcached` | internal; cache |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment; names follow the official 13.0 env file):

- `SEAFILE_VOLUME`, `SEAFILE_MYSQL_VOLUME` - host paths for Seafile and database data.
- `SEAFILE_SERVER_HOSTNAME`, `SEAFILE_SERVER_PROTOCOL`, `TIME_ZONE`.
- `JWT_PRIVATE_KEY` - random string.
- `SEAFILE_MYSQL_DB_PASSWORD`, `INIT_SEAFILE_MYSQL_ROOT_PASSWORD` - database passwords (root password is also used by Seafile on first start).
- `INIT_SEAFILE_ADMIN_EMAIL`, `INIT_SEAFILE_ADMIN_PASSWORD` - only used on first start.

## Deploy

Komodo stack `seafile`, run directory `lab/seafile` (on cloud). Lab stacks use `:latest` and are updated by
the Komodo Global Auto Update (images of this stack are pinned in the compose file).

Without Komodo: create `.env` from `.env.example`, set the variables, then run `docker compose up -d`.

## Notes

- After starting, open the web interface and log in with the admin credentials you provided in the `.env` file.
- The port is not bound to 10.0.0.102: Docker starts before the VM gets its address after a host reboot,
  and the bind would fail.
- The [gdrive-sync](../gdrive-sync/README.md) stack syncs Google Drive into a Seafile library.
