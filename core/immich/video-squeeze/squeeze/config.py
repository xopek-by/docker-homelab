"""Settings read from environment variables.

Database variables reuse Immich's own names, so the Immich .env file can be
passed to this container unchanged.
"""
import os
from dataclasses import dataclass, field


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "")
    return int(raw) if raw.strip() else default


def _float(name: str, default: float) -> float:
    raw = os.environ.get(name, "")
    return float(raw) if raw.strip() else default


def _list_int(name: str, default: str) -> list[int]:
    raw = os.environ.get(name, "") or default
    return [int(x) for x in raw.replace(" ", "").split(",") if x]


@dataclass
class Config:
    # Immich assets; set IMMICH_ENABLED=false to process only FOLDERS
    immich_enabled: bool = field(default_factory=lambda: _bool("IMMICH_ENABLED", True))
    # Plain folders (paths inside the container), processed like Immich videos
    folders: list[str] = field(default_factory=lambda: [
        f.strip().rstrip("/") for f in os.environ.get("FOLDERS", "").split(",") if f.strip()])
    # Leave files alone until they have not changed for this long (copy in progress)
    folder_min_age_hours: int = field(default_factory=lambda: _int("FOLDER_MIN_AGE_HOURS", 24))

    # Immich database (same variable names as Immich)
    db_host: str = field(default_factory=lambda: os.environ.get("DB_HOSTNAME", "database"))
    db_port: int = field(default_factory=lambda: _int("DB_PORT", 5432))
    db_user: str = field(default_factory=lambda: os.environ.get("DB_USERNAME", "postgres"))
    db_password: str = field(default_factory=lambda: os.environ.get("DB_PASSWORD", ""))
    db_name: str = field(default_factory=lambda: os.environ.get("DB_DATABASE_NAME", "immich"))

    # Immich API: version check (no key needed) and metadata refresh (key needed)
    immich_url: str = field(default_factory=lambda: os.environ.get("IMMICH_URL", "http://immich-server:2283").rstrip("/"))
    immich_api_key: str = field(default_factory=lambda: os.environ.get("IMMICH_API_KEY", ""))
    # Immich major versions this release was tested against; others are refused
    tested_immich_major: list[int] = field(default_factory=lambda: _list_int("TESTED_IMMICH_MAJOR", "3"))
    allow_untested_immich: bool = field(default_factory=lambda: _bool("ALLOW_UNTESTED_IMMICH", False))

    # Paths: Immich stores paths as seen inside its own container
    immich_media_path: str = field(default_factory=lambda: os.environ.get("IMMICH_MEDIA_PATH", "/usr/src/app/upload").rstrip("/"))
    local_media_path: str = field(default_factory=lambda: os.environ.get("LOCAL_MEDIA_PATH", "/usr/src/app/upload").rstrip("/"))
    work_dir: str = field(default_factory=lambda: os.environ.get("WORK_DIR", "/work"))
    state_dir: str = field(default_factory=lambda: os.environ.get("STATE_DIR", "/data"))
    quarantine_dir: str = field(default_factory=lambda: os.environ.get("QUARANTINE_DIR", "/quarantine"))
    quarantine_days: int = field(default_factory=lambda: _int("QUARANTINE_DAYS", 7))

    # Quality: try CRF values from strongest to mildest, keep the first that reaches the VMAF target
    vmaf_target: float = field(default_factory=lambda: _float("VMAF_TARGET", 90.0))
    crf_ladder: list[int] = field(default_factory=lambda: _list_int("CRF_LADDER", "31,28,25"))
    x265_preset: str = field(default_factory=lambda: os.environ.get("X265_PRESET", "medium"))
    vmaf_subsample: int = field(default_factory=lambda: _int("VMAF_SUBSAMPLE", 5))

    # Selection
    min_age_days: int = field(default_factory=lambda: _int("MIN_AGE_DAYS", 30))
    min_savings: float = field(default_factory=lambda: _float("MIN_SAVINGS", 0.30))
    # Skip videos already encoded efficiently: bits per pixel per frame
    min_bpp: float = field(default_factory=lambda: _float("MIN_BPP", 0.06))
    skip_dolby_vision: bool = field(default_factory=lambda: _bool("SKIP_DOLBY_VISION", True))
    extensions: list[str] = field(default_factory=lambda: [
        e.strip().lower() for e in os.environ.get("EXTENSIONS", ".mp4,.mov,.m4v").split(",") if e.strip()])
    max_attempts: int = field(default_factory=lambda: _int("MAX_ATTEMPTS", 2))

    # Scheduling and resources
    active_hours: str = field(default_factory=lambda: os.environ.get("ACTIVE_HOURS", ""))  # e.g. "01:00-07:00"; empty = always
    threads: int = field(default_factory=lambda: _int("THREADS", 0))  # 0 = all CPUs
    decode_threads: int = field(default_factory=lambda: _int("DECODE_THREADS", 2))
    dry_run: bool = field(default_factory=lambda: _bool("DRY_RUN", True))

    # Reports
    telegram_token: str = field(default_factory=lambda: os.environ.get("TELEGRAM_BOT_TOKEN", ""))
    telegram_chat_id: str = field(default_factory=lambda: os.environ.get("TELEGRAM_CHAT_ID", ""))
    telegram_thread_id: str = field(default_factory=lambda: os.environ.get("TELEGRAM_THREAD_ID", ""))
    report_time: str = field(default_factory=lambda: os.environ.get("REPORT_TIME", "08:00"))
    report_url: str = field(default_factory=lambda: os.environ.get("REPORT_URL", ""))

    def threads_effective(self) -> int:
        return self.threads or os.cpu_count() or 2

    def to_local(self, immich_path: str) -> str:
        if not immich_path.startswith(self.immich_media_path + "/"):
            raise ValueError(f"path outside IMMICH_MEDIA_PATH: {immich_path}")
        return self.local_media_path + immich_path[len(self.immich_media_path):]
