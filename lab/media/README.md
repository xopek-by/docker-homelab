# media

Plex with the *arr stack (Prowlarr, Radarr, Sonarr) and Seerr. Runs on `apps` (VM 101). Torrents are
downloaded by the existing [Transmission over OpenVPN](../../core/transmission/README.md) stack, so all
BitTorrent traffic stays inside NordVPN.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| Plex | `plex` | `lscr.io/linuxserver/plex` | 32400 (host network); media server for the Hisense TV |
| Seerr | `seerr` | `ghcr.io/seerr-team/seerr` | 5055; request page ("I want this movie"), login with Plex |
| Prowlarr | `prowlarr` | `lscr.io/linuxserver/prowlarr` | https://prowlarr.mbuz.uk; indexers (RuTracker, RuTor, ...), synced to Radarr/Sonarr |
| Radarr | `radarr` | `lscr.io/linuxserver/radarr` | https://radarr.mbuz.uk; movies |
| Sonarr | `sonarr` | `lscr.io/linuxserver/sonarr` | https://sonarr.mbuz.uk; TV shows |
| Watchdog | `media-watchdog` | `python:3.13-alpine` | none; Telegram alerts for stuck requests and downloads, unreadable library files and Plex playback errors (see below) |

Prowlarr, Radarr and Sonarr publish no external ports (bound to 127.0.0.1 only). They sit on the `proxy` network
with NPM and use `AuthenticationMethod=External` in `config.xml`: login is done
by Authelia forward-auth (proxy host "Advanced" tab, same as Mealie). Inside
the stack they talk to each other by container name with API keys.

## Configuration

- Variables (see `.env.example`): `PUID`, `PGID`, `TZ`, `CONFIG_ROOT`, `MEDIA_ROOT`, `PLEX_CLAIM`
  (one-time token from https://www.plex.tv/claim, valid 4 minutes, only for the first start),
  and for the watchdog `TG_CHAT_ID`, `TG_TOPIC_ID`, `STUCK_HOURS`, `REALERT_HOURS`, `CHECK_INTERVAL`.
- The Telegram bot token is read from `/opt/docker_data/telegram/BOT_TOKEN`.
- App configs (SQLite) are on the VM disk in `/opt/docker_data/<app>`, never on the SMB share.
- Watchdog state: `/opt/docker_data/media-watchdog/state.json`.

## Deploy

Komodo stack `media`, run directory `lab/media`. Lab stacks use `:latest` and are updated by the Komodo Global
Auto Update.

## Notes

### Storage

Everything lives on the TrueNAS SMB share mounted at `/mnt/media` on the VM:

```
/mnt/media/transmission/completed/{radarr,sonarr}   <- Transmission downloads (seeding)
/mnt/media/library/movies                           <- Radarr library (Plex)
/mnt/media/library/tv                               <- Sonarr library (Plex)
```

Radarr and Sonarr mount the whole share as `/mnt/media`, so an import is a
hardlink: one copy on disk serves both seeding and Plex. Hardlinks were tested
on this CIFS mount. Transmission sees the share as `/data`, hence the remote
path mapping `transmission-openvpn: /data/ -> /mnt/media/transmission/` in
Radarr and Sonarr.

The share must be mounted with `nolease` (`/etc/fstab` on apps). Without it,
while Transmission seeds a file, TrueNAS (Samba 4.20) rejects opening the same
inode under its library name with INVALID_PARAMETER: Plex gets "Invalid
argument" and shows "Conversion failed. The transcoder exited due to an error"
(2026-11-30). The watchdog's readability check catches this.

App configs (SQLite) are on the VM disk in `/opt/docker_data/<app>`, never on
the SMB share.

### Quality policy: Direct Play, no transcoding

The host has no GPU, so files must play on the TV as they are:

- 1080p only (WEB-DL, WEBRip, Bluray encodes). 2160p, Remux and BR-DISK are
  not allowed; a 4K picture is not worth the size on a 42" TV.
- Size limits per minute of runtime keep a 2 h movie around 3-6 GB and a
  45 min episode around 1-2 GB.
- H.264 and HEVC are both fine for the TV.
- Russian audio track is required, the original track is preferred
  (custom formats in Radarr/Sonarr).
- Text subtitles (SRT) only; image subtitles (PGS) make Plex burn them in on
  the CPU.

If Plex still transcodes (usually DTS/TrueHD audio), only the audio is
converted, which is cheap.

### Connections

- Radarr/Sonarr join the `transmission_default` network and use
  `transmission-openvpn:9091`. Going through the host port does not work:
  the VPN container would send replies into the tunnel.
- Notifications go to the Telegram group Homelab.

### What is configured

Set up on 2026-11-11, size tiers added on 2026-11-28.

- Radarr/Sonarr: profile `1080p Direct Play` (the only one). Size limits in MB
  per minute: 1080p 5/25/85 in Radarr (2 h movie up to ~10 GB), 5/25/60 in
  Sonarr; 720p 3/15/35. Custom formats: Russian audio +100, Original audio +50,
  HEVC +10, Russian subs only (`Sub RUS`) -100, Dolby Vision -1000,
  Hardcoded subs -1000, 3D -10000. Minimum score 40, upgrades continue until
  150 (Russian + original, not oversized).
- Radarr size tiers: custom format `Oversized` (> 8 GB) -55, so a compact
  release always wins over a big one, and a big file is replaced once a
  compact one appears. Delay profile: torrents wait 60 min after publication
  unless the score is >= 150 (ideal release), so fresh releases get a chance
  to be compact; older releases are grabbed at once.
- Prowlarr: RuTor, NoNaMe Club, NewStudio (public, "RUS" appended to titles),
  synced to Radarr/Sonarr with category 8000 added. RuTracker needs an
  account: add it in Prowlarr with "Add RUS to title" enabled.
- Notifications: Telegram group Homelab, topic Media.
- Plex preferences: transcoder temp in `/transcode` (tmpfs), scheduled library
  scan every 15 min (no inotify on SMB), video preview thumbnails off.

### First run (manual steps)

1. Plex: open `http://10.0.0.101:32400/web` from the LAN, sign in, add
   libraries Movies -> `/library/movies` and TV Shows -> `/library/tv`.
   On the TV, set the Plex client quality to Original / Maximum.
2. Seerr: open `http://10.0.0.101:5055`, sign in with Plex, add Radarr
   (`http://radarr:7878`) and Sonarr (`http://sonarr:8989`), profile
   `1080p Direct Play`.

### Watchdog

`watchdog/watchdog.py` runs every 30 minutes in a plain `python:3.13-alpine`
container and posts to the Telegram topic Media when:

- a Seerr request is approved for more than `STUCK_HOURS` (3) but Radarr/Sonarr
  has neither the file nor a download (for TV: aired, monitored episodes only).
  It re-triggers the search once, then reports;
- a download has made no progress for `STUCK_HOURS`, or is blocked on import;
- a video file in the Plex library can't be opened (it reads the first 64 KB of
  every file through a read-only mount of `/mnt/media/library`). One message lists
  all new unreadable files; if a read hangs for 30 s it reports the share as hung;
- the Plex log (`Logs/` of Plex, read-only) has transcoder errors since the
  previous run: file name, number of attempts and the error. Files already
  reported as unreadable are skipped.

The same problem is reported again at most once per `REALERT_HOURS` (24).
State: `/opt/docker_data/media-watchdog/state.json`.
