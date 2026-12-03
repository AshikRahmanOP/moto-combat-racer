"""Pre-generate all sound effects and music into assets/ (run once; output is committed/bundled).
Usage: python tools/make_audio.py"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import synth  # noqa: E402


def main():
    t0 = time.perf_counter()
    for name in synth.SFX:
        synth.generate(name, os.path.join(ROOT, "assets", "sounds", f"{name}.wav"))
    t1 = time.perf_counter()
    print(f"{len(synth.SFX)} sfx in {t1 - t0:.1f}s")
    for name in synth.SONGS:
        t = time.perf_counter()
        synth.generate(name, os.path.join(ROOT, "assets", "music", f"{name}.wav"))
        print(f"song {name}: {time.perf_counter() - t:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
