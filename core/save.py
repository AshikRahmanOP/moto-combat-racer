"""Versioned JSON save file with atomic writes and migrations."""
import copy
import json
import os

from core.assets import user_dir
from core.input import DEFAULT_KEYS

CURRENT_VERSION = 1

DEFAULTS = {
    "version": CURRENT_VERSION,
    "money": 750,
    "level": 1,
    "bikes_owned": ["sparrow"],
    "bike_selected": "sparrow",
    "bike_condition": {"sparrow": 100},
    "tracks_unlocked": 1,
    "qualified": [],              # track ids qualified at the current level
    "best_times": {},
    "stats": {"races": 0, "wins": 0, "knockouts": 0, "busted": 0, "earned": 0},
    "settings": {
        "music": 0.6,
        "sfx": 0.8,
        "fullscreen": False,
        "rubber_band": True,
        "difficulty": "normal",
        "show_fps": False,
        "keys": copy.deepcopy(DEFAULT_KEYS),
    },
}

MIGRATIONS = {
    # 1: migrate_1_to_2,
}


def _merge(defaults, loaded):
    """Recursively overlay loaded values on defaults so new keys appear automatically."""
    out = copy.deepcopy(defaults)
    for k, v in loaded.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "keys":
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


class SaveData:
    def __init__(self, data=None, path=None):
        self.path = path or os.path.join(user_dir(), "save.json")
        self.data = data if data is not None else copy.deepcopy(DEFAULTS)

    @classmethod
    def load(cls, path=None):
        path = path or os.path.join(user_dir(), "save.json")
        if not os.path.exists(path):
            return cls(path=path)
        try:
            with open(path, encoding="utf-8") as fh:
                raw = json.load(fh)
            if not isinstance(raw, dict):
                raise ValueError("save root is not an object")
        except (OSError, ValueError):
            try:
                os.replace(path, path.replace(".json", ".corrupt.json"))
            except OSError:
                pass
            return cls(path=path)
        version = raw.get("version", 1)
        while version < CURRENT_VERSION and version in MIGRATIONS:
            raw = MIGRATIONS[version](raw)
            version += 1
        raw["version"] = CURRENT_VERSION
        return cls(_merge(DEFAULTS, raw), path)

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, indent=2)
        os.replace(tmp, self.path)

    # convenience accessors -------------------------------------------------
    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    @property
    def settings(self):
        return self.data["settings"]

    def condition(self, bike_id):
        return self.data["bike_condition"].get(bike_id, 100)

    def set_condition(self, bike_id, value):
        self.data["bike_condition"][bike_id] = max(0, min(100, round(value, 1)))
