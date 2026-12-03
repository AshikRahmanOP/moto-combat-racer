"""Generate data/tracks/*.json (seeded, reproducible). Run: python tools/make_tracks.py

Design notes (from research): combat is the star, so tracks are mostly straights and gentle
curves with rolling hills; difficulty raises curve sharpness, hill size, traffic and police.
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "tracks")

SCENERY = {
    "coast": {
        "rules": [
            {"sprites": ["palm0", "palm1", "palm2"], "every": 5, "offset": [1.3, 2.4], "chance": 0.75},
            {"sprites": ["bush0", "bush1", "bush2"], "every": 7, "offset": [1.25, 3.2], "chance": 0.5},
            {"sprites": ["house0", "house1", "house2"], "every": 55, "offset": [2.3, 3.6], "chance": 0.55,
             "from": 0.15, "to": 0.85},
            {"sprites": ["rock0", "rock1"], "every": 40, "offset": [1.6, 3.0], "chance": 0.5},
        ],
        "billboards": [0, 1, 3, 5],
    },
    "forest": {
        "rules": [
            {"sprites": ["pine0", "pine1", "pine2"], "every": 3, "offset": [1.3, 3.8], "chance": 0.8},
            {"sprites": ["tree0", "tree1", "tree2"], "every": 9, "offset": [1.4, 3.0], "chance": 0.6},
            {"sprites": ["bush0", "bush1", "bush2"], "every": 6, "offset": [1.2, 2.2], "chance": 0.5},
            {"sprites": ["rock0", "rock1", "rock2"], "every": 25, "offset": [1.3, 2.8], "chance": 0.6},
            {"sprites": ["house0", "house1"], "every": 140, "offset": [2.4, 3.4], "chance": 0.5},
        ],
        "billboards": [1, 4],
    },
    "desert": {
        "rules": [
            {"sprites": ["cactus0", "cactus1", "cactus2"], "every": 8, "offset": [1.3, 3.5], "chance": 0.6},
            {"sprites": ["drybush0", "drybush1", "drybush2"], "every": 5, "offset": [1.2, 3.6], "chance": 0.5},
            {"sprites": ["redrock0", "redrock1", "redrock2"], "every": 16, "offset": [1.4, 3.4], "chance": 0.6},
            {"sprites": ["mesa0"], "every": 110, "offset": [3.6, 5.0], "chance": 0.6},
        ],
        "billboards": [0, 2, 3],
    },
    "city": {
        "rules": [
            {"sprites": ["building0", "building1", "building2"], "every": 4, "offset": [1.55, 2.1], "chance": 0.9},
            {"sprites": ["lamp"], "every": 6, "offset": [1.2, 1.22], "chance": 1.0},
            {"sprites": ["bush0", "bush2"], "every": 15, "offset": [1.25, 1.4], "chance": 0.4},
        ],
        "billboards": [2, 4, 5, 1],
    },
    "mountain": {
        "rules": [
            {"sprites": ["snowpine0", "snowpine1", "snowpine2"], "every": 4, "offset": [1.3, 3.8], "chance": 0.75},
            {"sprites": ["pine0", "pine1"], "every": 7, "offset": [1.4, 3.0], "chance": 0.5},
            {"sprites": ["rock0", "rock1", "rock2"], "every": 10, "offset": [1.25, 2.6], "chance": 0.55},
            {"sprites": ["house1", "house2"], "every": 160, "offset": [2.5, 3.5], "chance": 0.5},
        ],
        "billboards": [4],
    },
}

TRACKS = [
    dict(id="sunset_coast", name="Sunset Coast", theme="coast", order=1, difficulty=1, seed=101,
         target=3000, max_curve=3.5, max_hill=25, straight_bias=0.45, traffic=20, oncoming=0.4, police=False),
    dict(id="pine_valley", name="Pine Valley", theme="forest", order=2, difficulty=2, seed=202,
         target=3300, max_curve=4.0, max_hill=40, straight_bias=0.4, traffic=24, oncoming=0.45, police=False),
    dict(id="red_canyon", name="Red Canyon", theme="desert", order=3, difficulty=3, seed=303,
         target=3500, max_curve=4.2, max_hill=45, straight_bias=0.45, traffic=26, oncoming=0.45, police=True),
    dict(id="neon_boulevard", name="Neon Boulevard", theme="city", order=4, difficulty=4, seed=404,
         target=3600, max_curve=3.2, max_hill=16, straight_bias=0.5, traffic=38, oncoming=0.5, police=True),
    dict(id="summit_pass", name="Summit Pass", theme="mountain", order=5, difficulty=5, seed=505,
         target=3800, max_curve=5.0, max_hill=60, straight_bias=0.3, traffic=26, oncoming=0.45, police=True),
]


def gen_sections(rng, t):
    sections = []
    total = 0
    height = 0.0
    while total < t["target"]:
        enter = rng.choice([25, 30, 40, 50])
        hold = rng.choice([30, 50, 70, 90, 120])
        leave = rng.choice([25, 30, 40, 50])
        if rng.random() < t["straight_bias"]:
            curve = 0.0
        else:
            curve = round(rng.choice([-1, 1]) * rng.uniform(1.2, t["max_curve"]), 1)
        hill = 0.0
        if rng.random() < 0.65:
            hill = round(rng.uniform(-t["max_hill"], t["max_hill"]), 1)
            if abs(height + hill) > t["max_hill"] * 1.2:
                hill = -hill
        height += hill
        sections.append({"enter": enter, "hold": hold, "leave": leave, "curve": curve, "hill": hill})
        total += enter + hold + leave
        if rng.random() < 0.15:  # S-bend
            c = round(-curve if curve else rng.choice([-1, 1]) * t["max_curve"] * 0.6, 1)
            sections.append({"enter": 30, "hold": 40, "leave": 30, "curve": c, "hill": 0.0})
            total += 100
    return sections


def main():
    os.makedirs(OUT, exist_ok=True)
    for t in TRACKS:
        rng = random.Random(t["seed"])
        theme = SCENERY[t["theme"]]
        fixed = []
        for k, b in enumerate(theme["billboards"] * 2):
            fixed.append({"sprite": f"billboard{b}", "at": round(0.08 + k * 0.11, 3),
                          "offset": round((-1 if k % 2 else 1) * rng.uniform(1.4, 1.9), 2)})
        diff = t["difficulty"]
        track = {
            "id": t["id"], "name": t["name"], "theme": t["theme"], "order": t["order"],
            "difficulty": diff, "seed": t["seed"], "laps": 1,
            "rivals": 8, "police": t["police"],
            "traffic": {"count": t["traffic"], "oncoming": t["oncoming"],
                        "kinds": ["sedan", "sedan", "compact", "compact", "van", "pickup", "truck"]},
            "prize": [int(p * (1 + 0.25 * (diff - 1))) for p in (1000, 600, 300)],
            "sections": gen_sections(rng, t),
            "scenery": {"rules": theme["rules"], "fixed": fixed, "posts": True, "signs": True},
        }
        path = os.path.join(OUT, f"{t['id']}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(track, fh, indent=1)
        segs = sum(s["enter"] + s["hold"] + s["leave"] for s in track["sections"])
        print(f"wrote {path}: {len(track['sections'])} sections, {segs} segments")
    return 0


if __name__ == "__main__":
    sys.exit(main())
