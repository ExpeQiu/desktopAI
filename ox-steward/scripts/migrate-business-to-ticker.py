#!/usr/bin/env python3
"""把 ox-steward 本地的提醒与周期提醒迁到 DesktopTicker。

一次性迁移脚本，可重复执行：
- 数据源优先读共享 SQLite 里 app='ox-steward' 的键，其次读 ox-steward/data/*.json
- 写入全部走 DesktopTicker HTTP API，不直接改库
- 提醒按 (title, due_at, note) 去重，done 的条目创建后立即标记完成
- 内置「半点喝水」不迁移（DesktopTicker 自带）
- 成功后写 data/.migrated_to_ticker.json 标记；重复执行需加 --force

用法：
    python3 scripts/migrate-business-to-ticker.py --dry-run
    python3 scripts/migrate-business-to-ticker.py
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
MARKER = DATA_DIR / ".migrated_to_ticker.json"
ICLOUD_DB = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/database/desktopAI/desktopAI.sqlite"
APP_ID = "ox-steward"


def read_source(key: str) -> list[dict]:
    if ICLOUD_DB.exists():
        try:
            conn = sqlite3.connect(f"file:{ICLOUD_DB}?mode=ro", uri=True)
            row = conn.execute(
                "SELECT payload FROM ox_store WHERE app = ? AND key = ?", (APP_ID, key)
            ).fetchone()
            conn.close()
            if row:
                data = json.loads(row[0])
                if isinstance(data, list):
                    return data
        except (sqlite3.Error, json.JSONDecodeError) as exc:
            print(f"[warn] 读取共享库 {key} 失败：{exc}", file=sys.stderr)
    path = DATA_DIR / f"{key}.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    return []


def reminder_key(item: dict) -> tuple:
    return (item.get("title") or "", item.get("due_at") or "", item.get("note") or "")


def recurring_key(item: dict) -> tuple:
    return (
        item.get("title") or "",
        item.get("every") or "half_hour",
        int(item.get("hour") or 0),
        int(item.get("minute") or 0),
        int(item.get("weekday") or 0),
        int(item.get("month") or 1),
        int(item.get("monthday") or 1),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticker-url", default=os.environ.get("TICKER_URL", "http://127.0.0.1:8768"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    base = args.ticker_url.rstrip("/")
    if MARKER.exists() and not args.force:
        print(f"已迁移过（{MARKER}），如需重跑请加 --force")
        return 0

    client = httpx.Client(timeout=10)
    try:
        resp = client.get(f"{base}/health")
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        print(f"DesktopTicker 不可用：{exc}", file=sys.stderr)
        return 1

    existing_reminders = client.get(f"{base}/api/v1/reminders").json()
    existing_recurring = client.get(f"{base}/api/v1/recurring").json()
    have_reminders = {reminder_key(item) for item in existing_reminders}
    have_recurring = {recurring_key(item) for item in existing_recurring}

    src_reminders = read_source("reminders")
    src_recurring = read_source("recurring")

    created_reminders = 0
    completed = 0
    skipped_reminders = 0
    for item in src_reminders:
        key = reminder_key(item)
        if key in have_reminders:
            skipped_reminders += 1
            continue
        payload = {"title": key[0], "due_at": key[1], "note": key[2]}
        print(f"[提醒] {'(dry-run) ' if args.dry_run else ''}新增 {key[1]} {key[0]} done={bool(item.get('done'))}")
        if args.dry_run:
            have_reminders.add(key)
            created_reminders += 1
            continue
        created = client.post(f"{base}/api/v1/reminders", json=payload)
        if created.status_code >= 400:
            print(f"  失败：{created.status_code} {created.text}", file=sys.stderr)
            continue
        created_reminders += 1
        have_reminders.add(key)
        if item.get("done"):
            new_id = created.json().get("id")
            if new_id:
                client.post(f"{base}/api/v1/reminders/{new_id}/complete")
                completed += 1

    created_recurring = 0
    skipped_recurring = 0
    for item in src_recurring:
        if item.get("builtin") or item.get("id") == "water":
            skipped_recurring += 1
            continue
        key = recurring_key(item)
        if key in have_recurring:
            skipped_recurring += 1
            continue
        payload = {
            "title": item.get("title") or "",
            "text": item.get("text") or "",
            "every": item.get("every") or "half_hour",
            "minute": int(item.get("minute") or 0),
            "hour": int(item.get("hour") or 9),
            "weekday": int(item.get("weekday") or 0),
            "month": int(item.get("month") or 1),
            "monthday": int(item.get("monthday") or 1),
            "enabled": bool(item.get("enabled", True)),
        }
        print(f"[周期] {'(dry-run) ' if args.dry_run else ''}新增 {payload['title']} {payload['every']}")
        if not args.dry_run:
            created = client.post(f"{base}/api/v1/recurring", json=payload)
            if created.status_code >= 400:
                print(f"  失败：{created.status_code} {created.text}", file=sys.stderr)
                continue
        created_recurring += 1
        have_recurring.add(key)

    summary = {
        "at": datetime.now(timezone.utc).isoformat(),
        "ticker_url": base,
        "source_reminders": len(src_reminders),
        "source_recurring": len(src_recurring),
        "created_reminders": created_reminders,
        "completed_reminders": completed,
        "skipped_reminders": skipped_reminders,
        "created_recurring": created_recurring,
        "skipped_recurring": skipped_recurring,
        "dry_run": args.dry_run,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not args.dry_run:
        MARKER.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
