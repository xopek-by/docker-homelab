# gdrive-sync

One-way sync of "My Drive" into the Seafile library **Google Drive**, every
15 minutes (`SYNC_INTERVAL`). Runs on `cloud` (VM 102) next to Seafile as
[rclone](https://rclone.org/) in a loop (`sync.sh`).

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| gdrive-sync | `gdrive-sync` | `rclone/rclone` | no published port |

## Configuration

Variables (see `.env.example`): `TIME_ZONE`, `SYNC_INTERVAL` (seconds between runs), `MAX_DELETE`,
`CONFIG_DIR` (default `/opt/docker_data/gdrive-sync`), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
`TELEGRAM_THREAD_ID` (Telegram alerts, Homelab group, Alerts topic).

| Path | What |
| --- | --- |
| `sync.sh` | The loop (this directory is mounted as `/app`, picked up on restart) |
| `setup.sh` | One-time creation of `rclone.conf` |
| `/opt/docker_data/gdrive-sync/rclone.conf` | Google token + Seafile credentials (not in git) |
| `/opt/docker_data/gdrive-sync/sync.log` | rclone log of all runs (last 20000 lines) |

## Deploy

Komodo stack `gdrive-sync`, run directory `lab/gdrive-sync` (on `cloud`). Lab stacks use `:latest` and are
updated by the Komodo Global Auto Update. Do the one-time setup below first.

Operations:

- Run now: `docker restart gdrive-sync`.
- Token expired / revoked: repeat steps 2-3 of the setup.
- Full log: `sudo tail -f /opt/docker_data/gdrive-sync/sync.log`.

## Notes

### Behaviour

- Drive is the source of truth: files deleted in Drive are deleted in Seafile
  as well. They stay recoverable from the library history / trash in Seafile.
- A run that would delete more than `MAX_DELETE` files stops and alerts
  instead (protects against an empty or broken Drive listing).
- Google Docs/Sheets/Slides/Drawings are exported as docx/xlsx/pptx/svg.
  Forms, Sites and Maps cannot be exported and are skipped.
- Files Google flagged as malware are downloaded anyway (`--drive-acknowledge-abuse`).
- "Shared with me" and the Drive trash are not synced.
- Google access is read-only (`drive.readonly` scope).
- Telegram (Homelab group, Alerts topic) gets a message on the first failed
  run and on recovery, not on every run.
- Uploads go through NPM (`seafile.mbuz.dev`), whose default body limit is
  2000 MB, so single files bigger than ~2 GB will fail.

### One-time setup

1. **Seafile sync user.** In Seafile: System Admin -> Users -> Add user, e.g.
   `gdrive-sync@mbuz.uk` with a long random password, no 2FA. A separate
   account keeps the sync away from your own libraries. When the library has
   been created, share it with your own account (read-only is enough).
2. **Google token.** On a PC with a browser and
   [rclone](https://rclone.org/downloads/) installed:

   ```
   rclone authorize "drive" "eyJzY29wZSI6ImRyaXZlLnJlYWRvbmx5In0"
   ```

   (the base64 is `{"scope":"drive.readonly"}`). Log in to Google and copy the
   JSON line printed between the arrows.
3. **rclone.conf.** On `cloud`, from the Komodo checkout of this directory
   (or a copy of `setup.sh`):

   ```
   sudo sh setup.sh
   ```

   Paste the token, the Seafile user and password. The script checks both
   remotes and creates the library.
4. The container picks up the config within a minute: `docker logs -f gdrive-sync`.
