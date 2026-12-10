# baby-cam

Baby monitor page for the nursery camera (Reolink E1 Pro, 10.0.0.40): a full-screen live view
with sound that can be installed on a phone as an app (PWA, "Малыш"). Made so the family can
watch the baby without access to Home Assistant.

## Services

| Service | Container | Image | URL/port |
| --- | --- | --- | --- |
| baby-cam | `baby-cam` | `nginx` (alpine) | https://baby.mbuz.dev (LAN + Tailscale, Authelia), internal 80 |

## Data flow

camera main stream (RTSP 554) → go2rtc inside Frigate (stream `baby`, `core/frigate/config.yml`)
→ Frigate's internal port 5000 `/live/mse/api/ws` → NPM location `/api/ws` on baby.mbuz.dev
(only `src=baby`) → go2rtc player (`video-rtc.js`) in the browser.

- This container serves static files only; video does not pass through it.
- Modes: MSE (H.264 + the camera's AAC audio, about 1 s delay), HLS for older iPhones, MJPEG as a
  last resort. WebRTC is off because its media port (8555) is not published.
- go2rtc connects to the camera only while the page is open; the player stops when the app goes to
  the background.

## Files

- `www/index.html`, `www/manifest.webmanifest`, `www/icons/` (moon icon, rendered from SVG).
- `www/video-rtc.js`, `www/video-stream.js`: go2rtc player, copied from go2rtc v1.9.14 (MIT,
  https://github.com/AlexxIT/go2rtc/tree/v1.9.14/www). Keep them in step with the go2rtc version
  inside Frigate (`docker exec frigate go2rtc --version`) after Frigate upgrades.
- `nginx.conf`: static files, no-cache for the page.

## Publishing and access

NPM proxy host `baby.mbuz.dev` → `http://baby-cam:80`, Advanced tab: allow LAN + Tailscale,
Authelia forward-auth; `/api/ws` goes to `http://frigate:5000/live/mse/api/ws` and returns 403 for
any stream other than `baby`; `/manifest.webmanifest` and `/icons/` skip Authelia so the phone can
install the app.

Authelia: rule `baby.mbuz.dev` → `one_factor` for group `family` (password, "remember me" keeps
the session a month); every other `*.mbuz.dev` host is limited to group `admins`, so a family
account opens only this page.

## Monitoring

Zabbix host `baby-cam` "Baby cam" (LAN proxy group), web scenario "Baby cam" every 2 min: manifest 200 and
`/` → 302 to Authelia; trigger "Baby cam (baby.mbuz.dev): page unavailable in LAN" (Average,
two failures in a row).

## Install on a phone

Open https://baby.mbuz.dev on the home Wi-Fi, log in with "Remember me", then
iPhone: Share → "На экран Домой"; Android Chrome: menu → "Установить приложение".
Own buttons (sound, full screen) instead of the native controls, so there is no timeline; they fade after 4 s, a tap brings them back. Browsers may start the video muted: tap the sound button.
