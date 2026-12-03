"""Track selection (career or quick race) with rendered previews of each road."""
import pygame

from core import data
from core.assets import blit_text
from core.input import menu_action
from core.scene import Scene
from settings import HEIGHT, MAX_SPEED, SEGMENT_LENGTH, UI_ACCENT, UI_DIM, WHITE, WIDTH
from ui.widgets import bar, draw_title, health_color, panel
from world.camera import Camera
from world.race_world import fmt_time
from world.renderer import RoadRenderer
from world.track_loader import build_road, list_tracks, load_themes

METERS_PER_UNIT = (260 / 3.6) / MAX_SPEED
GREEN = (90, 220, 110)
RED = (240, 70, 60)


class _Still:
    """Fake entity used to decorate previews."""

    def __init__(self, z, x, spr):
        self.z, self.x, self._spr = z, x, spr

    def sprite(self, lib):
        return self._spr


class TrackSelectScene(Scene):
    _previews = {}

    def __init__(self, game, mode="career"):
        super().__init__(game)
        self.mode = mode
        self.tracks = list_tracks()
        self.t = 0.0
        self.msg = None
        self.msg_t = 0.0
        save = game.save
        self.index = 0
        if mode == "career":
            unlocked = min(save["tracks_unlocked"], len(self.tracks))
            self.index = unlocked - 1
            for i in range(unlocked):
                if self.tracks[i]["id"] not in save["qualified"]:
                    self.index = i
                    break

    def unlocked(self, i):
        return self.mode == "quick" or i < self.game.save["tracks_unlocked"]

    def preview(self, i):
        tid = self.tracks[i]["id"]
        img = self._previews.get(tid)
        if img is None:
            track = self.tracks[i]
            theme = load_themes()[track["theme"]]
            lib = self.game.library(theme.get("night", False))
            road = build_road(track)
            rr = RoadRenderer(road, theme, lib, (WIDTH, HEIGHT))
            cam = Camera()
            z = road.length * 0.31
            cam.z = z
            cam.y = road.height_at(z + 800) + 1000
            ents = [_Still(z + 1100, 0.3, lib.rider(1, "punch_l", number=4)),
                    _Still(z + 1150, -0.05, lib.rider(2, "lean_r", number=7)),
                    _Still(z + 5000, 0.5, lib.car("sedan", 4)),
                    _Still(z + 9000, -0.5, lib.car("van", 2, True))]
            full = pygame.Surface((WIDTH, HEIGHT))
            rr.render(full, cam, ents)
            img = pygame.transform.smoothscale(full, (480, 270))
            self._previews[tid] = img
        return img

    def start(self):
        if not self.unlocked(self.index):
            self.flash("Locked - qualify on the previous track first")
            self.game.audio.play("menu_back")
            return
        save = self.game.save
        if self.mode == "career":
            cond = save.condition(save["bike_selected"])
            if cond <= 0:
                self.flash("Your bike is wrecked! Repair it in the Garage (G).")
                self.game.audio.play("menu_back")
                return
        from scenes.race import RaceScene
        self.game.audio.play("menu_select")
        self.game.scenes.replace(RaceScene(self.game, self.tracks[self.index]["id"], self.mode))

    def flash(self, msg):
        self.msg = msg
        self.msg_t = 2.5

    def handle_event(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_g:
            from scenes.garage import GarageScene
            self.game.scenes.push(GarageScene(self.game))
            return
        act = menu_action(e)
        if act in ("left", "up"):
            self.index = (self.index - 1) % len(self.tracks)
            self.game.audio.play("menu_move")
        elif act in ("right", "down"):
            self.index = (self.index + 1) % len(self.tracks)
            self.game.audio.play("menu_move")
        elif act == "select":
            self.start()
        elif act == "back":
            self.game.audio.play("menu_back")
            self.game.scenes.pop()

    def update(self, dt):
        self.t += dt
        if self.msg_t > 0:
            self.msg_t -= dt

    def render(self, surf):
        from scenes.menus import menu_background
        menu_background(surf, self.t)
        W, H = surf.get_size()
        save = self.game.save
        draw_title(surf, "CAREER" if self.mode == "career" else "QUICK RACE", 40, 52)
        if self.mode == "career":
            blit_text(surf, f"LEVEL {save['level']}", 26, (24, 24), UI_ACCENT)
        blit_text(surf, f"${save['money']}", 30, (W - 24, 22), WHITE, anchor="topright")

        track = self.tracks[self.index]
        unlocked = self.unlocked(self.index)
        img = self.preview(self.index)
        x0, y0 = 30, 80
        pygame.draw.rect(surf, UI_ACCENT if unlocked else (80, 80, 90), (x0 - 4, y0 - 4, 488, 278), border_radius=6)
        surf.blit(img, (x0, y0))
        if not unlocked:
            shade = pygame.Surface(img.get_size(), pygame.SRCALPHA)
            shade.fill((0, 0, 0, 170))
            surf.blit(shade, (x0, y0))
            blit_text(surf, "LOCKED", 64, (x0 + 240, y0 + 135), (200, 200, 210), anchor="center", outline=3)

        # info panel
        px = 540
        panel(surf, (px, 76, W - px - 24, 290), alpha=200)
        blit_text(surf, track["name"].upper(), 40, (px + 18, 88), UI_ACCENT)
        diff = int(track.get("difficulty", 1))
        blit_text(surf, "Difficulty", 24, (px + 18, 132), UI_DIM)
        for k in range(5):
            c = UI_ACCENT if k < diff else (60, 60, 70)
            pygame.draw.polygon(surf, c, _star(px + 160 + k * 26, 142, 10))
        segs = sum(s["enter"] + s["hold"] + s["leave"] for s in track["sections"]) + 120
        km = segs * SEGMENT_LENGTH * METERS_PER_UNIT / 1000
        rows = [("Length", f"{km:.1f} km"),
                ("Traffic", ["Light", "Light", "Medium", "Medium", "Heavy"][min(4, track["traffic"]["count"] // 9)]),
                ("Police", "Yes" if track.get("police") else "No"),
                ("Best time", fmt_time(save["best_times"].get(track["id"])))]
        for k, (a, b) in enumerate(rows):
            blit_text(surf, a, 24, (px + 18, 160 + k * 28), UI_DIM)
            blit_text(surf, b, 26, (px + 160, 160 + k * 28), WHITE)
        if self.mode == "career":
            mult = 1.0 + 0.5 * (save["level"] - 1)
            prizes = "  ".join(f"${int(p * mult)}" for p in track["prize"])
            blit_text(surf, "Prizes", 24, (px + 18, 276), UI_DIM)
            blit_text(surf, prizes, 26, (px + 160, 276), GREEN)
            q = track["id"] in save["qualified"]
            status = "QUALIFIED" if q else ("NOT QUALIFIED" if unlocked else "LOCKED")
            blit_text(surf, status, 26, (px + 18, 316), GREEN if q else (UI_DIM if unlocked else RED))
        else:
            blit_text(surf, "No prize money in quick races", 22, (px + 18, 290), UI_DIM)

        # bike strip
        bike = data.bike(save["bike_selected"])
        panel(surf, (30, 370, 480, 64), alpha=200)
        blit_text(surf, bike["name"], 28, (46, 380), WHITE)
        garage_hint, hint_color = "G: Garage", UI_DIM
        if self.mode == "career":
            cond = save.condition(bike["id"]) / 100.0
            blit_text(surf, "Condition", 20, (46, 410), UI_DIM)
            bar(surf, (140, 410, 180, 14), cond, health_color(cond))
            if cond < 0.4 and int(self.t * 2) % 2 == 0:
                garage_hint, hint_color = "G: REPAIR!", RED
        blit_text(surf, garage_hint, 22, (496, 412), hint_color, anchor="topright")

        # track tabs
        n = len(self.tracks)
        tw = (W - 48 - (n - 1) * 8) // n
        for i, t in enumerate(self.tracks):
            x = 24 + i * (tw + 8)
            sel = i == self.index
            border = UI_ACCENT if sel else None
            panel(surf, (x, 446, tw, 56), alpha=220 if sel else 150, border=border, radius=8)
            ok = self.unlocked(i)
            c = (UI_ACCENT if sel else WHITE) if ok else (100, 100, 110)
            blit_text(surf, t["name"], 22, (x + tw // 2, 462), c, anchor="center")
            if self.mode == "career":
                mark = "QUALIFIED" if t["id"] in save["qualified"] else ("" if ok else "LOCKED")
                blit_text(surf, mark, 16, (x + tw // 2, 486), GREEN if mark == "QUALIFIED" else (130, 130, 140),
                          anchor="center")
        hint = "Left/Right choose   Enter race   Esc back"
        if self.msg_t > 0 and self.msg:
            blit_text(surf, self.msg, 24, (W // 2, 522), RED, anchor="center")
        else:
            blit_text(surf, hint, 20, (W // 2, 522), UI_DIM, anchor="center")


def _star(cx, cy, r):
    import math
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.45
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return pts
