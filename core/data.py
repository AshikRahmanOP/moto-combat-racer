"""Cached loading of JSON game data (bikes, riders, attacks)."""
import json
import os

from core.assets import resource_path

_cache = {}


def _load(name):
    if name not in _cache:
        with open(resource_path(os.path.join("data", name)), encoding="utf-8") as fh:
            _cache[name] = json.load(fh)
    return _cache[name]


def bikes():
    return _load("bikes.json")


def bike(bike_id):
    for b in bikes():
        if b["id"] == bike_id:
            return b
    return bikes()[0]


def bike_index(bike_id):
    for i, b in enumerate(bikes()):
        if b["id"] == bike_id:
            return i
    return 0


def riders():
    return _load("riders.json")


def attacks():
    return _load("attacks.json")
