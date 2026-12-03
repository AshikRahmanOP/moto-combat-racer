"""Headless race simulator for balancing/debugging (no rendering, runs ~20x real time).

Usage: python tools/sim_race.py [track_id] [--seed N] [--verbose] [--bike ID] [--level N] [--manual]
Prints crash causes, hits, KOs, finishing order and timings. --manual: player holds throttle
and steers to the centre line only (a 'lazy human') instead of the full autopilot.
"""
import argparse
import collections
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from core import data  # noqa: E402
from gfx.sprites import SpriteLibrary  # noqa: E402
from settings import MAX_SPEED, STEP  # noqa: E402
from world.race_world import RaceWorld, fmt_time  # noqa: E402
from world.track_loader import load_themes, load_track  # noqa: E402


def run(track_id, seed, verbose=False, bike="sparrow", level=1, manual=False, difficulty="normal",
        rubber=True, lib=None, max_time=400.0):
    track = load_track(track_id)
    theme = load_themes()[track["theme"]]
    lib = lib or SpriteLibrary(night=theme.get("night", False))
    w = RaceWorld(track, lib, data.bike(bike), level=level, seed=seed, autopilot=not manual,
                  difficulty=difficulty, rubber_band=rubber)
    stats = collections.Counter()
    p = w.player
    t0 = time.perf_counter()
    samples = []
    while w.phase != "done" and w.time < max_time:
        if manual:
            p.input.accel = True
            p.input.steer = max(-1.0, min(1.0, (0.35 - p.x) * 4))
        w.update(STEP)
        for kind, kw in w.drain_events():
            if kind == "crash":
                r = kw["rider"]
                who = "player" if r.is_player else ("cop" if r.is_police else "rival")
                stats[f"crash_{who}_{kw['cause']}"] += 1
                if verbose and r.is_player:
                    print(f"  t={w.time:6.2f} PLAYER CRASH cause={kw['cause']} x={r.x:.2f} spd={r.speed:.0f}")
            elif kind == "hit":
                a, t = kw["attacker"], kw["target"]
                if t.is_player:
                    stats["hits_on_player"] += 1
                    stats["dmg_on_player"] += kw["damage"]
                elif a.is_player:
                    stats["hits_by_player"] += 1
                else:
                    stats["hits_rival_rival"] += 1
            elif kind == "ko":
                t = kw["target"]
                stats["ko_player" if t.is_player else ("ko_cop" if t.is_police else "ko_rival")] += 1
            elif kind in ("busted", "wrecked", "police", "finish"):
                stats[kind] += 1
                if verbose:
                    print(f"  t={w.time:6.2f} {kind} {kw}")
        if int(w.time * 10) % 100 == 0 and w.phase == "race":
            samples.append((round(w.time), w.position_of(p), round(p.speed / MAX_SPEED, 2)))
    wall = time.perf_counter() - t0
    res = w.results()
    return w, res, stats, wall, samples


def batch(seeds, manual, bike_for_track, difficulty="normal"):
    from world.track_loader import list_tracks
    libs = {}
    print(f"{'track':<16}{'bike':<9}{'place':>6}{'fail':>9}{'time':>10}{'cond':>6}{'pKO':>5}{'rKO':>5}"
          f"{'hitP':>6}{'hitBy':>6}{'r-r':>5}{'crP':>5}{'crR':>5}{'bust':>5}")
    for t in list_tracks():
        theme = load_themes()[t["theme"]]
        night = theme.get("night", False)
        if night not in libs:
            libs[night] = SpriteLibrary(night=night)
        for s in range(seeds):
            bike = bike_for_track(t)
            w, res, st, wall, _ = run(t["id"], s + 1, False, bike, 1, manual, difficulty, True, libs[night])
            crp = sum(v for k, v in st.items() if k.startswith("crash_player"))
            crr = sum(v for k, v in st.items() if k.startswith("crash_rival"))
            print(f"{t['id']:<16}{bike:<9}{str(res['place']):>6}{str(res['fail'] or '-'):>9}"
                  f"{fmt_time(res['time']):>10}{res['condition']:>6.0f}{st['ko_player']:>5}{st['ko_rival']:>5}"
                  f"{st['hits_on_player']:>6}{st['hits_by_player']:>6}{st['hits_rival_rival']:>5}"
                  f"{crp:>5}{crr:>5}{st['busted']:>5}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track", nargs="?", default="sunset_coast")
    ap.add_argument("--batch", type=int, default=0, help="run every track with N seeds")
    ap.add_argument("--par", action="store_true", help="batch: ride the par bike for each track")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--bike", default="sparrow")
    ap.add_argument("--level", type=int, default=1)
    ap.add_argument("--manual", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--difficulty", default="normal")
    ap.add_argument("--no-rubber", action="store_true")
    a = ap.parse_args()
    pygame.init()
    pygame.display.set_mode((64, 64))
    if a.batch:
        from world.race_world import PAR_BIKE
        ids = [b["id"] for b in data.bikes()]

        def pick(t):
            return ids[PAR_BIKE[t.get("difficulty", 1) - 1]] if a.par else a.bike
        batch(a.batch, a.manual, pick, a.difficulty)
        return
    w, res, stats, wall, samples = run(a.track, a.seed, a.verbose, a.bike, a.level, a.manual, a.difficulty,
                                       not a.no_rubber)
    print(f"track={a.track} seed={a.seed} bike={a.bike} sim_time={w.time:.1f}s wall={wall:.1f}s "
          f"x{w.time / max(wall, 1e-6):.0f}")
    print(f"player place={res['place']} fail={res['fail']} time={fmt_time(res['time'])} "
          f"condition={res['condition']:.0f} kos={res['kos']}")
    for k in sorted(stats):
        print(f"  {k}: {stats[k]:.0f}")
    for row in res["rows"]:
        print(f"  {row['place']}. {row['name']:<14} {row['status']:>10}  kos={row['kos']}")
    print("  samples (t, pos, speed%):", samples[::3][:20])


if __name__ == "__main__":
    main()
