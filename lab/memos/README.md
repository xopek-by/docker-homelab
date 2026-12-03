# memos

[Memos](https://usememos.com/) diary. Runs on `apps` (VM 101).

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| memos | `memos` | `ghcr.io/usememos/memos:stable` | https://memos.mbuz.dev (LAN and Tailscale only); no published port, NPM forwards to `memos:5230` |

## Configuration

- Data: `/opt/docker_data/memos` (SQLite `memos_prod.db` + attachments), backed up by PBS with the VM.
- The container sits in the `proxy` network.
- Auth: Memos' own login.

## Deploy

Komodo stack `memos`, run directory `lab/memos`. Komodo auto-update like the rest of `lab/`.

## Notes

The first account created becomes the admin; after that disable sign-ups in Settings -> System.
