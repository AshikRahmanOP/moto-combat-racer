import json

from core.save import DEFAULTS, SaveData


def test_defaults_when_missing(tmp_path):
    s = SaveData.load(str(tmp_path / "save.json"))
    assert s["money"] == DEFAULTS["money"]
    assert s["bike_selected"] == "sparrow"


def test_round_trip(tmp_path):
    path = str(tmp_path / "save.json")
    s = SaveData.load(path)
    s["money"] = 4321
    s.set_condition("sparrow", 55.55)
    s.settings["music"] = 0.3
    s.save()
    s2 = SaveData.load(path)
    assert s2["money"] == 4321
    assert s2.condition("sparrow") == 55.5 or s2.condition("sparrow") == 55.6
    assert s2.settings["music"] == 0.3


def test_corrupt_file_is_backed_up(tmp_path):
    path = tmp_path / "save.json"
    path.write_text("{not json", encoding="utf-8")
    s = SaveData.load(str(path))
    assert s["money"] == DEFAULTS["money"]
    assert (tmp_path / "save.corrupt.json").exists()


def test_new_keys_merged(tmp_path):
    path = tmp_path / "save.json"
    path.write_text(json.dumps({"version": 1, "money": 10, "settings": {"music": 0.1}}), encoding="utf-8")
    s = SaveData.load(str(path))
    assert s["money"] == 10
    assert s.settings["music"] == 0.1
    assert "sfx" in s.settings          # added from defaults
    assert "stats" in s.data


def test_condition_clamped(tmp_path):
    s = SaveData.load(str(tmp_path / "save.json"))
    s.set_condition("sparrow", -20)
    assert s.condition("sparrow") == 0
    s.set_condition("sparrow", 250)
    assert s.condition("sparrow") == 100
