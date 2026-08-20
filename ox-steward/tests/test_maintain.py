from backend.services.runtime import load, list_avatars, patch
from backend.services.skills_index import list_skills
from backend.schemas.models import RuntimePatch


def test_default_runtime():
    prefs = load()
    assert prefs.display_name
    assert prefs.avatar_file
    assert 0.2 <= prefs.walk_speed <= 4


def test_list_avatars_has_digital_human():
    names = list_avatars()
    assert "digital-human.png" in names
    assert "digital-human-walk-2.png" not in names
    assert "digital-human-front.png" not in names
    assert "digital-human-turn.png" not in names


def test_runtime_roundtrip(tmp_path, monkeypatch):
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")
    patched = patch(RuntimePatch(display_name="管家", walk_speed=2.0, walk_wanted=True))
    assert patched.display_name == "管家"
    assert patched.walk_speed == 2.0
    assert patched.walk_wanted is True
    again = load()
    assert again.display_name == "管家"


def test_reject_unknown_avatar(tmp_path, monkeypatch):
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")
    try:
        patch(RuntimePatch(avatar_file="no-such.png"))
        raise AssertionError("should reject")
    except ValueError as exc:
        assert "未知形象" in str(exc)


def test_skills_include_steward():
    names = [item["name"] for item in list_skills()]
    assert "steward" in names
    assert "quote" in names
    assert "remind" in names
