import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["THROTTLE_BRAWL_HOME"] = tempfile.mkdtemp(prefix="tb_test_home_")

import pygame  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((960, 540))
    yield
    pygame.quit()


@pytest.fixture(scope="session")
def lib(display):
    from gfx.sprites import SpriteLibrary
    return SpriteLibrary(night=False)


@pytest.fixture
def world(lib):
    from core import data
    from world.race_world import RaceWorld
    from world.track_loader import load_track
    return RaceWorld(load_track("sunset_coast"), lib, data.bike("sparrow"), seed=1)
