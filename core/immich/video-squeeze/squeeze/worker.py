"""Processing of one video: copy, encode down a CRF ladder, score, replace in place.

Two kinds of items share the pipeline:
- Immich assets: the source must hash to the checksum Immich stored, and after
  the swap the file size and metadata are refreshed in Immich. Immich's
  checksum is left as it was, so mobile apps keep the video as backed up.
- Plain files in FOLDERS: no Immich, the file must not change while we work.

Safety rules for both:
- the original is copied to the quarantine before the file is touched;
- the new file is written next to the original and swapped in with an atomic
  rename, then read back and hashed; on mismatch the original goes back.
"""
import hashlib
import json
import logging
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from . import media
from .config import Config
from .immich import Immich
from .state import State

log = logging.getLogger(__name__)


class Skip(Exception):
    """The video is fine as it is; not an error."""


@dataclass
class Item:
    id: str                       # Immich asset id, or "file:<path>"
    path: str                     # path as stored in state (Immich path, or local path for files)
    local: str                    # path inside this container
    checksum: bytes | None = None  # Immich checksum; None for plain files

    @property
    def is_asset(self) -> bool:
        return self.checksum is not None


@dataclass
class Result:
    status: str
    reason: str = ""
    orig_size: int = 0
    new_size: int = 0
    crf: int | None = None
    vmaf: float | None = None


def sha1_file(path: str) -> bytes:
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.digest()


def _fsync_dir(path: str) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass  # some network filesystems refuse fsync on directories
    finally:
        os.close(fd)


def _copy_synced(src: str, dst: str) -> None:
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        shutil.copyfileobj(fi, fo, 4 * 1024 * 1024)
        fo.flush()
        os.fsync(fo.fileno())


