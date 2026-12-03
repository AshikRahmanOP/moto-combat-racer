import pytest

from settings import HEIGHT, SEGMENT_LENGTH, WIDTH
from world.camera import Camera
from world.renderer import RoadRenderer
from world.track_loader import (START_INDEX, TrackError, build_road, list_tracks, load_themes, load_track,
                                validate)

TRACK_IDS = [t["id"] for t in list_tracks()]


def test_five_tracks_in_order():
    assert TRACK_IDS == ["sunset_coast", "pine_valley", "red_canyon", "neon_boulevard", "summit_pass"]


@pytest.mark.parametrize("tid", TRACK_IDS)
def test_track_builds_and_loops(tid, lib):
    track = load_track(tid)
    road = build_road(track)
    assert len(road.segments) >= 500
    assert road.length == len(road.segments) * SEGMENT_LENGTH
    # height returns to ground level so the loop is seamless
    assert abs(road.segments[-1].p2.wy - road.segments[0].p1.wy) < 1.0
    # consecutive segments share heights
    for a, b in zip(road.segments, road.segments[1:]):
        assert a.p2.wy == b.p1.wy
    assert road.segments[START_INDEX].kind == "start"
    # every scenery sprite referenced exists in the sprite library
    for seg in road.segments:
        for name, _ in seg.sprites:
            assert name in lib.scenery, name
    assert track["theme"] in load_themes()


@pytest.mark.parametrize("tid", TRACK_IDS)
def test_renderer_smoke(tid, lib):
    import pygame
    track = load_track(tid)
    theme = load_themes()[track["theme"]]
    road = build_road(track)
    rr = RoadRenderer(road, theme, lib, (WIDTH, HEIGHT))
    surf = pygame.Surface((WIDTH, HEIGHT))
    cam = Camera()
    for frac in (0.0, 0.33, 0.66, 0.999):
        cam.z = road.length * frac
        cam.y = road.height_at(cam.z + 840) + 1000
        rr.render(surf, cam, [])
    # something other than sky was drawn in the lower half (the road)
    assert surf.get_at((WIDTH // 2, HEIGHT - 5)) != surf.get_at((WIDTH // 2, 5))


def test_validate_rejects_bad_tracks():
    with pytest.raises(TrackError):
        validate({"id": "x", "name": "x", "theme": "coast", "sections": []})
    with pytest.raises(TrackError):
        validate({"id": "x", "name": "x", "theme": "coast",
                  "sections": [{"enter": 1, "hold": 1, "leave": 1, "curve": 20, "hill": 0}]})
    with pytest.raises(TrackError):
        load_track("does_not_exist")


def test_wrap_dz():
    track = load_track("sunset_coast")
    road = build_road(track)
    L = road.length
    assert road.wrap_dz(100, 300) == 200
    assert road.wrap_dz(L - 100, 100) == pytest.approx(200)
    assert road.wrap_dz(100, L - 100) == pytest.approx(-200)
