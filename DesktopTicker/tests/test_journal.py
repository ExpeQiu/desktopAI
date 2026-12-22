from pathlib import Path

from backend.config import settings
from backend.plugins import journal


EXPECTED_DEFAULT = (
    Path.home()
    / "Library/Mobile Documents/iCloud~md~obsidian/Documents/expe/myKW/1.Everyday"
)


def _use_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "journal_vault_dir", str(tmp_path / "everyday"))
    monkeypatch.setattr(settings, "journal_fallback_dir", str(tmp_path / "diary"))


def test_default_vault_is_mykw_1_everyday():
    assert journal.DEFAULT_VAULT == EXPECTED_DEFAULT


def test_save_load_append(tmp_path, monkeypatch):
    _use_tmp(tmp_path, monkeypatch)
    saved = journal.save_note("2026-08-21", "## 今日重点\n- [ ] 写记事")
    assert saved.date == "2026-08-21"
    assert saved.exists is True
    assert (tmp_path / "everyday" / "2026-08-21.md").read_text(encoding="utf-8").startswith("## 今日重点")
    loaded = journal.load_note("2026-08-21")
    assert "写记事" in loaded.content
    appended = journal.append_line("2026-08-21", "喝了水")
    assert "喝了水" in appended.content


def test_empty_day_is_new_note(tmp_path, monkeypatch):
    _use_tmp(tmp_path, monkeypatch)
    note = journal.load_note("2026-08-22")
    assert note.exists is False
    assert note.content == ""
    assert note.storage == "vault"