class Worker:
    def __init__(self, cfg: Config, immich: Immich | None, state: State):
        self.cfg = cfg
        self.immich = immich
        self.state = state

    # ------------------------------------------------------------------
    def process(self, item: Item, force_dry_run: bool | None = None) -> Result:
        dry = self.cfg.dry_run if force_dry_run is None else force_dry_run
        work = Path(self.cfg.work_dir) / hashlib.sha1(item.id.encode()).hexdigest()[:16]
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        started = time.time()
        try:
            result = self._process(item, work, dry)
        except Skip as exc:
            result = Result("skipped", str(exc))
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the queue
            log.exception("%s failed", item.id)
            result = Result("failed", f"{type(exc).__name__}: {exc}"[:300])
        finally:
            shutil.rmtree(work, ignore_errors=True)
        log.info("%s %s %s (%.0fs) %s", item.id, result.status, result.reason,
                 time.time() - started, item.path)
        return result

    # ------------------------------------------------------------------
    def _process(self, item: Item, work: Path, dry: bool) -> Result:
        cfg = self.cfg
        local = item.local
        ext = os.path.splitext(local)[1].lower()
        if ext not in cfg.extensions:
            raise Skip(f"extension {ext}")
        st = os.stat(local)

        src_probe = media.probe(local)
        if cfg.skip_dolby_vision and src_probe.dolby_vision:
            raise Skip("dolby vision")
        if src_probe.duration < 1:
            raise Skip("shorter than 1s")
        if src_probe.bpp < cfg.min_bpp:
            raise Skip(f"already efficient (bpp {src_probe.bpp:.3f})")

        # Work on a local copy when scratch space allows (the source is read up to
        # seven times); otherwise read it from storage.
        free = shutil.disk_usage(str(work)).free
        if st.st_size * 3 < free:
            src = str(work / f"source{ext}")
            shutil.copyfile(local, src)
        else:
            log.info("%s: %.1f GB does not fit scratch space, reading from storage",
                     item.id, st.st_size / 1e9)
            src = local
        if item.is_asset and sha1_file(src) != item.checksum:
            raise Skip("file differs from Immich checksum")

        src_frames = media.count_frames(src, cfg.decode_threads)
        best = None
        for crf in cfg.crf_ladder:
            out = str(work / f"crf{crf}{ext}")
            media.encode(cfg, src, out, crf, src_probe.pix_fmt)
            media.verify(src_probe, src_frames, media.probe(out))
            new_size = os.path.getsize(out)
            if new_size > st.st_size * (1 - cfg.min_savings):
                # Milder CRF values only get bigger: stop here
                raise Skip(f"saving below {cfg.min_savings:.0%} at crf {crf}")
            score = media.vmaf(cfg, out, src, str(work / f"vmaf{crf}.json"))
            log.info("%s crf %d: %.1f MB -> %.1f MB, vmaf %.2f", item.id, crf,
                     st.st_size / 1e6, new_size / 1e6, score)
            if score >= cfg.vmaf_target:
                best = (crf, out, new_size, score)
                break
        if best is None:
            raise Skip(f"vmaf below {cfg.vmaf_target} at every crf")
        crf, out, new_size, score = best
        result = Result("dryrun" if dry else "replaced", "", st.st_size, new_size, crf, score)
        if dry:
            return result

        quarantine = self._replace(item, st, src, out)
        # Record first: from here on the file on disk is the new one
        new_st = os.stat(local)
        self.state.record(item.id, item.path, "replaced", reason="",
                          orig_size=st.st_size, new_size=new_size, crf=crf, vmaf=score,
                          orig_checksum=item.checksum or sha1_file(quarantine),
                          new_sha1=sha1_file(out), quarantine_path=quarantine,
                          quarantine_purged=0, file_mtime=new_st.st_mtime_ns)
        if item.is_asset and self.immich:
            self.immich.set_file_size(item.id, new_size)
            self.immich.refresh_metadata(item.id)
        return result

    # ------------------------------------------------------------------
    def _replace(self, item: Item, st: os.stat_result, src: str, out: str) -> str:
        local = item.local
        # Re-check that nothing changed while we were encoding
        now = os.stat(local)
        if (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
            raise Skip("file changed during encoding")
        if item.is_asset and self.immich:
            fresh = self.immich.get_asset(item.id)
            if fresh is None or fresh.checksum != item.checksum or fresh.original_path != item.path:
                raise Skip("asset changed in Immich during encoding")

        # 1. Keep the original in the quarantine
        qdir = Path(self.cfg.quarantine_dir) / hashlib.sha1(item.id.encode()).hexdigest()[:16]
        qdir.mkdir(parents=True, exist_ok=True)
        qfile = str(qdir / os.path.basename(local))
        _copy_synced(src, qfile)
        if os.path.getsize(qfile) != st.st_size:
            raise RuntimeError("quarantine copy has a wrong size")
        (qdir / "item.json").write_text(json.dumps({
            "id": item.id, "path": item.path,
            "checksum": item.checksum.hex() if item.checksum else None,
            "size": st.st_size, "savedAt": time.time()}))

        # 2. Write the new file beside the original and swap it in atomically
        tmp = os.path.join(os.path.dirname(local), f".{os.path.basename(local)}.squeeze-tmp")
        _copy_synced(out, tmp)
        try:
            try:
                os.chmod(tmp, st.st_mode & 0o7777)
                os.chown(tmp, st.st_uid, st.st_gid)
            except OSError:
                pass  # not every filesystem keeps owners and modes
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
            os.replace(tmp, local)
            _fsync_dir(os.path.dirname(local))
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

        # 3. Read back what landed on storage
        if sha1_file(local) != sha1_file(out):
            self._restore_file(qfile, local, st)
            raise RuntimeError("read-back hash mismatch; original restored")
        return qfile

    def _restore_file(self, qfile: str, local: str, st: os.stat_result | None = None) -> None:
        tmp = os.path.join(os.path.dirname(local), f".{os.path.basename(local)}.squeeze-restore")
        _copy_synced(qfile, tmp)
        if st is not None:
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
        os.replace(tmp, local)
        _fsync_dir(os.path.dirname(local))

    # ------------------------------------------------------------------
    def restore(self, item_id: str) -> str:
        """Put the quarantined original back and mark the item as restored."""
        row = self.state.get(item_id)
        if row is None or row["status"] != "replaced":
            raise RuntimeError(f"{item_id} was not replaced by this tool")
        if row["quarantine_purged"] or not row["quarantine_path"] or not os.path.exists(row["quarantine_path"]):
            raise RuntimeError(f"original of {item_id} is no longer in the quarantine")
        is_asset = not item_id.startswith("file:")
        local = self.cfg.to_local(row["path"]) if is_asset else row["path"]
        if sha1_file(row["quarantine_path"]) != bytes(row["orig_checksum"]):
            raise RuntimeError("quarantined file does not match the original checksum")
        self._restore_file(row["quarantine_path"], local)
        if is_asset and self.immich:
            self.immich.set_file_size(item_id, row["orig_size"])
            self.immich.refresh_metadata(item_id)
            self.immich.drop_checksum_report(item_id)
        self.state.record(item_id, row["path"], "restored", reason="restored by user")
        return local

    # ------------------------------------------------------------------
    def purge_quarantine(self) -> int:
        cutoff = time.time() - self.cfg.quarantine_days * 86400
        purged = 0
        for row in self.state.quarantine_due(cutoff):
            shutil.rmtree(os.path.dirname(row["quarantine_path"]), ignore_errors=True)
            self.state.mark_purged(row["asset_id"])
            purged += 1
        return purged

    def clear_own_integrity_reports(self) -> int:
        """Drop Immich checksum_mismatch reports for files this tool replaced,
        but only when the file on disk is exactly the file this tool wrote."""
        if not self.immich:
            return 0
        replaced = {r["asset_id"]: r for r in self.state.replaced()}
        cleared = 0
        for asset_id, path in self.immich.checksum_mismatch_reports():
            row = replaced.get(asset_id)
            if row is None or row["new_sha1"] is None:
                continue
            try:
                ok = sha1_file(self.cfg.to_local(path)) == bytes(row["new_sha1"])
            except (OSError, ValueError):
                ok = False
            if ok:
                self.immich.drop_checksum_report(asset_id)
                cleared += 1
            else:
                log.warning("integrity report for %s kept: file is not the one this tool wrote", asset_id)
        return cleared
