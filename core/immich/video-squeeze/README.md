# immich-video-squeeze

A sidecar container for [Immich](https://immich.app) that re-encodes your original
videos to HEVC in place, with the quality picked per video by
[VMAF](https://github.com/Netflix/vmaf).

Phones record 4K at 50-150 Mbit/s. The same video encoded carefully by x265 on a
server looks the same at 5-20 Mbit/s. On a test set of 14 phone videos (4K, 30/60
fps, SDR and HLG HDR) this tool cut 3.9 GB to 0.26 GB (x15) with every video at
VMAF 90 or higher.

**Status: early, tested on one library. Keep backups.**

## How it differs from other tools

| | this tool | convert/re-compress tools via the API |
| --- | --- | --- |
| Quality | per video: strongest CRF that still reaches the VMAF target | one CRF for all videos |
| Asset | same asset, file replaced in place | new asset uploaded, old one trashed |
| Faces, descriptions, albums, shared links | kept (nothing changes in Immich) | partly copied |
| Phone app | sees the same checksum, does not upload again | new checksum |
| Depends on | Immich database schema (checked at start) | public API only |

## How it works

For each uploaded video older than `MIN_AGE_DAYS`, largest first:

1. Skip it if it is already efficient (`MIN_BPP`), Dolby Vision, or not mp4/mov.
2. Copy it to local scratch space and check it hashes to the checksum Immich stored.
3. Encode with x265 at each CRF of `CRF_LADDER` (31, 28, 25 by default), keeping
   rotation, frame timestamps, audio, HDR (10-bit, colour tags) and container
   metadata (date, GPS).
4. Check the result: same frame count, duration, audio streams, size. Score it
   with VMAF against the original (both scaled to 1080p, frames paired by index).
   Take the first CRF whose score reaches `VMAF_TARGET`. Give up if none does or
   if the saving is below `MIN_SAVINGS`.
5. Copy the original to the quarantine, write the new file next to the original,
   swap it in with an atomic rename, read it back and hash it.
6. Update the file size in Immich and ask Immich to refresh the metadata.
   **The stored checksum is not changed**, so mobile apps keep the video as
   backed up.
7. Every hour: delete quarantined originals older than `QUARANTINE_DAYS`, and
   remove Immich "checksum mismatch" integrity reports for files this tool
   replaced, but only when the file on disk still hashes to what the tool wrote.
   Any other damage to those files stays reported.

`DRY_RUN=true` (the default) does steps 1-4 only and records what it would save.

### Plain folders

`FOLDERS` (comma-separated paths inside the container) adds video files that are
not in Immich, such as camera or drone footage on a NAS share. They go through
the same encode, score and replace steps, without the Immich checks. Files that
changed in the last `FOLDER_MIN_AGE_HOURS` are left for later (a copy may be in
progress); a file is processed again only if it changes after that. With
`IMMICH_ENABLED=false` the tool works on folders only and needs no database.

## Install

Add the service from `docker-compose.example.yml` to Immich's compose file, create
an Immich API key (permissions: `job.create` and `asset.update`; Immich only refreshes assets owned by the key's user) and set it as
`SQUEEZE_API_KEY` in Immich's `.env`. Start with the dry run:

```sh
docker compose up -d immich-video-squeeze
docker compose exec immich-video-squeeze python3 -m squeeze scan          # queue
docker compose exec immich-video-squeeze python3 -m squeeze once --count 5 --dry-run
docker compose exec immich-video-squeeze python3 -m squeeze status
```

Replace a few videos by hand and check them in the web UI and the mobile app:

```sh
docker compose exec immich-video-squeeze python3 -m squeeze once <asset-id> --replace
docker compose exec immich-video-squeeze python3 -m squeeze restore <asset-id>   # undo, while quarantined
```

Then set `DRY_RUN=false`.

## Settings

| Variable | Default | Meaning |
| --- | --- | --- |
| `DB_HOSTNAME`, `DB_PORT`, `DB_USERNAME`, `DB_PASSWORD`, `DB_DATABASE_NAME` | Immich defaults | Immich database (same names as Immich's `.env`) |
| `IMMICH_ENABLED` | `true` | `false`: folders only, no Immich |
| `FOLDERS` / `FOLDER_MIN_AGE_HOURS` | empty / `24` | plain folders to process, and how long a file must be unchanged |
| `IMMICH_URL` | `http://immich-server:2283` | Immich server |
| `IMMICH_API_KEY` | | for metadata refresh after a replacement |
| `IMMICH_MEDIA_PATH` / `LOCAL_MEDIA_PATH` | `/usr/src/app/upload` | upload folder inside Immich / inside this container |
| `DRY_RUN` | `true` | score only, never replace |
| `VMAF_TARGET` | `90` | minimum VMAF (95+: no visible difference side by side; 90: hard to see) |
| `CRF_LADDER` | `31,28,25` | x265 CRF values to try, strongest first |
| `X265_PRESET` | `medium` | `slow` is ~2x slower for little gain on phone video |
| `MIN_AGE_DAYS` | `30` | leave recent videos alone |
| `MIN_SAVINGS` | `0.30` | skip when the result is not at least 30 % smaller |
| `MIN_BPP` | `0.06` | skip sources already below this many bits per pixel per frame |
| `SKIP_DOLBY_VISION` | `true` | x265 cannot keep Dolby Vision metadata |
| `ACTIVE_HOURS` | empty (always) | e.g. `01:00-07:00` |
| `THREADS` / `DECODE_THREADS` | all CPUs / `2` | more decoder threads cost a lot of memory on 4K |
| `QUARANTINE_DAYS` | `7` | how long originals are kept |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID`, `REPORT_TIME` | | daily report |
| `TESTED_IMMICH_MAJOR` / `ALLOW_UNTESTED_IMMICH` | `3` / `false` | refuse to run on untested Immich majors |

## Resources

x265 on CPU: a 4K 60 fps clip encodes at roughly 5-7 frames/s on 10 vCPUs of a
Xeon W-2135, so expect about a week per 1000 phone videos. Memory: under 3 GB
with `DECODE_THREADS=2`; keep `mem_limit` so a heavy file cannot starve Immich.
The quarantine needs room for `QUARANTINE_DAYS` worth of originals.

## Caveats

- Not an official Immich tool. It writes to Immich's database (file size,
  integrity reports) and checks the schema at start; a new Immich major release
  needs a new tested version of this tool.
- Downloading the original from Immich returns the re-encoded file.
- HDR10+ dynamic metadata and Dolby Vision are not kept (Dolby Vision is skipped).
- Live/motion photo video parts and external libraries are not touched.
