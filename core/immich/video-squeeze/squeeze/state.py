"""Own state in SQLite: what was processed, with which result."""
import sqlite3
import time
from pathlib import Path

SCHEMA = """
create table if not exists assets (
    asset_id        text primary key,
    path            text not null,
    status          text not null,      -- replaced | dryrun | skipped | failed | restored
    reason          text,
    orig_size       integer,
    new_size        integer,
    crf             integer,
    vmaf            real,
    orig_checksum   blob,
    new_sha1        blob,
    quarantine_path text,
    quarantine_purged integer default 0,
    attempts        integer default 0,
    file_mtime      integer,            -- plain files: mtime_ns when last seen
    updated_at      real not null
);
create index if not exists assets_status on assets(status);
create table if not exists meta (key text primary key, value text);
"""


class State:
    def __init__(self, state_dir: str):
        Path(state_dir).mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(Path(state_dir) / "state.sqlite3"))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("pragma table_info(assets)")}
        if "file_mtime" not in cols:  # databases created by 0.1.0
            self.db.execute("alter table assets add column file_mtime integer")
            self.db.commit()

    def get(self, asset_id: str):
        return self.db.execute("select * from assets where asset_id = ?", (asset_id,)).fetchone()

    def done_ids(self, max_attempts: int) -> set[str]:
        """Assets not to pick again: finished, or failed too many times."""
        rows = self.db.execute(
            "select asset_id from assets where status != 'failed' or attempts >= ?", (max_attempts,))
        return {r[0] for r in rows}

    def record(self, asset_id: str, path: str, status: str, **fields) -> None:
        prev = self.get(asset_id)
        attempts = (prev["attempts"] if prev else 0) + (1 if status == "failed" else 0)
        cols = {"asset_id": asset_id, "path": path, "status": status, "attempts": attempts,
                "updated_at": time.time(), **fields}
        names = ", ".join(cols)
        marks = ", ".join("?" for _ in cols)
        updates = ", ".join(f"{k} = excluded.{k}" for k in cols if k != "asset_id")
        self.db.execute(f"insert into assets ({names}) values ({marks}) "
                        f"on conflict(asset_id) do update set {updates}", list(cols.values()))
        self.db.commit()

    def file_done(self, item_id: str, mtime_ns: int, max_attempts: int) -> bool:
        """A plain file needs no work if it was handled and has not changed since."""
        row = self.get(item_id)
        if row is None or row["file_mtime"] != mtime_ns:
            return False
        return row["status"] != "failed" or row["attempts"] >= max_attempts

    def replaced(self):
        return self.db.execute("select * from assets where status = 'replaced' "
                               "and asset_id not like 'file:%'").fetchall()

    def quarantine_due(self, older_than: float):
        return self.db.execute(
            "select * from assets where status = 'replaced' and quarantine_purged = 0 "
            "and quarantine_path is not null and updated_at < ?", (older_than,)).fetchall()

    def mark_purged(self, asset_id: str) -> None:
        self.db.execute("update assets set quarantine_purged = 1 where asset_id = ?", (asset_id,))
        self.db.commit()

    def summary(self, since: float = 0.0) -> dict:
        rows = self.db.execute(
            "select status, count(*) n, coalesce(sum(orig_size), 0) o, coalesce(sum(new_size), 0) s "
            "from assets where updated_at >= ? group by status", (since,)).fetchall()
        out = {r["status"]: {"count": r["n"], "orig": r["o"], "new": r["s"]} for r in rows}
        reasons = self.db.execute(
            "select reason, count(*) n from assets where updated_at >= ? and status in ('skipped','failed') "
            "group by reason order by n desc limit 5", (since,)).fetchall()
        out["_reasons"] = [(r["reason"], r["n"]) for r in reasons]
        return out

    def meta_get(self, key: str, default: str = "") -> str:
        row = self.db.execute("select value from meta where key = ?", (key,)).fetchone()
        return row[0] if row else default

    def meta_set(self, key: str, value: str) -> None:
        self.db.execute("insert into meta values (?, ?) on conflict(key) do update set value = excluded.value",
                        (key, value))
        self.db.commit()
