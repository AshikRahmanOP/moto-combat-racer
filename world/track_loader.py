"""Load track JSON files and build Road objects (geometry + scenery)."""
import glob
import json
import os
import random

from core.assets import resource_path
from settings import SEGMENT_LENGTH
from world.road import Road

START_INDEX = 24        # segment holding the start/finish gantry
START_PAD = 70          # straight segments at the beginning of every track
END_PAD = 50

REQUIRED_SECTION_KEYS = ("enter", "hold", "leave", "curve", "hill")


class TrackError(ValueError):
    pass


def _tracks_dir():
    return resource_path(os.path.join("data", "tracks"))


def list_tracks():
    """All track metadata dicts sorted by their 'order' field."""
    out = []
    for path in glob.glob(os.path.join(_tracks_dir(), "*.json")):
        with open(path, encoding="utf-8") as fh:
            out.append(json.load(fh))
    out.sort(key=lambda t: (t.get("order", 99), t["id"]))
    return out


def load_track(track_id):
    path = os.path.join(_tracks_dir(), f"{track_id}.json")
    if not os.path.exists(path):
        raise TrackError(f"unknown track '{track_id}'")
    with open(path, encoding="utf-8") as fh:
        track = json.load(fh)
    validate(track)
    return track


def load_themes():
    with open(resource_path(os.path.join("data", "themes.json")), encoding="utf-8") as fh:
        return json.load(fh)


def validate(track):
    for key in ("id", "name", "theme", "sections"):
        if key not in track:
            raise TrackError(f"track missing '{key}'")
    if not track["sections"]:
        raise TrackError("track has no sections")
    for i, sec in enumerate(track["sections"]):
        for k in REQUIRED_SECTION_KEYS:
            if k not in sec:
                raise TrackError(f"section {i} missing '{k}'")
        if sec["enter"] < 0 or sec["hold"] < 0 or sec["leave"] < 0:
            raise TrackError(f"section {i} has negative length")
        if abs(sec["curve"]) > 8:
            raise TrackError(f"section {i} curve too sharp")
        if abs(sec["hill"]) > 80:
            raise TrackError(f"section {i} hill too steep")


def build_road(track):
    road = Road()
    road.add_straight(START_PAD)
    for sec in track["sections"]:
        road.add_road(sec["enter"], sec["hold"], sec["leave"], sec["curve"], sec["hill"])
    y = road.last_y()
    if abs(y) > 1:
        road.add_road(40, 40, 40, 0, -y / SEGMENT_LENGTH)
    road.add_straight(END_PAD)
    road.finalize()
    if len(road.segments) < 500:
        raise TrackError("track too short (< 500 segments)")
    for i in (START_INDEX, START_INDEX + 1):
        road.segments[i].kind = "start"
    _place_scenery(road, track)
    return road


def _place_scenery(road, track):
    segs = road.segments
    n = len(segs)
    rng = random.Random(track.get("seed", 1))
    sc = track.get("scenery", {})
    blocked = set(range(START_INDEX - 3, START_INDEX + 4))
    segs[START_INDEX].sprites.append(("gantry", 0.0))

    for rule in sc.get("rules", []):
        every = max(1, int(rule.get("every", 8)))
        lo = int(rule.get("from", 0.0) * n)
        hi = int(rule.get("to", 1.0) * n)
        chance = rule.get("chance", 1.0)
        omin, omax = rule.get("offset", [1.3, 2.0])
        side = rule.get("side", "both")
        names = rule["sprites"]
        i = lo + rng.randrange(every)
        while i < hi:
            if i not in blocked:
                sides = (-1, 1) if side == "both" else ((-1,) if side == "left" else (1,))
                for sgn in sides:
                    if rng.random() <= chance:
                        segs[i].sprites.append((rng.choice(names), sgn * rng.uniform(omin, omax)))
            i += every + (rng.randint(-1, 1) if every > 3 else 0)

    for fx in sc.get("fixed", []):
        idx = int(fx["at"] * n) % n
        if idx not in blocked:
            segs[idx].sprites.append((fx["sprite"], fx["offset"]))

    if sc.get("posts", True):
        for i in range(0, n, 12):
            if i not in blocked:
                segs[i].sprites.append(("post", -1.12))
                segs[i].sprites.append(("post", 1.12))

    if sc.get("signs", True):
        prev = 0.0
        for i, seg in enumerate(segs):
            c = seg.curve
            if abs(prev) < 1.0 <= abs(c):
                for k in (0, 12, 24):
                    j = (i + k) % n
                    if j in blocked:
                        continue
                    if c > 0:
                        segs[j].sprites.append(("sign_r", -1.25))
                    else:
                        segs[j].sprites.append(("sign_l", 1.25))
            prev = c


def start_z():
    """World z of the start/finish line."""
    return START_INDEX * SEGMENT_LENGTH + SEGMENT_LENGTH * 0.5
