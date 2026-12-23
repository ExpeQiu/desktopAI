"""业务数据存储：json、本地 SQLite，或本机 PostgreSQL。

默认把 SQLite 放在 iCloud `database/desktopAI`，并同步写出 `desktopAI.sql`，
方便不同电脑共用。验收 / pytest 设 OX_STORE=json，不碰真实库。
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

from backend.config import DATA_DIR, settings
from backend.logger import get_logger

log = get_logger("ox-steward.store")

APP_ID = "ox-steward"
ICLOUD_DB_DIR = (
    Path.home()
    / "Library/Mobile Documents/com~apple~CloudDocs/database/desktopAI"
)
DEFAULT_SQLITE_NAME = "desktopAI.sqlite"

_lock = threading.Lock()
_ready = False
_kind = "json"
_pg_ok = False
_sql_ok = False

DDL = """
CREATE TABLE IF NOT EXISTS ox_store (
  key TEXT PRIMARY KEY,
  payload JSONB NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS ox_store (
  app TEXT NOT NULL,
  key TEXT NOT NULL,
  payload TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (app, key)
);
"""


def store_kind() -> str:
    forced = (os.environ.get("OX_STORE") or settings.ox_store or "").strip().lower()
    if forced in {"json", "file"}:
        return "json"
    if forced in {"postgres", "pg", "postgresql"}:
        return "postgres"
    if forced in {"sqlite", "sql", "sqlite3"}:
        return "sqlite"
    if _sqlite_usable():
        return "sqlite"
    url = (os.environ.get("DATABASE_URL") or settings.database_url or "").strip()
    return "postgres" if url else "json"


def database_url() -> str:
    return (os.environ.get("DATABASE_URL") or settings.database_url or "").strip()


def sqlite_path() -> Path:
    override = (os.environ.get("SQLITE_PATH") or settings.sqlite_path or "").strip()
    if override:
        return Path(override).expanduser()
    return ICLOUD_DB_DIR / DEFAULT_SQLITE_NAME


def sqlite_dump_path() -> Path:
    return sqlite_path().with_suffix(".sql")


def status() -> dict[str, Any]:
    kind = _kind if _ready else store_kind()
    if kind == "postgres":
        ok = _pg_ok if _ready else False
    elif kind == "sqlite":
        ok = _sql_ok if _ready else False
    else:
        ok = True if _ready else False
    return {
        "store": kind,
        "store_ok": ok,
        "database_url_set": bool(database_url()),
        "sqlite_path": str(sqlite_path()) if kind == "sqlite" else "",
        "sqlite_dump": str(sqlite_dump_path()) if kind == "sqlite" else "",
    }


def _sqlite_usable() -> bool:
    override = (os.environ.get("SQLITE_PATH") or getattr(settings, "sqlite_path", "") or "").strip()
    if override:
        return True
    icloud_root = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"
    return icloud_root.is_dir()


def _admin_url(url: str) -> str:
    parsed = urlparse(url)
    return urlunparse(parsed._replace(path="/postgres"))


def _ensure_database(url: str) -> None:
    import psycopg

    parsed = urlparse(url)
    dbname = (parsed.path or "/ox_steward").lstrip("/") or "ox_steward"
    admin = _admin_url(url)
    with psycopg.connect(admin, autocommit=True) as conn:
        row = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,)).fetchone()
        if row is None:
            conn.execute(f'CREATE DATABASE "{dbname}"')
            log.info("pg_database_created", extra={"run_id": "store", "skill_name": "store"})


def _connect():
    import psycopg

    return psycopg.connect(database_url(), autocommit=True)


def _sqlite_connect() -> sqlite3.Connection:
    path = sqlite_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5)
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA synchronous=FULL")
    return conn


def _dump_sql_unlocked() -> None:
    db_path = sqlite_path()
    dump_path = sqlite_dump_path()
    tmp_path = dump_path.with_name(dump_path.name + ".tmp")
    with sqlite3.connect(str(db_path), timeout=5) as conn:
        text = "\n".join(conn.iterdump()) + "\n"
    tmp_path.write_text(text, encoding="utf-8")
    tmp_path.replace(dump_path)


def _restore_sql_if_needed() -> None:
    db_path = sqlite_path()
    dump_path = sqlite_dump_path()
    if db_path.exists() or not dump_path.exists():
        return
    db_path.parent.mkdir(parents=True, exist_ok=True)
    sql = dump_path.read_text(encoding="utf-8")
    with sqlite3.connect(str(db_path), timeout=5) as conn:
        conn.executescript(sql)
        conn.commit()
    log.info("store_sql_restored", extra={"run_id": "store", "skill_name": "store"})


def init() -> str:
    """启动时建表，并把本地 json / 旧 PG 迁进空 key。"""
    global _ready, _kind, _pg_ok, _sql_ok
    with _lock:
        _kind = store_kind()
        _pg_ok = False
        _sql_ok = False
        if _kind == "json":
            _ready = True
            log.info("store_json", extra={"run_id": "store", "skill_name": "store"})
            return _kind
        if _kind == "sqlite":
            try:
                _restore_sql_if_needed()
                with _sqlite_connect() as conn:
                    conn.executescript(SQLITE_DDL)
                    conn.commit()
                _sql_ok = True
                _migrate_postgres_keys()
                _migrate_json_files()
                _dump_sql_unlocked()
                log.info(
                    "store_sqlite",
                    extra={
                        "run_id": "store",
                        "skill_name": "store",
                        "tool_name": str(sqlite_path()),
                    },
                )
            except Exception as exc:
                _kind = "json"
                _sql_ok = False
                log.error("store_sqlite_fallback_json: %s", exc, extra={"run_id": "store", "skill_name": "store"})
            _ready = True
            return _kind
        try:
            _ensure_database(database_url())
            with _connect() as conn:
                conn.execute(DDL)
            _pg_ok = True
            _migrate_json_files()
            log.info("store_postgres", extra={"run_id": "store", "skill_name": "store"})
        except Exception as exc:
            _kind = "json"
            _pg_ok = False
            log.error("store_pg_fallback_json: %s", exc, extra={"run_id": "store", "skill_name": "store"})
        _ready = True
        return _kind


def _read_file(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default
    return raw


def _write_file(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _pg_get(key: str) -> Any | None:
    with _connect() as conn:
        row = conn.execute("SELECT payload FROM ox_store WHERE key = %s", (key,)).fetchone()
    return None if row is None else row[0]


def _pg_put(key: str, payload: Any) -> None:
    from psycopg.types.json import Jsonb

    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO ox_store (key, payload, updated_at)
            VALUES (%s, %s, now())
            ON CONFLICT (key) DO UPDATE
            SET payload = EXCLUDED.payload, updated_at = now()
            """,
            (key, Jsonb(payload)),
        )


