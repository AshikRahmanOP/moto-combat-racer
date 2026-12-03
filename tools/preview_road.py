"""Render still frames of every track (headless) to check the road renderer visually.
Usage: python tools/preview_road.py OUT_DIR [track_id ...]"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from gfx.sprites import SpriteLibrary  # noqa: E402
from settings import HEIGHT, PLAYER_Z, SEGMENT_LENGTH, WIDTH  # noqa: E402
from world.camera import Camera  # noqa: E402
from world.renderer import RoadRenderer  # noqa: E402
from world.track_loader import build_road, list_tracks, load_themes, load_track, start_z  # noqa: E402


class Dummy:
    def __init__(self, z, x, scheme=0, pose="straight", car=None):
        self.z, self.x, self.scheme, self.pose, self.car = z, x, scheme, pose, car

    def sprite(self, lib):
        if self.car:
            return lib.car(*self.car)
        return lib.rider(self.scheme, self.pose, number=self.scheme + 1)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    ids = sys.argv[2:] or [t["id"] for t in list_tracks()]
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    themes = load_themes()
    for tid in ids:
        track = load_track(tid)
        theme = themes[track["theme"]]
        t0 = time.perf_counter()
        lib = SpriteLibrary(night=theme.get("night", False))
        road = build_road(track)
        rr = RoadRenderer(road, theme, lib, (WIDTH, HEIGHT))
        t1 = time.perf_counter()
        print(f"{tid}: {len(road.segments)} segs, build {t1 - t0:.2f}s")
        for k, frac in enumerate((0.0, 0.2, 0.45, 0.7)):
            if frac == 0.0:
                pz = start_z() - 3 * SEGMENT_LENGTH
            else:
                pz = road.length * frac
            player = Dummy(pz, 0.1, 0, "lean_r" if k % 2 else "straight")
            ents = [player,
                    Dummy(pz + 600, -0.45, 1, "punch_r"),
                    Dummy(pz + 1500, 0.5, 2, "kick_l"),
                    Dummy(pz + 4000, 0.4, 3, "straight"),
                    Dummy(pz + 9000, 0.5, None, car=("sedan", 1, False)),
                    Dummy(pz + 14000, -0.5, None, car=("truck", 3, True)),
                    Dummy(pz + 20000, 0.25, None, car=("van", 2, False))]
            cam = Camera()
            cam.follow(player, road, 1 / 60)
            t2 = time.perf_counter()
            for _ in range(10):
                rr.render(screen, cam, ents, focus=player)
            t3 = time.perf_counter()
            pygame.image.save(screen, os.path.join(out, f"{tid}_{k}.png"))
            print(f"   frame {k}: {(t3 - t2) / 10 * 1000:.1f} ms/render")
    pygame.quit()


if __name__ == "__main__":
    main()
