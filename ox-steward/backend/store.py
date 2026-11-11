"""业务数据存储：json 文件或本地 PostgreSQL。

更新 .app 不会清 PG；开发态与安装态共用同一库，避免换启动方式读到空目录。
验收 / pytest 设 OX_STORE=json，不碰真实库。
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

from backend.config import DATA_DIR, settings
from backend.logger import get_logger

log = get_logger("ox-steward.store")

_lock = threading.Lock()
_ready = False
_kind = "json"
_pg_ok = False

DDL = """
CREATE TABLE IF NOT EXISTS ox_store (
  key TEXT PRIMARY KEY,
  payload JSONB NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def store_kind() -> str:
    forced = (os.environ.get("OX_STORE") or settings.ox_store or "").strip().lower()
    if forced in {"json", "file"}:
        return "json"
    if forced in {"postgres", "pg", "postgresql"}:
        return "postgres"
    url = (os.environ.get("DATABASE_URL") or settings.database_url or "").strip()
    return "postgres" if url else "json"


def database_url() -> str:
    return (os.environ.get("DATABASE_URL") or settings.database_url or "").strip()


def status() -> dict[str, Any]:
    return {
        "store": _kind if _ready else store_kind(),
        "store_ok": (_pg_ok if _kind == "postgres" else True) if _ready else False,
        "database_url_set": bool(database_url()),
    }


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


def init() -> str:
    """启动时建表，并把本地 json 迁进空 key。"""
    global _ready, _kind, _pg_ok
    with _lock:
        _kind = store_kind()
        _pg_ok = False
        if _kind != "postgres":
            _ready = True
            log.info("store_json", extra={"run_id": "store", "skill_name": "store"})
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


def _migrate_json_files() -> None:
    data_dir = DATA_DIR / "data"
    mapping = {
        "reminders": data_dir / "reminders.json",
        "recurring": data_dir / "recurring.json",
        "cues_state": data_dir / "cues_state.json",
        "runtime": data_dir / "runtime.json",
        "head": data_dir / "head.json",
    }
    extra = Path.home() / "Library/Application Support/ox-steward/data"
    for key, path in mapping.items():
        if _pg_get(key) is not None:
            continue
        payload = _read_file(path, None)
        if payload is None and extra != data_dir:
            payload = _read_file(extra / path.name, None)
        if payload is None:
            continue
        _pg_put(key, payload)
        log.info(
            "store_migrated",
            extra={"run_id": key, "skill_name": "store", "tool_name": key},
        )


def load_doc(key: str, default: Any, file_path: Path) -> Any:
    if not _ready:
        init()
    if _kind == "postgres" and _pg_ok:
        try:
            payload = _pg_get(key)
            if payload is None:
                payload = _read_file(file_path, default)
                if payload != default:
                    _pg_put(key, payload)
                return payload
            return payload
        except Exception as exc:
            log.error("store_pg_read_fail: %s", exc, extra={"run_id": key, "skill_name": "store"})
    return _read_file(file_path, default)


def save_doc(key: str, payload: Any, file_path: Path) -> None:
    if not _ready:
        init()
    if _kind == "postgres" and _pg_ok:
        try:
            _pg_put(key, payload)
            return
        except Exception as exc:
            log.error("store_pg_write_fail: %s", exc, extra={"run_id": key, "skill_name": "store"})
    _write_file(file_path, payload)


def delete_doc(key: str, file_path: Path) -> None:
    if not _ready:
        init()
    if _kind == "postgres" and _pg_ok:
        try:
            with _connect() as conn:
                conn.execute("DELETE FROM ox_store WHERE key = %s", (key,))
            return
        except Exception as exc:
            log.error("store_pg_delete_fail: %s", exc, extra={"run_id": key, "skill_name": "store"})
    if file_path.exists():
        file_path.unlink()