def _sql_get(key: str) -> Any | None:
    with _sqlite_connect() as conn:
        row = conn.execute(
            "SELECT payload FROM ox_store WHERE app = ? AND key = ?",
            (APP_ID, key),
        ).fetchone()
    if row is None:
        return None
    try:
        return json.loads(row[0])
    except json.JSONDecodeError:
        return None


def _sql_put(key: str, payload: Any) -> None:
    blob = json.dumps(payload, ensure_ascii=False)
    with _sqlite_connect() as conn:
        conn.execute(
            """
            INSERT INTO ox_store (app, key, payload, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(app, key) DO UPDATE SET
              payload = excluded.payload,
              updated_at = excluded.updated_at
            """,
            (APP_ID, key, blob),
        )
        conn.commit()
    _dump_sql_unlocked()


def _sql_delete(key: str) -> None:
    with _sqlite_connect() as conn:
        conn.execute("DELETE FROM ox_store WHERE app = ? AND key = ?", (APP_ID, key))
        conn.commit()
    _dump_sql_unlocked()


def _doc_get(key: str) -> Any | None:
    if _kind == "sqlite" and _sql_ok:
        return _sql_get(key)
    if _kind == "postgres" and _pg_ok:
        return _pg_get(key)
    return None


def _doc_put(key: str, payload: Any) -> None:
    if _kind == "sqlite" and _sql_ok:
        _sql_put(key, payload)
        return
    if _kind == "postgres" and _pg_ok:
        _pg_put(key, payload)


