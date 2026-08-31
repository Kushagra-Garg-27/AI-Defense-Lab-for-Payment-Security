"""
Aegis Loop — Resilience & Fallback Cache Module (T17)

Provides:
1. Response Cache: Caches last-known-good responses for runs, events, metrics, and cases
   to serve during database lock, corruption, or transient outages.
2. Resilient DB Connector: Automatically falls back to the checked-in backup database
   snapshot if the primary database is locked, missing, or corrupted.
"""

from __future__ import annotations

import json
import logging
import pathlib
import sqlite3
from typing import Any

logger = logging.getLogger(__name__)

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB_PATH = _ROOT / "data" / "aegis.db"
_BACKUP_DB_PATH = _ROOT / "data" / "aegis_demo_backup.db"
_CACHE_DIR = _ROOT / "data" / ".cache"


class ResponseCache:
    """In-memory and file-backed cache of last-known-good API responses."""

    def __init__(self, cache_dir: pathlib.Path = _CACHE_DIR):
        self.cache_dir = cache_dir
        self._memory_cache: dict[str, Any] = {}
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    def _file_path(self, key: str) -> pathlib.Path:
        safe_key = key.replace("/", "_").replace(":", "_").replace("?", "_")
        return self.cache_dir / f"{safe_key}.json"

    def set(self, key: str, data: Any) -> None:
        """Save response to in-memory and disk cache."""
        self._memory_cache[key] = data
        try:
            with open(self._file_path(key), "w", encoding="utf-8") as f:
                json.dump(data, f)
        except Exception as e:
            logger.debug(f"Failed to persist cache key {key}: {e}")

    def get(self, key: str) -> Any | None:
        """Retrieve cached response if available."""
        if key in self._memory_cache:
            return self._memory_cache[key]

        fp = self._file_path(key)
        if fp.exists():
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._memory_cache[key] = data
                return data
            except Exception as e:
                logger.debug(f"Failed to read disk cache for {key}: {e}")

        return None


# Global singleton instance
response_cache = ResponseCache()


def get_resilient_db_connection(
    primary_path: pathlib.Path = _DEFAULT_DB_PATH,
    backup_path: pathlib.Path = _BACKUP_DB_PATH,
    timeout: float = 30.0,
) -> sqlite3.Connection:
    """
    Connect to primary database. If locked, missing, or corrupted,
    automatically fall back to the backup database snapshot.
    """
    try:
        if not primary_path.exists():
            raise FileNotFoundError(f"Primary database file '{primary_path}' not found.")

        conn = sqlite3.connect(str(primary_path), timeout=timeout)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000;")
        # Integrity / sanity probe
        conn.execute("SELECT 1 FROM users LIMIT 1")
        return conn

    except (sqlite3.OperationalError, sqlite3.DatabaseError, FileNotFoundError) as primary_err:
        logger.warning(
            f"Primary SQLite error on '{primary_path}': {primary_err}. "
            f"Attempting fallback to backup snapshot '{backup_path}'."
        )

        if backup_path.exists():
            try:
                conn_backup = sqlite3.connect(str(backup_path), timeout=timeout)
                conn_backup.row_factory = sqlite3.Row
                conn_backup.execute("PRAGMA busy_timeout = 30000;")
                conn_backup.execute("SELECT 1 FROM users LIMIT 1")
                return conn_backup
            except Exception as backup_err:
                logger.error(f"Backup SQLite snapshot failed: {backup_err}")

        raise primary_err
