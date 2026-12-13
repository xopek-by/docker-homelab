# immich

[Immich](https://immich.app/) is a free and open-source, self-hosted photo and video management application.
It is designed to be a private alternative to cloud-based services like Google Photos, allowing you to store
and manage your media on your own hardware. This gives you complete control over your data and privacy.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| immich-server | `immich-server` | `ghcr.io/immich-app/immich-server` | 2283 (`http://localhost:2283`) |
| immich-machine-learning | `immich-machine-learning` | `ghcr.io/immich-app/immich-machine-learning` | internal; image tagging and object recognition |
| redis | `immich-redis` | `docker.io/valkey/valkey` | internal; cache |
| database | `immich-postgres` | `ghcr.io/immich-app/postgres` | internal; PostgreSQL for application data |
| video-squeeze | `immich-video-squeeze` | built from `video-squeeze/` | internal; re-encodes original videos in place (profile `squeeze`, off by default) |

## Configuration

Variables (see `.env.example`; in Komodo they go to the stack environment):

- `UPLOAD_LOCATION` - where uploaded files are stored.
- `DB_DATA_LOCATION` - where database files are stored (network shares are not supported for the database).
- `IMMICH_VERSION` - Immich version (compose default is pinned).
- `DB_PASSWORD` - random password for PostgreSQL, only `A-Za-z0-9`.
- `DB_USERNAME`, `DB_DATABASE_NAME` - do not need to be changed.
- `TZ` - optional.

## Deploy

Komodo stack `immich`, run directory `core/immich`.

Renovate groups server and machine-learning into one pull request that is never merged automatically;
the database and valkey images follow the Immich release notes, not Renovate.

Without Komodo: create `.env` from `.env.example`, set `UPLOAD_LOCATION` and `DB_DATA_LOCATION`,
then run `docker compose up -d`.

## Notes

After starting, open the web interface and create a new user. You can also download the mobile apps for
Android and iOS to automatically back up your photos and videos. Do not put Immich behind Authelia forward
auth (the mobile app cannot follow the redirect).

### video-squeeze

A sidecar that re-encodes original videos to HEVC in place, picking the x265 CRF per video so that VMAF stays at
or above `SQUEEZE_VMAF_TARGET`. The Immich checksum is kept, so the mobile app does not upload the video again;
originals stay in the quarantine for 7 days. How it works, settings and caveats: [video-squeeze/README.md](video-squeeze/README.md).

It belongs to the profile `squeeze` and does not start with the stack. Commands:

```
docker compose --profile squeeze build video-squeeze
docker compose --profile squeeze run --rm video-squeeze scan
docker compose --profile squeeze run --rm video-squeeze once <asset-id> --dry-run
docker compose --profile squeeze up -d video-squeeze      # background mode
```

Variables (`SQUEEZE_*` in `.env.example`): an Immich API key for metadata refresh, dry run on or off, VMAF
target, active hours, quarantine path and the Telegram report target.

