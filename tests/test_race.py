import pytest

from core import data
from settings import STEP
from world.race_world import RaceWorld
from world.track_loader import list_tracks, load_themes, load_track


@pytest.mark.parametrize("tid", [t["id"] for t in list_tracks()])
def test_full_autopilot_race_finishes(tid, display):
    from gfx.sprites import SpriteLibrary
    track = load_track(tid)
    night = load_themes()[track["theme"]].get("night", False)
    lib = SpriteLibrary(night=night)
    w = RaceWorld(track, lib, data.bike("viper"), seed=3, autopilot=True)
    steps = 0
    while w.phase != "done" and steps < int(400 / STEP):
        w.update(STEP)
        w.drain_events()
        steps += 1
    assert w.phase == "done", f"race did not finish ({w.time:.0f}s, phase {w.phase})"
    res = w.results()
    places = [row["place"] for row in res["rows"]]
    assert places == list(range(1, len(res["rows"]) + 1))
    assert sum(1 for row in res["rows"] if row["is_player"]) == 1
    assert len(res["rows"]) == 9          # police never appear in the classification
    assert 40 < w.time < 300
    if res["fail"] is None:
        assert res["place"] is not None and res["time"] is not None


def test_grid_and_countdown(world):
    p = world.player
    assert world.phase == "countdown"
    zs = sorted(r.z for r in world.riders)
    assert all(z < world.start_z for z in zs)
    p.input.accel = True
    for _ in range(int(1.0 / STEP)):
        world.update(STEP)
    assert p.speed == 0.0                  # frozen during the countdown
    for _ in range(int(3.0 / STEP)):
        world.update(STEP)
    assert world.phase == "race"


def test_rubber_band_bounds(world):
    world.phase = "race"
    world.countdown = 0
    p = world.player
    for r in world.rivals:
        r.z = p.z + 100000
    world.update(STEP)
    for r in world.rivals:
        assert 0.93 <= r.speed_mult <= 1.0


def test_wrecked_bike_fails_race(world):
    world.phase = "race"
    world.damage_bike(world.player, 500)
    assert world.fail_reason == "wrecked"
    assert world.phase == "fail"


def test_police_spawns_and_can_bust(lib):
    w = RaceWorld(load_track("red_canyon"), lib, data.bike("hornet"), seed=2)
    assert w.has_police
    w.phase = "race"
    p = w.player
    p.z = w.cop_next + 10
    p.speed = 6000
    w._police(STEP)
    assert w.cop is not None and w.cop.is_police
    cop = w.cop
    cop.z = p.z - 100
    p.state = "crashed"
    p.crash_t = 10
    for _ in range(int(1.0 / STEP)):
        w._police(STEP)
    assert w.fail_reason == "busted"
