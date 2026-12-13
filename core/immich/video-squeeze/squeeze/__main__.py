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
from .worker import Item, Worker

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
        self.immich = None
        version = "disabled"
        if self.cfg.immich_enabled:
            self.immich = Immich(self.cfg)
            version = self.immich.check_compatibility()
        self.worker = Worker(self.cfg, self.immich, self.state)
        log.info("Immich %s, folders=%s, dry_run=%s, vmaf_target=%s, crf_ladder=%s, threads=%d",
                 version, self.cfg.folders or "-", self.cfg.dry_run, self.cfg.vmaf_target,
                 self.cfg.crf_ladder, self.cfg.threads_effective())

    # ---- queue ------------------------------------------------------------
    def asset_item(self, a) -> Item:
        return Item(a.id, a.original_path, self.cfg.to_local(a.original_path), a.checksum)

    def immich_items(self) -> list[tuple[int, Item]]:
        if not self.immich:
            return []
        skip = self.state.done_ids(self.cfg.max_attempts)
        return [(a.size or 0, self.asset_item(a)) for a in self.immich.candidates(self.cfg.min_age_days)
                if a.id not in skip]

    def folder_items(self) -> list[tuple[int, Item]]:
        out = []
        cutoff = time.time() - self.cfg.folder_min_age_hours * 3600
        for root_dir in self.cfg.folders:
            for root, dirs, files in os.walk(root_dir):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for name in files:
                    if name.startswith(".") or os.path.splitext(name)[1].lower() not in self.cfg.extensions:
                        continue
                    path = os.path.join(root, name)
                    try:
                        st = os.stat(path)
                    except OSError:
                        continue
                    if max(st.st_mtime, st.st_ctime) > cutoff:
                        continue  # may still be copying
                    item_id = f"file:{path}"
                    if self.state.file_done(item_id, st.st_mtime_ns, self.cfg.max_attempts):
                        continue
                    out.append((st.st_size, Item(item_id, path, path)))
        return out

    def queue(self) -> list[Item]:
        items = self.immich_items() + self.folder_items()
        items.sort(key=lambda x: x[0], reverse=True)  # largest first: most saved per hour
        return [i for _, i in items]

    # ---- processing ---------------------------------------------------------
    def handle(self, item: Item, force_dry_run=None):
        result = self.worker.process(item, force_dry_run)
        if result.status != "replaced":  # replaced rows are written by the worker itself
            mtime = None
            if not item.is_asset:
                try:
                    mtime = os.stat(item.local).st_mtime_ns
                except OSError:
                    pass
            self.state.record(item.id, item.path, result.status, reason=result.reason,
                              orig_size=result.orig_size or None, new_size=result.new_size or None,
                              crf=result.crf, vmaf=result.vmaf, file_mtime=mtime)
        return result

    def resolve(self, ref: str) -> Item | None:
        """An Immich asset id or a file path inside the container."""
        if os.path.sep in ref:
            return Item(f"file:{ref}", ref, ref) if os.path.isfile(ref) else None
        a = self.immich.get_asset(ref) if self.immich else None
        return self.asset_item(a) if a else None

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
        queue, refreshed, last_maintain = [], 0.0, 0.0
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
            self.handle(queue.pop(0))


def main(argv=None):
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    p = argparse.ArgumentParser(prog="squeeze", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="process the queue forever (container default)")
    once = sub.add_parser("once", help="process now, ignoring ACTIVE_HOURS")
    once.add_argument("refs", nargs="*", help="Immich asset ids or file paths; default: next in queue")
    once.add_argument("--count", type=int, default=1, help="how many from the queue")
    mode = once.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="score only, never replace")
    mode.add_argument("--replace", action="store_true", help="replace even if DRY_RUN=true")
    sub.add_parser("scan", help="list the queue with sizes")
    sub.add_parser("status", help="totals so far")
    rest = sub.add_parser("restore", help="put quarantined originals back")
    rest.add_argument("ids", nargs="+", help="Immich asset ids or file:<path> ids")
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
        if args.refs:
            items = [app.resolve(r) for r in args.refs]
            missing = [r for r, i in zip(args.refs, items) if i is None]
            if missing:
                log.error("not found: %s", ", ".join(missing))
                return 1
        else:
            items = app.queue()[: args.count]
        for i in items:
            r = app.handle(i, force)
            print(f"{i.id} {r.status} {r.reason} {r.orig_size / 1e6:.1f}MB -> {r.new_size / 1e6:.1f}MB "
                  f"crf={r.crf} vmaf={r.vmaf}")
    elif args.cmd == "scan":
        sized = app.immich_items() + app.folder_items()
        sized.sort(key=lambda x: x[0], reverse=True)
        for size, i in sized[:50]:
            print(f"{size / 1e6:8.1f}MB {i.id[:40]:40} {i.path}")
        n_files = sum(1 for _, i in sized if not i.is_asset)
        print(f"{len(sized)} videos in queue ({len(sized) - n_files} Immich, {n_files} files), "
              f"{report.gb(sum(s for s, _ in sized))}")
    elif args.cmd == "status":
        s = app.state.summary()
        for status, v in s.items():
            if status.startswith("_"):
                continue
            print(f"{status:9} {v['count']:6}  {report.gb(v['orig'])} -> {report.gb(v['new'])}")
        for reason, n in s["_reasons"]:
            print(f"  {n:5}  {reason}")
    elif args.cmd == "restore":
        for i in args.ids:
            print(f"{i} restored to {app.worker.restore(i)}")
    elif args.cmd == "maintain":
        app.maintain()
    return 0


if __name__ == "__main__":
    sys.exit(main())
