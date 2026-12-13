"""Processing of one asset: copy, encode down a CRF ladder, score, replace in place.

Safety rules:
- the source file must hash to the checksum Immich stored, so a file that was
  already changed (by us or anyone) is never processed;
- the original is copied to the quarantine before the file is touched;
- the new file is written next to the original and swapped in with an atomic
  rename, then read back and hashed;
- Immich's checksum is left as it was, so mobile apps keep recognising the
  video as backed up and do not upload it again.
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
from .immich import Asset, Immich
from .state import State

log = logging.getLogger(__name__)


class Skip(Exception):
    """The asset is fine as it is; not an error."""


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
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _copy_synced(src: str, dst: str) -> None:
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        shutil.copyfileobj(fi, fo, 4 * 1024 * 1024)
        fo.flush()
        os.fsync(fo.fileno())


class Worker:
    def __init__(self, cfg: Config, immich: Immich, state: State):
        self.cfg = cfg
        self.immich = immich
        self.state = state

    # ------------------------------------------------------------------
    def process(self, asset: Asset, force_dry_run: bool | None = None) -> Result:
        dry = self.cfg.dry_run if force_dry_run is None else force_dry_run
        work = Path(self.cfg.work_dir) / asset.id
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        started = time.time()
        try:
            result = self._process(asset, work, dry)
        except Skip as exc:
            result = Result("skipped", str(exc))
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the queue
            log.exception("asset %s failed", asset.id)
            result = Result("failed", f"{type(exc).__name__}: {exc}"[:300])
        finally:
            shutil.rmtree(work, ignore_errors=True)
        log.info("asset %s %s %s (%.0fs) %s", asset.id, result.status, result.reason,
                 time.time() - started, asset.original_path)
        return result

    # ------------------------------------------------------------------
    def _process(self, asset: Asset, work: Path, dry: bool) -> Result:
        cfg = self.cfg
        local = cfg.to_local(asset.original_path)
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
        # seven times); otherwise read it from storage. Either way it must be
        # byte-identical to what Immich indexed.
        free = shutil.disk_usage(str(work)).free
        if st.st_size * 3 < free:
            src = str(work / f"source{ext}")
            shutil.copyfile(local, src)
        else:
            log.info("asset %s: %.1f GB does not fit scratch space, reading from storage",
                     asset.id, st.st_size / 1e9)
            src = local
        if sha1_file(src) != asset.checksum:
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
            log.info("asset %s crf %d: %.1f MB -> %.1f MB, vmaf %.2f", asset.id, crf,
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

        quarantine = self._replace(asset, local, st, src, out)
        # Record first: from here on the file on disk is the new one
        self.state.record(asset.id, asset.original_path, "replaced", reason="",
                          orig_size=st.st_size, new_size=new_size, crf=crf, vmaf=score,
                          orig_checksum=asset.checksum, new_sha1=sha1_file(out),
                          quarantine_path=quarantine, quarantine_purged=0)
        self.immich.set_file_size(asset.id, new_size)
        self.immich.refresh_metadata(asset.id)
        return result

    # ------------------------------------------------------------------
    def _replace(self, asset: Asset, local: str, st: os.stat_result, src: str, out: str) -> str:
        # Re-check that nothing changed while we were encoding
        now = os.stat(local)
        if (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
            raise Skip("file changed during encoding")
        fresh = self.immich.get_asset(asset.id)
        if fresh is None or fresh.checksum != asset.checksum or fresh.original_path != asset.original_path:
            raise Skip("asset changed in Immich during encoding")

        # 1. Keep the original in the quarantine
        qdir = Path(self.cfg.quarantine_dir) / asset.id
        qdir.mkdir(parents=True, exist_ok=True)
        qfile = str(qdir / os.path.basename(local))
        _copy_synced(src, qfile)
        if os.path.getsize(qfile) != st.st_size:
            raise RuntimeError("quarantine copy has a wrong size")
        (qdir / "asset.json").write_text(json.dumps({
            "assetId": asset.id, "originalPath": asset.original_path,
            "checksum": asset.checksum.hex(), "size": st.st_size, "savedAt": time.time()}))

        # 2. Write the new file beside the original and swap it in atomically
        tmp = os.path.join(os.path.dirname(local), f".{os.path.basename(local)}.squeeze-tmp")
        _copy_synced(out, tmp)
        try:
            os.chmod(tmp, st.st_mode & 0o7777)
            try:
                os.chown(tmp, st.st_uid, st.st_gid)
            except PermissionError:
                pass
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
            os.replace(tmp, local)
            _fsync_dir(os.path.dirname(local))
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

        # 3. Read back what landed on storage
        if sha1_file(local) != sha1_file(out):
            # Put the original back right away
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
    def restore(self, asset_id: str) -> str:
        """Put the quarantined original back and mark the asset as restored."""
        row = self.state.get(asset_id)
        if row is None or row["status"] != "replaced":
            raise RuntimeError(f"asset {asset_id} was not replaced by this tool")
        if row["quarantine_purged"] or not row["quarantine_path"] or not os.path.exists(row["quarantine_path"]):
            raise RuntimeError(f"original of {asset_id} is no longer in the quarantine")
        local = self.cfg.to_local(row["path"])
        if sha1_file(row["quarantine_path"]) != bytes(row["orig_checksum"]):
            raise RuntimeError("quarantined file does not match the original checksum")
        self._restore_file(row["quarantine_path"], local)
        self.immich.set_file_size(asset_id, row["orig_size"])
        self.immich.refresh_metadata(asset_id)
        self.immich.drop_checksum_report(asset_id)
        self.state.record(asset_id, row["path"], "restored", reason="restored by user")
        return local

    # ------------------------------------------------------------------
    def purge_quarantine(self) -> int:
        cutoff = time.time() - self.cfg.quarantine_days * 86400
        purged = 0
        for row in self.state.quarantine_due(cutoff):
            qdir = os.path.dirname(row["quarantine_path"])
            shutil.rmtree(qdir, ignore_errors=True)
            self.state.mark_purged(row["asset_id"])
            purged += 1
        return purged

    def clear_own_integrity_reports(self) -> int:
        """Drop Immich checksum_mismatch reports for files this tool replaced,
        but only when the file on disk is exactly the file this tool wrote."""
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
