from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

from backend.config import DATA_DIR, settings
from backend.logger import get_logger
from backend.schemas.models import JournalNote

log = get_logger("ox-steward.journal")

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DEFAULT_VAULT = Path.home() / (
    "Library/Mobile Documents/iCloud~md~obsidian/Documents/expe/myKW/1.Everyday"
)


class JournalError(ValueError):
    pass


def parse_date(raw: str | None) -> str:
    text = (raw or "").strip() or date.today().isoformat()
    if not DATE_RE.match(text):
        raise JournalError("日期须为 YYYY-MM-DD")
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise JournalError("无效日期") from exc
    return text


def default_fallback() -> Path:
    configured = (settings.journal_fallback_dir or "").strip()
    if configured:
        return Path(configured).expanduser()
    return DATA_DIR / "data" / "diary"


def _writable(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".perm_check"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def resolve_folder() -> tuple[Path, str, str]:
    configured = (settings.journal_vault_dir or "").strip()
    vault = Path(configured).expanduser() if configured else DEFAULT_VAULT
    if _writable(vault):
        if "iCloud" in str(vault):
            return vault, "icloud", "iCloud Obsidian"
        return vault, "vault", "Obsidian 库"
    fallback = default_fallback()
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback, "local", "本地备份"


def note_path(day: str) -> Path:
    folder, _, _ = resolve_folder()
    path = (folder / f"{day}.md").resolve()
    if path.parent != folder.resolve():
        raise JournalError("非法路径")
    return path


def _updated_at(path: Path) -> str | None:
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")


def load_note(raw_date: str | None = None) -> JournalNote:
    day = parse_date(raw_date)
    folder, storage, label = resolve_folder()
    path = note_path(day)
    exists = path.exists()
    content = path.read_text(encoding="utf-8") if exists else ""
    return JournalNote(
        date=day,
        content=content,
        path=str(path),
        storage=storage,
        storage_label=label,
        exists=exists,
        updated_at=_updated_at(path),
    )


def save_note(raw_date: str | None, content: str) -> JournalNote:
    day = parse_date(raw_date)
    path = note_path(day)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = content if content.endswith("\n") or content == "" else content + "\n"
    path.write_text(text, encoding="utf-8")
    note = load_note(day)
    log.info(
        "journal_saved",
        extra={"skill_name": "journal", "journal_date": day, "storage": note.storage},
    )
    return note


def append_line(raw_date: str | None, text: str) -> JournalNote:
    line = (text or "").strip()
    if not line:
        raise JournalError("记事内容不能为空")
    day = parse_date(raw_date)
    current = load_note(day)
    stamp = datetime.now().strftime("%H:%M")
    if line.startswith(("- ", "* ", "#", ">")):
        block = line
    else:
        block = f"- {stamp} {line}"
    body = current.content.rstrip()
    merged = f"{body}\n{block}\n" if body else f"{block}\n"
    return save_note(day, merged)
