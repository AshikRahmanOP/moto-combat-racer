"""Throttle Brawl — offline 2D pseudo-3D motorbike combat racing.

Run:  python main.py
Dev/test flags (headless runs are deterministic, one fixed step per frame):
  --headless --frames N --scene race --track sunset_coast --autopilot --seed 1
  --screenshot out.png --shots 100,300 --script "30:return,60:down" --fps-log --mute
"""
import argparse
import datetime
import os
import sys
import traceback

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Throttle Brawl")
    ap.add_argument("--headless", action="store_true", help="no window / no audio device")
    ap.add_argument("--frames", type=int, default=0, help="quit after N frames")
    ap.add_argument("--scene", default="title",
                    choices=["title", "race", "garage", "tracks", "quick", "options", "controls", "results"])
    ap.add_argument("--track", default="sunset_coast")
    ap.add_argument("--autopilot", action="store_true", help="AI drives the player")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--screenshot", default=None)
    ap.add_argument("--shots", default="", help="comma separated frame numbers to screenshot")
    ap.add_argument("--script", default=None, help="frame:key,... scripted key presses")
    ap.add_argument("--fps-log", action="store_true")
    ap.add_argument("--mute", action="store_true")
    ap.add_argument("--save", default=None, help="path of the save file to use")
    return ap.parse_args(argv)


def first_scene(game, opts):
    from scenes.garage import GarageScene
    from scenes.menus import ControlsScene, OptionsScene
    from scenes.race import RaceScene
    from scenes.results import ResultsScene
    from scenes.title import TitleScene
    from scenes.track_select import TrackSelectScene
    if opts.scene == "race":
        return RaceScene(game, opts.track, mode="career" if not opts.autopilot else "quick", seed=opts.seed)
    if opts.scene == "garage":
        return GarageScene(game)
    if opts.scene == "tracks":
        return TrackSelectScene(game, "career")
    if opts.scene == "quick":
        return TrackSelectScene(game, "quick")
    if opts.scene == "options":
        return OptionsScene(game)
    if opts.scene == "controls":
        return ControlsScene(game)
    if opts.scene == "results":
        return ResultsScene.demo(game, opts.track)
    return TitleScene(game)


def main(argv=None):
    opts = parse_args(argv)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from core.game import Game
    game = Game(opts)
    try:
        game.run(first_scene(game, opts))
    except Exception:
        from core.assets import user_dir
        log = os.path.join(user_dir(), "error.log")
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(f"\n=== {datetime.datetime.now().isoformat()} ===\n")
            fh.write(traceback.format_exc())
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
