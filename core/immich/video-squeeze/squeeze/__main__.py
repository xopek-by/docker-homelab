"""Command line: run (daemon), once, scan, status, restore, maintain."""
import argparse
import logging
import os
import sys
import time
from datetime import datetime, timedelta

from . import report
from .config import Config
from .immich import Immich, SchemaError
from .state import State
from .worker import Worker

log = logging.getLogger("squeeze")


def in_window(spec: str, now: datetime) -> bool:
    """True when now falls into "HH:MM-HH:MM" (may cross midnight); empty spec = always."""
    if not spec.strip():
        return True
    start_s, end_s = spec.replace(" ", "").split("-")
    start = datetime.strptime(start_s, "%H:%M").time()
    end = datetime.strptime(end_s, "%H:%M").time()
    t = now.time()
    return start <= t < end if start < end else (t >= start or t < end)


class App:
    def __init__(self):
        self.cfg = Config()
        self.state = State(self.cfg.state_dir)
        self.immich = Immich(self.cfg)
        self.version = self.immich.check_compatibility()
        self.worker = Worker(self.cfg, self.immich, self.state)
        log.info("Immich %s, dry_run=%s, vmaf_target=%s, crf_ladder=%s, threads=%d",
                 self.version, self.cfg.dry_run, self.cfg.vmaf_target, self.cfg.crf_ladder,
                 self.cfg.threads_effective())

    def queue(self):
        skip = self.state.done_ids(self.cfg.max_attempts)
        return [a for a in self.immich.candidates(self.cfg.min_age_days) if a.id not in skip]

    def handle(self, asset, force_dry_run=None):
        result = self.worker.process(asset, force_dry_run)
        if result.status != "replaced":  # replaced rows are written by the worker itself
            self.state.record(asset.id, asset.original_path, result.status, reason=result.reason,
                              orig_size=result.orig_size or None, new_size=result.new_size or None,
                              crf=result.crf, vmaf=result.vmaf)
        return result

    def maintain(self):
        purged = self.worker.purge_quarantine()
        cleared = self.worker.clear_own_integrity_reports()
        if purged or cleared:
            log.info("maintenance: %d quarantined originals purged, %d integrity reports cleared",
                     purged, cleared)

    def maybe_report(self, remaining: int):
        now = datetime.now()
        due = datetime.combine(now.date(), datetime.strptime(self.cfg.report_time, "%H:%M").time())
        last = float(self.state.meta_get("last_report", "0") or 0)
        if now < due or last >= due.timestamp():
            return
        since = last or (now - timedelta(days=1)).timestamp()
        text = report.daily_text(self.state.summary(since), self.state.summary(), remaining, self.cfg.dry_run)
        report.send(self.cfg, text)
        self.state.meta_set("last_report", str(now.timestamp()))

    def run(self):
        queue, refreshed = [], 0.0
        last_maintain = 0.0
        while True:
            if time.time() - last_maintain > 3600:
                self.maintain()
                last_maintain = time.time()
            if not queue or time.time() - refreshed > 3600:
                queue, refreshed = self.queue(), time.time()
            self.maybe_report(len(queue))
            if not queue or not in_window(self.cfg.active_hours, datetime.now()):
                time.sleep(60)
                continue
            asset = queue.pop(0)
            self.handle(asset)


def main(argv=None):
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    p = argparse.ArgumentParser(prog="squeeze", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="process the queue forever (container default)")
    once = sub.add_parser("once", help="process assets now, ignoring ACTIVE_HOURS")
    once.add_argument("asset_ids", nargs="*", help="asset ids; default: next in queue")
    once.add_argument("--count", type=int, default=1, help="how many from the queue")
    mode = once.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="score only, never replace")
    mode.add_argument("--replace", action="store_true", help="replace even if DRY_RUN=true")
    sub.add_parser("scan", help="list the queue with sizes")
    sub.add_parser("status", help="totals so far")
    rest = sub.add_parser("restore", help="put quarantined originals back")
    rest.add_argument("asset_ids", nargs="+")
    sub.add_parser("maintain", help="purge old quarantine, clear own integrity reports")
    args = p.parse_args(argv)

    try:
        app = App()
    except SchemaError as exc:
        log.error("%s", exc)
        return 2

    if args.cmd == "run":
        app.run()
    elif args.cmd == "once":
        force = True if args.dry_run else (False if args.replace else None)
        if args.asset_ids:
            assets = [app.immich.get_asset(i) for i in args.asset_ids]
            missing = [i for i, a in zip(args.asset_ids, assets) if a is None]
            if missing:
                log.error("not found or not active: %s", ", ".join(missing))
                return 1
        else:
            assets = app.queue()[: args.count]
        for a in assets:
            r = app.handle(a, force)
            print(f"{a.id} {r.status} {r.reason} {r.orig_size / 1e6:.1f}MB -> {r.new_size / 1e6:.1f}MB "
                  f"crf={r.crf} vmaf={r.vmaf}")
    elif args.cmd == "scan":
        q = app.queue()
        total = sum(a.size or 0 for a in q)
        for a in q[:50]:
            print(f"{a.id} {(a.size or 0) / 1e6:8.1f}MB {a.file_created_at:%Y-%m-%d} {a.original_path}")
        print(f"{len(q)} videos in queue, {report.gb(total)}")
    elif args.cmd == "status":
        s = app.state.summary()
        for status, v in s.items():
            if status.startswith("_"):
                continue
            print(f"{status:9} {v['count']:6}  {report.gb(v['orig'])} -> {report.gb(v['new'])}")
        for reason, n in s["_reasons"]:
            print(f"  {n:5}  {reason}")
    elif args.cmd == "restore":
        for i in args.asset_ids:
            print(f"{i} restored to {app.worker.restore(i)}")
    elif args.cmd == "maintain":
        app.maintain()
    return 0


if __name__ == "__main__":
    sys.exit(main())
