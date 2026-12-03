"""RaceScene: runs a RaceWorld, renders it, plays audio and shows the HUD."""
import math
import random

import pygame

from core import data
from core.assets import text
from core.scene import Scene
from settings import GREEN, HEIGHT, MAX_SPEED, UI_ACCENT, WIDTH
from ui.hud import HUD, _ordinal
from ui.particles import Particles
from world.camera import Camera
from world.race_world import RaceWorld
from world.renderer import RoadRenderer
from world.track_loader import load_themes, load_track

MUSIC_BY_ORDER = {1: "race1", 2: "race2", 3: "race3", 4: "race1", 5: "race2"}
BLUE = (90, 150, 255)
RED = (240, 70, 60)
TAUNTS_HIT = ("Eat this!", "Outta my way!", "Too slow!", "Ha!", "Move it!", "You're mine!", "Go home!",
              "Nice try!")
TAUNTS_KO = ("Lights out!", "Stay down!", "Bye bye!", "Ha ha ha!")
OUCH = ("Argh!", "Not fair!", "My bike!", "Ouch!", "I'll be back!")
COP_LINES = ("Pull over!", "Stop right there!", "Police! Stop!")
HINT_RACES = 3          # show the controls hint during the countdown of the first few races


class RaceScene(Scene):
    def __init__(self, game, track_id, mode="career", seed=None):
        super().__init__(game)
        self.track_id = track_id
        self.mode = mode
        self.seed = seed
        save = game.save
        self.track = load_track(track_id)
        self.theme = load_themes()[self.track["theme"]]
        lib = game.library(self.theme.get("night", False))
        bike = data.bike(save["bike_selected"])
        career = mode == "career"
        condition = save.condition(bike["id"]) if career else 100.0
        st = save.settings
        self.world = RaceWorld(self.track, lib, bike, level=save["level"], difficulty=st.get("difficulty", "normal"),
                               rubber_band=st.get("rubber_band", True), condition=condition, seed=seed,
                               autopilot=bool(getattr(game.opts, "autopilot", False)))
        self.renderer = RoadRenderer(self.world.road, self.theme, lib, (WIDTH, HEIGHT))
        self.cam = Camera()
        self.cam.follow(self.world.player, self.world.road, 0.0)
        self.hud = HUD()
        self.fx = Particles()
        ground = self.theme.get("grass_light", (120, 110, 80))
        self.dust_colors = [tuple(min(255, int(c * f)) for c in ground[:3]) for f in (0.7, 0.85, 1.0)]
        self.rng = random.Random(77)
        self.bounce = 0.0
        self.done = False
        self.bump_cd = 0.0
        self.speed_lines = [[self.rng.uniform(0, WIDTH), self.rng.uniform(0, HEIGHT), self.rng.uniform(0.5, 1.5)]
                            for _ in range(18)]
        self.taunts = []        # [rider, text, time_left]
        self.taunt_cd = {}
        self.show_hint = save["stats"].get("races", 0) < HINT_RACES
        self.headlight = self._make_headlight() if self.theme.get("night") else None

    @staticmethod
    def _make_headlight():
        w, h = 560, 170
        hl = pygame.Surface((w, h))
        hl.fill((0, 0, 0))
        steps = 14
        for i in range(steps, 0, -1):
            k = i / steps
            c = int(4 + 50 * (1 - k) ** 1.5)
            pygame.draw.ellipse(hl, (c, int(c * 0.95), int(c * 0.72)),
                                (w / 2 - w / 2 * k, h / 2 - h / 2 * k, w * k, h * k))
        return hl

    def _draw_headlight(self, surf):
        p = self.world.player
        if self.headlight is None or p.state != "riding":
            return
        hl = self.headlight
        x = WIDTH / 2 - hl.get_width() / 2 + p.steer * 40
        y = HEIGHT * 0.80 - hl.get_height() / 2
        surf.blit(hl, (int(x), int(y)), special_flags=pygame.BLEND_RGB_ADD)

    def taunt(self, rider, lines, chance=1.0, cooldown=6.0):
        if rider is None or self.rng.random() > chance:
            return
        now = self.world.time
        if self.taunt_cd.get(id(rider), -99) > now:
            return
        self.taunt_cd[id(rider)] = now + cooldown
        self.taunts = [t for t in self.taunts if t[0] is not rider]
        self.taunts.append([rider, self.rng.choice(lines), 1.8])

    # ------------------------------------------------------------------
    def enter(self):
        self.game.audio.music(MUSIC_BY_ORDER.get(self.track.get("order", 1), "race1"))
        self.hud.message(self.track["name"].upper(), UI_ACCENT, 2.2, 56, sub="Finish top 3 to qualify"
                         if self.mode == "career" else "Quick race")

    def exit(self):
        self.game.audio.stop_loops()

    def handle_event(self, e):
        pause = False
        if e.type == pygame.KEYDOWN and self.game.controls.is_action_key("pause", e.key):
            pause = True
        elif e.type == pygame.JOYBUTTONDOWN and e.button == 7:
            pause = True
        elif e.type == pygame.WINDOWFOCUSLOST and self.world.phase in ("countdown", "race"):
            pause = True    # alt-tab / minimise -> auto pause
        if pause and not self.done:
            from scenes.menus import PauseScene
            self.game.audio.stop_loops()
            self.game.scenes.push(PauseScene(self.game, self))

    def restart(self):
        self.game.scenes.replace(RaceScene(self.game, self.track_id, self.mode, self.seed))

    def update(self, dt):
        w = self.world
        p = w.player
        if p.ai is None and not p.finished and w.phase in ("countdown", "race", "fail"):
            p.input = self.game.controls.poll()
        w.update(dt)
        self.cam.follow(p, w.road, dt)
        self.renderer.advance(p.speed * dt, w.road.curve_at(p.z))
        self._events(w.drain_events())
        self.hud.update(dt)
        self.fx.update(dt)
        for t in self.taunts:
            t[2] -= dt
        self.taunts = [t for t in self.taunts if t[2] > 0]
        if self.bump_cd > 0:
            self.bump_cd -= dt
        if p.state == "riding" and abs(p.x) > 1.0 and p.speed > MAX_SPEED * 0.08:
            # dust kicked up by the rear wheel when riding on the verge
            self.fx.burst(WIDTH / 2 + self.rng.uniform(-14, 14), HEIGHT - 12, 2, self.dust_colors,
                          speed=(40, 160), life=(0.3, 0.7), size=(3, 7), gravity=150,
                          angle=-math.pi / 2, spread=2.2)

        audio = self.game.audio
        audio.engine(p.speed / MAX_SPEED, active=(p.state == "riding" and w.phase != "done"),
                     throttle=p.input.accel)
        cop = w.cop
        vol = 0.0
        if cop is not None and cop.state == "riding" and w.phase == "race":
            vol = max(0.0, 1.0 - abs(cop.z - p.z) / 6000.0)
        audio.siren(vol)

        if p.state == "riding" and p.speed > 200:
            self.bounce = self.rng.uniform(-1, 1) * 2.0 * min(1.0, p.speed / MAX_SPEED)
            if abs(p.x) > 1.0:
                self.bounce *= 3
        else:
            self.bounce = 0.0

        if w.phase == "done" and not self.done:
            self.done = True
            audio.stop_loops()
            from scenes.results import ResultsScene
            res = w.results()
            res["ko_bonus"] = w.ko_bonus
            self.game.scenes.replace(ResultsScene(self.game, res, self.track, self.mode))

    def _vol(self, rider):
        if rider is None:
            return 1.0
        d = abs(rider.z - self.world.player.z)
        return max(0.0, 1.0 - d / 3000.0)

    def _events(self, events):
        w = self.world
        p = w.player
        a = self.game.audio
        hud = self.hud
        career = self.mode == "career"
        for kind, kw in events:
            if kind == "count":
                a.play("count")
                hud.message(str(kw["n"]), UI_ACCENT, 0.9, 110)
            elif kind == "go":
                a.play("go")
                hud.message("GO!", GREEN, 1.0, 120)
            elif kind == "hit":
                att, tgt = kw["attacker"], kw["target"]
                vol = max(self._vol(att), self._vol(tgt))
                if vol > 0:
                    a.play({"punch": "punch", "kick": "kick"}.get(kw["kind"], "weapon"), vol)
                sp = self.renderer.screen_pos.get(id(tgt))
                if sp is not None and vol > 0.2:
                    cx, top, wpx, bottom = sp
                    hx = cx - kw["attacker"].attack_side * wpx * 0.12
                    hy = top + (bottom - top) * 0.35
                    n = 14 if kw["kind"] == "weapon" else 9
                    self.fx.burst(hx, hy, n, [(255, 240, 160), (255, 200, 60), (255, 255, 255)],
                                  speed=(120, 340), life=(0.15, 0.4), size=(2, 4), gravity=300)
                    if att is p or tgt is p:
                        self.fx.word(hx, hy - 30, (255, 90, 60) if tgt is p else (255, 220, 60))
                if tgt is p:
                    self.cam.shake(0.7 if kw["kind"] != "punch" else 0.45, 0.25)
                    self.taunt(att, COP_LINES if att.is_police else TAUNTS_HIT, chance=0.35)
                elif att is p:
                    self.cam.shake(0.25, 0.12)
            elif kind == "swing":
                r = kw["rider"]
                if r is p:
                    a.play("swing", 0.6)
            elif kind == "crash":
                r = kw["rider"]
                sp = self.renderer.screen_pos.get(id(r))
                if sp is not None:
                    cx, top, wpx, bottom = sp
                    self.fx.burst(cx, bottom - (bottom - top) * 0.3, 18,
                                  [(255, 200, 80), (200, 200, 210), (90, 90, 96), (255, 255, 255)],
                                  speed=(100, 380), life=(0.3, 0.9), size=(2, 6), gravity=700)
                if r is p:
                    a.play("crash")
                    self.cam.shake(1.0, 0.5)
                    if kw.get("cause") == "ko":
                        hud.message("KNOCKED OUT!", RED, 2.0, 64)
                    else:
                        hud.message("CRASH!", RED, 1.4, 72)
                elif self._vol(r) > 0.05:
                    a.play("crash", self._vol(r) * 0.8)
            elif kind == "crash_car":
                r = kw["rider"]
                if r is p:
                    a.play("car_crash")
                elif self._vol(r) > 0.05:
                    a.play("car_crash", self._vol(r) * 0.7)
            elif kind == "ko":
                t, att = kw["target"], kw["attacker"]
                if t is p and att is not None:
                    self.taunt(att, TAUNTS_KO, cooldown=0)
                elif att is p:
                    self.taunt(t, OUCH, cooldown=0)
                if att is p and not t.is_player:
                    a.play("ko")
                    bonus = kw.get("bonus", 0) if career else 0
                    w.ko_bonus += bonus
                    label = "COP DOWN!" if t.is_police else f"{t.name.upper()} K.O.!"
                    hud.message(label, UI_ACCENT, 2.0, 52, sub=f"+${bonus}" if bonus else None)
            elif kind == "steal":
                att, tgt = kw["attacker"], kw["target"]
                if att is p:
                    a.play("steal")
                    hud.message(f"GOT A {kw['weapon'].upper()}!", UI_ACCENT, 1.6, 44)
                elif tgt is p:
                    hud.message("WEAPON STOLEN!", RED, 1.6, 44)
            elif kind == "honk":
                a.play("honk", 0.5)
            elif kind == "whoosh":
                a.play("whoosh", 0.55)
            elif kind == "bump":
                if self.bump_cd <= 0:
                    a.play("bump", 0.6)
                    self.bump_cd = 0.25
            elif kind == "police":
                hud.message("POLICE!", BLUE, 2.0, 64, sub="Don't get caught when you go down!")
                self.taunt(w.cop, COP_LINES, cooldown=8)
            elif kind == "finish":
                a.play("finish")
                place = kw["place"]
                color = (255, 215, 60) if place == 1 else (UI_ACCENT if place <= 3 else (220, 220, 220))
                hud.message(f"{_ordinal(place).upper()} PLACE!", color, 3.5, 90,
                            sub="QUALIFIED!" if place <= 3 and career else None)
            elif kind == "wrecked":
                a.play("fail")
                hud.message("BIKE WRECKED!", RED, 3.0, 80)
            elif kind == "busted":
                a.play("fail")
                hud.message("BUSTED!", BLUE, 3.0, 96)

    # ------------------------------------------------------------------
    def _draw_speed_lines(self, surf):
        p = self.world.player
        k = (p.speed / MAX_SPEED - 0.62) / 0.38
        if k <= 0 or p.state != "riding":
            return
        W, H = surf.get_size()
        cx, cy = W / 2, H * 0.45
        for line in self.speed_lines:
            x, y, s = line
            dx, dy = x - cx, y - cy
            d = max(1.0, (dx * dx + dy * dy) ** 0.5)
            if d < 230:
                line[0] = cx + dx / d * 240 + self.rng.uniform(-20, 20)
                line[1] = cy + dy / d * 240 + self.rng.uniform(-20, 20)
                continue
            step = 26 * s * k
            nx, ny = x + dx / d * step, y + dy / d * step
            shade = int(150 + 90 * k)
            pygame.draw.line(surf, (shade, shade, shade), (x, y), (nx, ny), 1 if s < 1 else 2)
            line[0], line[1] = nx, ny
            if not (-50 < nx < W + 50 and -50 < ny < H + 50):
                ang = self.rng.uniform(0, 6.283)
                line[0] = cx + math.cos(ang) * self.rng.uniform(240, 420)
                line[1] = cy + math.sin(ang) * self.rng.uniform(150, 260)

    def _draw_taunts(self, surf):
        for rider, label, life in self.taunts:
            sp = self.renderer.screen_pos.get(id(rider))
            if sp is None:
                continue
            cx, top, _, _ = sp
            img = text(label, 22, (20, 20, 24), shadow=False)
            bw, bh = img.get_width() + 18, img.get_height() + 10
            x = int(max(6, min(WIDTH - bw - 6, cx - bw / 2)))
            y = int(max(48, top - 34 - bh))
            pygame.draw.polygon(surf, (255, 255, 255), [(cx - 7, y + bh - 2), (cx + 7, y + bh - 2), (cx, y + bh + 10)])
            pygame.draw.rect(surf, (255, 255, 255), (x, y, bw, bh), border_radius=10)
            pygame.draw.rect(surf, (20, 20, 24), (x, y, bw, bh), 2, border_radius=10)
            surf.blit(img, (x + 9, y + 5))

    def _draw_hint(self, surf):
        lines = "UP accelerate    LEFT/RIGHT steer    Z punch    X kick    ESC pause"
        img = text(lines, 22, (255, 255, 255))
        r = img.get_rect(center=(WIDTH // 2, HEIGHT - 120))
        bg = r.inflate(28, 16)
        box = pygame.Surface(bg.size, pygame.SRCALPHA)
        pygame.draw.rect(box, (10, 12, 20, 200), box.get_rect(), border_radius=10)
        pygame.draw.rect(box, (*UI_ACCENT, 255), box.get_rect(), 2, border_radius=10)
        surf.blit(box, bg)
        surf.blit(img, r)

    def render(self, surf):
        w = self.world
        self.renderer.render(surf, self.cam, w.riders + w.cars, focus=w.player, bounce=self.bounce,
                             post_road=self._draw_headlight if self.headlight is not None else None)
        self._draw_speed_lines(surf)
        self.fx.draw(surf)
        self._draw_taunts(surf)
        if self.show_hint and w.phase == "countdown":
            self._draw_hint(surf)
        show_fps = self.game.save.settings.get("show_fps", False)
        on_top = self.game.scenes.top is self
        self.hud.draw(surf, w, self.renderer, fps=self.game.fps if show_fps else None, messages=on_top)
