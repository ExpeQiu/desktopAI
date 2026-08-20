from backend.services.scene_contract import MissingContextError, ensure_context, infer_scene, load_scenes


def test_load_scenes_has_steward():
    scenes = load_scenes()
    assert "steward" in scenes
    assert "briefing" in scenes
    assert scenes["steward"].skill_names


def test_infer_scene():
    assert infer_scene("上证指数怎么样", "auto") == "quote"
    assert infer_scene("提醒我开会", "auto") == "remind"
    assert infer_scene("你好", "auto") == "steward"


def test_missing_context():
    scenes = load_scenes()
    try:
        ensure_context(scenes["briefing"], {})
        raise AssertionError("should miss user_name")
    except MissingContextError as exc:
        assert "user_name" in exc.missing
