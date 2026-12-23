import backend.store as store


def _reset(monkeypatch, kind: str, sqlite_path=None) -> None:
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
    path = tmp_path / "runtime.json"
    store.init()
    store.save_doc("runtime", {"display_name": "数字人"}, path)
    loaded = store.load_doc("runtime", {}, path)
    assert loaded["display_name"] == "数字人"
    dump = db.with_suffix(".sql")
    assert db.exists()
    assert dump.exists()
    text = dump.read_text(encoding="utf-8")
    assert "ox-steward" in text
    assert "数字人" in text
