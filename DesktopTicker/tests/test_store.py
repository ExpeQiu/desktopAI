import json
from pathlib import Path

import backend.store as store


def _reset(monkeypatch, kind: str, sqlite_path: Path | None = None) -> None:
    monkeypatch.setenv("OX_STORE", kind)
    if sqlite_path is not None:
        monkeypatch.setenv("SQLITE_PATH", str(sqlite_path))
    store._ready = False
    store._kind = "json"
    store._pg_ok = False
    store._sql_ok = False


def test_json_roundtrip(tmp_path, monkeypatch):
    _reset(monkeypatch, "json")
    path = tmp_path / "runtime.json"
    store.save_doc("test_runtime", {"display_name": "验收"}, path)
    assert store.load_doc("test_runtime", {}, path)["display_name"] == "验收"
    assert path.exists()


def test_sqlite_roundtrip_and_sql_dump(tmp_path, monkeypatch):
    db = tmp_path / "desktopAI.sqlite"
    _reset(monkeypatch, "sqlite", db)
    path = tmp_path / "reminders.json"
    store.init()
    store.save_doc("reminders", [{"title": "哈尼生日", "id": "274143f369"}], path)
    loaded = store.load_doc("reminders", [], path)
    assert loaded[0]["title"] == "哈尼生日"
    dump = db.with_suffix(".sql")
    assert db.exists()
    assert dump.exists()
    text = dump.read_text(encoding="utf-8")
    assert "desktopticker" in text
    assert "哈尼生日" in text
    store._ready = False
    store._sql_ok = False
    again = store.load_doc("reminders", [], path)
    assert again[0]["id"] == "274143f369"


def test_sqlite_migrates_json(tmp_path, monkeypatch):
    db = tmp_path / "desktopAI.sqlite"
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    reminders = data_dir / "reminders.json"
    reminders.write_text(json.dumps([{"title": "定时支出", "id": "faf0e3cadb"}], ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)
    _reset(monkeypatch, "sqlite", db)
    store.init()
    loaded = store.load_doc("reminders", [], reminders)
    assert loaded[0]["title"] == "定时支出"


def test_sqlite_does_not_import_ox_steward_app_support(tmp_path, monkeypatch):
    db = tmp_path / "desktopAI.sqlite"
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    fake_home = tmp_path / "home"
    extra = fake_home / "Library/Application Support/ox-steward/data"
    extra.mkdir(parents=True)
    (extra / "runtime.json").write_text(json.dumps({"display_name": "不该导入"}), encoding="utf-8")
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))
    _reset(monkeypatch, "sqlite", db)
    store.init()
    loaded = store.load_doc("runtime", None, data_dir / "runtime.json")
    assert loaded is None


def test_sqlite_restores_from_sql_dump(tmp_path, monkeypatch):
    db = tmp_path / "desktopAI.sqlite"
    dump = tmp_path / "desktopAI.sql"
    _reset(monkeypatch, "sqlite", db)
    store.init()
    store.save_doc("head", {"title": "同步"}, tmp_path / "head.json")
    assert dump.exists()
    db.unlink()
    store._ready = False
    store._sql_ok = False
    restored = store.load_doc("head", {}, tmp_path / "head.json")
    assert restored["title"] == "同步"
    assert db.exists()
