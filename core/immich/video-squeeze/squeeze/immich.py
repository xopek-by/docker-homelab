"""Access to Immich: its PostgreSQL database and its HTTP API.

Only a few columns are read and only two things are written:
asset_exif."fileSizeInByte" of a replaced asset, and integrity_report rows of
type checksum_mismatch that this tool caused (and has verified).
"""
import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime

import psycopg

from .config import Config

log = logging.getLogger(__name__)

# Columns this tool depends on; checked at startup so a schema change in a new
# Immich release stops the tool instead of letting it write the wrong thing.
REQUIRED_COLUMNS = {
    "asset": {"id", "type", "originalPath", "fileCreatedAt", "checksum", "deletedAt",
              "status", "visibility", "isOffline", "isExternal", "libraryId", "duration"},
    "asset_exif": {"assetId", "fileSizeInByte"},
    "integrity_report": {"type", "path", "assetId"},
}


@dataclass
class Asset:
    id: str
    original_path: str
    checksum: bytes
    file_created_at: datetime
    size: int | None


class SchemaError(RuntimeError):
    pass


class Immich:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.conn = psycopg.connect(
            host=cfg.db_host, port=cfg.db_port, user=cfg.db_user,
            password=cfg.db_password, dbname=cfg.db_name, autocommit=True)

    # ---- startup checks -------------------------------------------------
    def server_version(self) -> str:
        data = self._api("GET", "/api/server/version", auth=False)
        return f"{data['major']}.{data['minor']}.{data['patch']}"

    def check_compatibility(self) -> str:
        version = self.server_version()
        major = int(version.split(".")[0])
        if major not in self.cfg.tested_immich_major and not self.cfg.allow_untested_immich:
            raise SchemaError(
                f"Immich {version} is not a tested version (tested majors: {self.cfg.tested_immich_major}); "
                "set ALLOW_UNTESTED_IMMICH=true to run anyway")
        with self.conn.cursor() as cur:
            for table, columns in REQUIRED_COLUMNS.items():
                cur.execute("select column_name from information_schema.columns where table_name = %s", (table,))
                present = {r[0] for r in cur.fetchall()}
                missing = columns - present
                if missing:
                    raise SchemaError(f"Immich table {table} lacks columns {sorted(missing)}")
        return version

    # ---- reads ----------------------------------------------------------
    def candidates(self, min_age_days: int) -> list[Asset]:
        """Uploaded (not external) active videos older than min_age_days, largest first."""
        sql = """
            select a.id::text, a."originalPath", a.checksum, a."fileCreatedAt", e."fileSizeInByte"
            from asset a
            left join asset_exif e on e."assetId" = a.id
            where a.type = 'VIDEO'
              and a."deletedAt" is null
              and a.status = 'active'
              and a.visibility <> 'hidden'
              and not a."isOffline"
              and not a."isExternal"
              and a."libraryId" is null
              and a."fileCreatedAt" < now() - make_interval(days => %s)
            order by e."fileSizeInByte" desc nulls last
        """
        with self.conn.cursor() as cur:
            cur.execute(sql, (min_age_days,))
            return [Asset(r[0], r[1], bytes(r[2]), r[3], r[4]) for r in cur.fetchall()]

    def get_asset(self, asset_id: str) -> Asset | None:
        sql = """
            select a.id::text, a."originalPath", a.checksum, a."fileCreatedAt", e."fileSizeInByte"
            from asset a left join asset_exif e on e."assetId" = a.id
            where a.id = %s and a."deletedAt" is null and a.status = 'active'
        """
        with self.conn.cursor() as cur:
            cur.execute(sql, (asset_id,))
            r = cur.fetchone()
        return Asset(r[0], r[1], bytes(r[2]), r[3], r[4]) if r else None

    # ---- writes ---------------------------------------------------------
    def set_file_size(self, asset_id: str, size: int) -> None:
        with self.conn.cursor() as cur:
            cur.execute('update asset_exif set "fileSizeInByte" = %s where "assetId" = %s', (size, asset_id))

    def checksum_mismatch_reports(self) -> list[tuple[str, str]]:
        """(assetId, path) of open checksum_mismatch reports."""
        with self.conn.cursor() as cur:
            cur.execute("""select "assetId"::text, path from integrity_report
                           where type = 'checksum_mismatch' and "assetId" is not null""")
            return [(r[0], r[1]) for r in cur.fetchall()]

    def drop_checksum_report(self, asset_id: str) -> None:
        with self.conn.cursor() as cur:
            cur.execute("""delete from integrity_report
                           where type = 'checksum_mismatch' and "assetId" = %s""", (asset_id,))

    def refresh_metadata(self, asset_id: str) -> bool:
        """Ask Immich to re-read the file's metadata. Best effort: needs an API key."""
        if not self.cfg.immich_api_key:
            return False
        try:
            self._api("POST", "/api/assets/jobs", {"assetIds": [asset_id], "name": "refresh-metadata"})
            return True
        except Exception as exc:  # noqa: BLE001 - a failed refresh must not undo a replacement
            log.warning("metadata refresh for %s failed: %s", asset_id, exc)
            return False

    # ---- helpers --------------------------------------------------------
    def _api(self, method: str, path: str, body: dict | None = None, auth: bool = True):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.cfg.immich_url + path, data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if auth:
            req.add_header("x-api-key", self.cfg.immich_api_key)
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
        return json.loads(raw) if raw else None
