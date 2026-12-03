"""Smoke-test every scene through the real Game loop (headless) and the career economy."""
import os
import types

import pytest

from core.save import SaveData


def make_game(tmp_path, **kw):
    from core.game import Game
    opts = types.SimpleNamespace(headless=True, frames=kw.get("frames", 60), screenshot=None, shots="",
                                 script=kw.get("script"), fps_log=False, mute=True,
                                 save=str(tmp_path / "save.json"), autopilot=kw.get("autopilot", False),
                                 scene=kw.get("scene", "title"), track=kw.get("track", "sunset_coast"), seed=1,
                                 keep_pygame=True)
    return Game(opts), opts


@pytest.mark.parametrize("scene", ["title", "tracks", "quick", "garage", "options", "controls", "results", "race"])
def test_scene_runs(tmp_path, scene):
    import main
    game, opts = make_game(tmp_path, scene=scene, frames=90)
    game.run(main.first_scene(game, opts))
    assert game.frame == 90


def test_menu_navigation_into_race(tmp_path):
    import main
    from scenes.race import RaceScene
    game, opts = make_game(tmp_path, scene="title", frames=40, script="5:return,15:return")
    seen = []
    orig = game.scenes.replace

    def spy(scene):
        seen.append(type(scene).__name__)
        orig(scene)
    game.scenes.replace = spy
    game.run(main.first_scene(game, opts))
    assert "RaceScene" in seen
    assert RaceScene is not None


def test_pause_and_resume(tmp_path):
    import main
    game, opts = make_game(tmp_path, scene="race", frames=60, script="20:escape,40:escape")
    names = []
    orig_push = game.scenes.push

    def spy(scene):
        names.append(type(scene).__name__)
        orig_push(scene)
    game.scenes.push = spy
    game.run(main.first_scene(game, opts))
    assert "PauseScene" in names


def results_for(place, fail=None, kos=0, condition=80.0):
    rows = [{"name": "YOU", "time": 90.0, "status": "1:30.00", "is_player": True, "kos": kos, "rider": None,
             "place": place or 9}]
    return {"rows": rows, "place": place, "fail": fail, "time": 90.0 if place else None, "kos": kos,
            "condition": condition, "ko_bonus": kos * 150}


def test_career_prize_and_unlock(tmp_path):
    from scenes.results import ResultsScene
    from world.track_loader import load_track
    game, _ = make_game(tmp_path)
    money0 = game.save["money"]
    rs = ResultsScene(game, results_for(1, kos=2), load_track("sunset_coast"), "career")
    rs.enter()
    assert game.save["money"] == money0 + 1000 + 300
    assert game.save["tracks_unlocked"] == 2
    assert "sunset_coast" in game.save["qualified"]
    assert game.save["best_times"]["sunset_coast"] == 90.0
    assert game.save.condition("sparrow") == 80.0
    assert os.path.exists(game.save.path)


def test_busted_fine(tmp_path):
    from scenes.results import ResultsScene
    from world.track_loader import load_track
    game, _ = make_game(tmp_path)
    game.save["money"] = 5000
    rs = ResultsScene(game, results_for(None, fail="busted"), load_track("red_canyon"), "career")
    rs.enter()
    assert game.save["money"] == 5000 - 600
    assert game.save["tracks_unlocked"] == 1


def test_level_up_after_all_qualified(tmp_path):
    from scenes.results import ResultsScene
    from world.track_loader import list_tracks, load_track
    game, _ = make_game(tmp_path)
    ids = [t["id"] for t in list_tracks()]
    game.save["tracks_unlocked"] = 5
    game.save["qualified"] = ids[:-1]
    rs = ResultsScene(game, results_for(2), load_track(ids[-1]), "career")
    rs.enter()
    assert game.save["level"] == 2
    assert game.save["qualified"] == []


def test_quick_race_changes_nothing(tmp_path):
    from scenes.results import ResultsScene
    from world.track_loader import load_track
    game, _ = make_game(tmp_path)
    before = dict(game.save.data)
    rs = ResultsScene(game, results_for(1), load_track("sunset_coast"), "quick")
    rs.enter()
    assert game.save["money"] == before["money"]
    assert game.save["tracks_unlocked"] == before["tracks_unlocked"]


def test_garage_buy_and_repair(tmp_path):
    from scenes.garage import GarageScene, repair_cost
    from core import data
    game, _ = make_game(tmp_path)
    g = GarageScene(game)
    g.index = data.bike_index("hornet")
    game.save["money"] = 100
    g.do("buy")
    assert "hornet" not in game.save["bikes_owned"]
    game.save["money"] = 3000
    g.do("buy")
    assert "hornet" in game.save["bikes_owned"]
    assert game.save["bike_selected"] == "hornet"
    assert game.save["money"] == 500
    game.save.set_condition("hornet", 50)
    cost = repair_cost(data.bike("hornet"), 50)
    game.save["money"] = cost
    g.do("repair")
    assert game.save.condition("hornet") == 100
    assert game.save["money"] == 0
    game.save.set_condition("hornet", 5)
    g.do("patch")
    assert game.save.condition("hornet") >= 35


def test_save_isolated(tmp_path):
    s = SaveData.load(str(tmp_path / "save.json"))
    assert s.path.startswith(str(tmp_path))