def _json_mapping() -> dict[str, Path]:
    data_dir = DATA_DIR / "data"
    return {
        "reminders": data_dir / "reminders.json",
        "recurring": data_dir / "recurring.json",
        "cues_state": data_dir / "cues_state.json",
        "runtime": data_dir / "runtime.json",
        "head": data_dir / "head.json",
        "agentcenter_link": data_dir / "agentcenter_link.json",
    }


def _migrate_postgres_keys() -> None:
    url = database_url()
    if not url:
        return
    try:
        import psycopg

        with psycopg.connect(url, autocommit=True) as conn:
            rows = conn.execute("SELECT key, payload FROM ox_store").fetchall()
    except Exception as exc:
        log.error("store_pg_migrate_skip: %s", exc, extra={"run_id": "store", "skill_name": "store"})
        return
    for key, payload in rows:
        if _sql_get(str(key)) is not None:
            continue
        _sql_put(str(key), payload)
        log.info(
            "store_migrated_pg",
            extra={"run_id": str(key), "skill_name": "store", "tool_name": str(key)},
        )


def _migrate_json_files() -> None:
    mapping = _json_mapping()
    extra = Path.home() / "Library/Application Support/ox-steward/data"
    data_dir = DATA_DIR / "data"
    for key, path in mapping.items():
        if _doc_get(key) is not None:
            continue
        payload = _read_file(path, None)
        if payload is None and extra != data_dir:
            payload = _read_file(extra / path.name, None)
        if payload is None:
            continue
        _doc_put(key, payload)
        log.info(
            "store_migrated",
            extra={"run_id": key, "skill_name": "store", "tool_name": key},
        )


def load_doc(key: str, default: Any, file_path: Path) -> Any:
    if not _ready:
        init()
    if (_kind == "sqlite" and _sql_ok) or (_kind == "postgres" and _pg_ok):
        try:
            payload = _doc_get(key)
            if payload is None:
                payload = _read_file(file_path, default)
                if payload != default:
                    _doc_put(key, payload)
                return payload
            return payload
        except Exception as exc:
            log.error("store_sql_read_fail: %s", exc, extra={"run_id": key, "skill_name": "store"})
    return _read_file(file_path, default)


def save_doc(key: str, payload: Any, file_path: Path) -> None:
    if not _ready:
        init()
    if (_kind == "sqlite" and _sql_ok) or (_kind == "postgres" and _pg_ok):
        try:
            _doc_put(key, payload)
            return
        except Exception as exc:
            log.error("store_sql_write_fail: %s", exc, extra={"run_id": key, "skill_name": "store"})
    _write_file(file_path, payload)


def delete_doc(key: str, file_path: Path) -> None:
    if not _ready:
        init()
    if _kind == "sqlite" and _sql_ok:
        try:
            _sql_delete(key)
            return
        except Exception as exc:
            log.error("store_sql_delete_fail: %s", exc, extra={"run_id": key, "skill_name": "store"})
    if _kind == "postgres" and _pg_ok:
        try:
            with _connect() as conn:
                conn.execute("DELETE FROM ox_store WHERE key = %s", (key,))
            return
        except Exception as exc:
            log.error("store_pg_delete_fail: %s", exc, extra={"run_id": key, "skill_name": "store"})
    if file_path.exists():
        file_path.unlink()
