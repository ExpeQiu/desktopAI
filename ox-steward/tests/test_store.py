import backend.store as store


def test_json_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("OX_STORE", "json")
    store._ready = False
    store._kind = "json"
    store._pg_ok = False
    path = tmp_path / "runtime.json"
    store.save_doc("test_runtime", {"display_name": "验收"}, path)
    assert store.load_doc("test_runtime", {}, path)["display_name"] == "验收"
    assert path.exists()
