"""Short reports: log lines and an optional Telegram message."""
import json
import logging
import urllib.request

from .config import Config

log = logging.getLogger(__name__)


def gb(n: int) -> str:
    return f"{n / 1e9:.1f} GB"


def daily_text(period: dict, total: dict, remaining: int, dry_run: bool) -> str:
    """At most four short lines: done, saved, problems, link."""
    rep = period.get("replaced", {"count": 0, "orig": 0, "new": 0})
    dry = period.get("dryrun", {"count": 0, "orig": 0, "new": 0})
    tot = total.get("replaced", {"count": 0, "orig": 0, "new": 0})
    lines = []
    if dry_run:
        lines.append(f"Video squeeze (dry run): {dry['count']} videos scored, "
                     f"would save {gb(dry['orig'] - dry['new'])}")
    else:
        lines.append(f"Video squeeze: {rep['count']} videos re-encoded, "
                     f"saved {gb(rep['orig'] - rep['new'])} in 24h")
        lines.append(f"Total {tot['count']} videos, {gb(tot['orig'] - tot['new'])} saved; {remaining} left")
    failed = period.get("failed", {}).get("count", 0)
    skipped = period.get("skipped", {}).get("count", 0)
    if failed or skipped:
        top = ", ".join(f"{r} ({n})" for r, n in period.get("_reasons", [])[:2])
        lines.append(f"Skipped {skipped}, failed {failed}: {top}")
    return "\n".join(lines)


def send(cfg: Config, text: str) -> None:
    log.info("report: %s", text.replace("\n", " | "))
    if not (cfg.telegram_token and cfg.telegram_chat_id):
        return
    if cfg.report_url:
        text += f"\n{cfg.report_url}"
    body = {"chat_id": cfg.telegram_chat_id, "text": text, "disable_web_page_preview": True}
    if cfg.telegram_thread_id:
        body["message_thread_id"] = int(cfg.telegram_thread_id)
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{cfg.telegram_token}/sendMessage",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as exc:  # noqa: BLE001 - a lost report must not stop processing
        log.warning("telegram report failed: %s", exc)
