"""Title screen with a live 'attract mode' race running behind the menu."""
import math

import pygame

from core import data
from core.assets import blit_text, text
from core.scene import Scene
from settings import HEIGHT, TITLE, UI_ACCENT, UI_DIM, VERSION, WHITE, WIDTH
from ui.widgets import Menu, MenuItem
from world.camera import Camera
from world.race_world import RaceWorld
from world.renderer import RoadRenderer
from world.track_loader import list_tracks, load_themes, load_track


class TitleScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.t = 0.0
        self.demo_index = 0
        self._new_demo()
        g = game
        from scenes.garage import GarageScene
        from scenes.menus import ControlsScene, OptionsScene
        from scenes.track_select import TrackSelectScene
        self.menu = Menu([
            MenuItem("Career", lambda: g.scenes.push(TrackSelectScene(g, "career")),
                     hint="Win prize money, buy bikes, conquer every road"),
            MenuItem("Quick Race", lambda: g.scenes.push(TrackSelectScene(g, "quick")),
                     hint="Any track, no money or damage at stake"),
            MenuItem("Garage", lambda: g.scenes.push(GarageScene(g)), hint="Buy, repair and choose your bike"),
            MenuItem("Options", lambda: g.scenes.push(OptionsScene(g))),
            MenuItem("How to Play", lambda: g.scenes.push(ControlsScene(g))),
            MenuItem("Quit", g.quit),
        ], game, width=330, spacing=42, size=32)
        self.overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for y in range(HEIGHT):
            a = int(70 + 120 * abs(y / HEIGHT - 0.55))
            self.overlay.fill((0, 0, 0, min(200, a)), (0, y, WIDTH, 1))

    def _new_demo(self):
        tracks = list_tracks()
        track = load_track(tracks[self.demo_index % len(tracks)]["id"])
        self.demo_index += 1
        theme = load_themes()[track["theme"]]
        lib = self.game.library(theme.get("night", False))
        track = dict(track, police=False)
        self.world = RaceWorld(track, lib, data.bike("viper"), seed=self.demo_index, autopilot=True)
        self.world.phase = "race"
        self.world.countdown = 0.0
        self.renderer = RoadRenderer(self.world.road, theme, lib, (WIDTH, HEIGHT))
        self.cam = Camera()
        self.demo_t = 0.0

    def enter(self):
        self.game.audio.music("menu")
        self.game.controls.clear_edges()

    def handle_event(self, e):
        act = self.menu.handle_event(e)
        if act == "back":
            self.menu.index = len(self.menu.items) - 1

    def update(self, dt):
        self.t += dt
        self.demo_t += dt
        w = self.world
        w.update(dt)
        w.drain_events()
        self.cam.follow(w.player, w.road, dt)
        self.renderer.advance(w.player.speed * dt, w.road.curve_at(w.player.z))
        self.menu.update(dt)
        if w.phase == "done" or self.demo_t > 75 or w.player.state == "out":
            self._new_demo()

    def render(self, surf):
        w = self.world
        self.renderer.render(surf, self.cam, w.riders + w.cars, focus=w.player)
        surf.blit(self.overlay, (0, 0))
        W = surf.get_width()
        # logo
        wob = math.sin(self.t * 2.0) * 3
        logo = text(TITLE.upper(), 92, UI_ACCENT, shadow=False, outline=4, italic=True)
        surf.blit(logo, logo.get_rect(center=(W // 2, 78 + wob)))
        sub = text("MOTORBIKE  COMBAT  RACING", 28, WHITE, outline=2)
        surf.blit(sub, sub.get_rect(center=(W // 2, 134)))
        self.menu.draw(surf, W // 2, 200)
        s = self.game.save
        footer = f"Level {s['level']}   ${s['money']}   {data.bike(s['bike_selected'])['name']}"
        if s.data.get("champion"):
            footer = "CHAMPION   " + footer
        blit_text(surf, footer, 22, (16, HEIGHT - 26), WHITE)
        blit_text(surf, f"v{VERSION}", 20, (W - 14, HEIGHT - 26), UI_DIM, anchor="topright")
