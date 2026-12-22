from pathlib import Path

from backend.config import settings
from backend.plugins import journal


def test_default_vault_is_mykw_1_everyday():
    expected = (
        Path.home()
        / "Library/Mobile Documents/iCloud~md~obsidian/Documents/expe/myKW/1.Everyday"
    )
    assert journal.DEFAULT_VAULT == expected


def _use_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "journal_vault_dir", str(tmp_path / "everyday"))
    monkeypatch.setattr(settings, "journal_fallback_dir", str(tmp_path / "diary"))


def test_parse_date_rejects_bad_value():
    try:
        journal.parse_date("2026/08/21")
        raise AssertionError("should reject")
    except journal.JournalError:
        pass
    try:
        journal.parse_date("../secret")
        raise AssertionError("should reject")
    except journal.JournalError:
        pass


def test_save_load_append(tmp_path, monkeypatch):
    _use_tmp(tmp_path, monkeypatch)
    saved = journal.save_note("2026-08-21", "## 今日重点\n- [ ] 写记事")
    assert saved.date == "2026-08-21"
    assert saved.exists is True
    assert (tmp_path / "everyday" / "2026-08-21.md").read_text(encoding="utf-8").startswith("## 今日重点")
    loaded = journal.load_note("2026-08-21")
    assert "写记事" in loaded.content
    appended = journal.append_line("2026-08-21", "喝了水")
    assert "- " in appended.content
    assert "喝了水" in appended.content


def test_empty_day_is_new_note(tmp_path, monkeypatch):
    _use_tmp(tmp_path, monkeypatch)
    note = journal.load_note("2026-08-22")
    assert note.exists is False
    assert note.content == ""
    assert note.storage == "vault"


def test_fallback_when_vault_not_writable(tmp_path, monkeypatch):
    blocked = tmp_path / "blocked"
    blocked.write_text("not-a-dir", encoding="utf-8")
    monkeypatch.setattr(settings, "journal_vault_dir", str(blocked))
    monkeypatch.setattr(settings, "journal_fallback_dir", str(tmp_path / "diary"))
    note = journal.save_note("2026-08-21", "本地回退")
    assert note.storage == "local"
    assert (tmp_path / "diary" / "2026-08-21.md").read_text(encoding="utf-8").startswith("本地回退")
