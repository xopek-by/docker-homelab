# bookstack

[BookStack](https://www.bookstackapp.com/) is a free and open-source platform for organizing and storing
information, essentially functioning as a wiki or documentation system. It is designed to be simple,
self-hosted, and easy to use.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| bookstack | `bookstack` | `lscr.io/linuxserver/bookstack` | 6875 -> 80 (the URL set in `APP_URL`) |
| bookstack-database | `bookstack-database` | `lscr.io/linuxserver/mariadb` | internal; MariaDB for BookStack |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `DB_USER_PASS`, `DB_ROOT_PASS` - passwords of the BookStack and root MySQL users.
- `PATH_TO_CONFIG` - directory where BookStack stores its files.
- `PATH_TO_DB` - directory where MySQL data is stored.
- `TZ` - timezone.
- `APP_URL` - the IP:port or URL the application is accessed on (e.g. `http://192.168.1.1:6875` or `https://bookstack.mydomain.com`).

## Deploy

Komodo stack `bookstack`, run directory `lab/bookstack`. Lab stacks use `:latest` and are updated by the
Komodo Global Auto Update.

Without Komodo: create `.env` from `.env.example`, set the variables, then run `docker compose up -d`.

## Notes

After starting, open the URL from `APP_URL` and log in with the default credentials:

-   **Email**: `admin@admin.com`
-   **Password**: `password`

You will be prompted to change the password after your first login.
