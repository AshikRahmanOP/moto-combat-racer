"""In-race HUD: position, time, progress strip, health/bike bars, speedometer, rival bars,
centre messages, damage vignette, police warning."""
import math

import pygame

from core.assets import blit_text, text
from gfx.sprites import SCHEMES
from settings import KMH_AT_MAX, MAX_SPEED, UI_ACCENT, UI_DIM, WHITE
from ui.widgets import bar, health_color, panel
from world.race_world import fmt_time


def _ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


class Message:
    def __init__(self, label, color=WHITE, duration=1.5, size=72, sub=None):
        self.label = label
        self.color = color
        self.t = duration
        self.duration = duration
        self.size = size
        self.sub = sub


class HUD:
    def __init__(self):
        self.messages = []
        self.vignette = None
        self.t = 0.0

    def message(self, label, color=WHITE, duration=1.5, size=72, sub=None):
        self.messages = [m for m in self.messages if m.size != size]
        self.messages.append(Message(label, color, duration, size, sub))

    def update(self, dt):
        self.t += dt
        for m in self.messages:
            m.t -= dt
        self.messages = [m for m in self.messages if m.t > 0]

    # ------------------------------------------------------------------
    def draw(self, surf, world, renderer, fps=None, messages=True):
        W, H = surf.get_size()
        p = world.player

        if p.flash > 0 or (p.state != "riding" and p.hp <= 0):
            self._vignette(surf, min(1.0, p.flash * 5 + (0.4 if p.state != "riding" else 0)))

        self._rival_bars(surf, world, renderer)

        # position
        panel(surf, (12, 10, 150, 70))
        blit_text(surf, "POS", 22, (24, 18), UI_DIM)
        pos = world.position_of(p)
        blit_text(surf, f"{pos}", 64, (24, 30), UI_ACCENT)
        blit_text(surf, f"/{world.racer_count()}", 32, (24 + text(str(pos), 64).get_width() + 2, 50), WHITE)

        # time
        panel(surf, (W - 172, 10, 160, 70))
        blit_text(surf, "TIME", 22, (W - 160, 18), UI_DIM)
        blit_text(surf, fmt_time(world.time), 40, (W - 160, 40), WHITE)

        self._progress(surf, world, W)

        # bars
        panel(surf, (12, H - 92, 250, 80))
        blit_text(surf, "RIDER", 22, (24, H - 84), UI_DIM)
        hp = p.hp / p.max_hp
        bar(surf, (90, H - 84, 160, 16), hp, health_color(hp))
        blit_text(surf, "BIKE", 22, (24, H - 58), UI_DIM)
        cond = world.condition / 100.0
        bar(surf, (90, H - 58, 160, 16), cond, health_color(cond))
        if p.weapon:
            blit_text(surf, f"WEAPON: {p.weapon.upper()}", 20, (24, H - 34), UI_ACCENT)
        else:
            blit_text(surf, "Z punch   X kick", 20, (24, H - 34), UI_DIM)

        self._speedo(surf, p, W, H)

        # police warning
        cop = world.cop
        if cop is not None and cop.state == "riding" and abs(cop.z - p.z) < 4000:
            if int(self.t * 4) % 2 == 0:
                blit_text(surf, "POLICE!", 34, (W // 2, 58), (90, 150, 255), anchor="center", outline=2)
            else:
                blit_text(surf, "POLICE!", 34, (W // 2, 58), (255, 70, 70), anchor="center", outline=2)

        # centre messages, stacked top-down by their real heights
        y = int(H * 0.2)
        for m in (self.messages if messages else ()):
            k = min(1.0, m.t / 0.25)
            img = text(m.label, m.size, m.color, shadow=False, outline=3, italic=True)
            if k < 1.0:
                img = img.copy()
                img.set_alpha(int(255 * k))
            rect = img.get_rect(midtop=(W // 2, y))
            surf.blit(img, rect)
            y = rect.bottom + 2
            if m.sub:
                r2 = blit_text(surf, m.sub, 28, (W // 2, y), WHITE, anchor="midtop", outline=2)
                y = r2.bottom + 2
            y += 6

        if fps is not None:
            blit_text(surf, f"{fps:.0f} FPS", 18, (W - 12, H - 18), UI_DIM, anchor="midright")

    def _vignette(self, surf, strength):
        W, H = surf.get_size()
        if self.vignette is None:
            v = pygame.Surface((W, H), pygame.SRCALPHA)
            for i in range(24):
                a = int(150 * (1 - i / 24) ** 2)
                pygame.draw.rect(v, (220, 0, 0, a), (i * 3, i * 3, W - i * 6, H - i * 6), 3)
            self.vignette = v
        self.vignette.set_alpha(int(255 * strength))
        surf.blit(self.vignette, (0, 0))

    def _progress(self, surf, world, W):
        x0, x1, y = 190, W - 200, 26
        panel(surf, (x0 - 14, 10, x1 - x0 + 28, 34))
        pygame.draw.line(surf, (120, 120, 130), (x0, y), (x1, y), 3)
        pygame.draw.rect(surf, WHITE, (x1 - 2, y - 9, 4, 18))
        for r in world.riders:
            if r.is_player:
                continue
            fx = x0 + (x1 - x0) * world.progress(r)
            if r.is_police:
                c = (80, 140, 255) if int(self.t * 4) % 2 else (255, 60, 60)
            elif r.knocked_out:
                c = (90, 90, 90)
            else:
                sc = r.scheme if isinstance(r.scheme, int) else 0
                c = SCHEMES[sc % len(SCHEMES)]["jacket"]
            pygame.draw.circle(surf, (0, 0, 0), (int(fx), y), 6)
            pygame.draw.circle(surf, c, (int(fx), y), 5)
        p = world.player
        fx = x0 + (x1 - x0) * world.progress(p)
        pygame.draw.polygon(surf, (0, 0, 0), [(fx - 8, y - 12), (fx + 8, y - 12), (fx, y + 2)])
        pygame.draw.polygon(surf, UI_ACCENT, [(fx - 6, y - 11), (fx + 6, y - 11), (fx, y)])

    def _speedo(self, surf, p, W, H):
        cx, cy, rad = W - 82, H - 70, 58
        panel(surf, (cx - 72, cy - 66, 144, 128), radius=14)
        start, end = math.radians(220), math.radians(-40)
        frac = min(1.0, p.speed / MAX_SPEED)
        pts = []
        for i in range(31):
            a = start + (end - start) * i / 30
            pts.append((cx + math.cos(a) * rad, cy - math.sin(a) * rad))
        pygame.draw.lines(surf, (70, 70, 80), False, pts, 8)
        n = int(30 * frac)
        if n >= 1:
            col = UI_ACCENT if frac < 0.8 else (255, 80, 40)
            pygame.draw.lines(surf, col, False, pts[:n + 1], 8)
        a = start + (end - start) * frac
        pygame.draw.line(surf, WHITE, (cx, cy), (cx + math.cos(a) * (rad - 12), cy - math.sin(a) * (rad - 12)), 3)
        pygame.draw.circle(surf, WHITE, (cx, cy), 5)
        kmh = int(p.speed / MAX_SPEED * KMH_AT_MAX)
        blit_text(surf, f"{kmh}", 34, (cx, cy + 26), WHITE, anchor="center")
        blit_text(surf, "km/h", 16, (cx, cy + 46), UI_DIM, anchor="center")

    def _rival_bars(self, surf, world, renderer):
        p = world.player
        if world.phase == "countdown":
            return
        near = [r for r in world.riders if not r.is_player and r.state == "riding" and abs(r.z - p.z) < 1000]
        near.sort(key=lambda r: abs(r.z - p.z) + abs(r.x - p.x) * 400)
        for r in near[:3]:
            sp = renderer.screen_pos.get(id(r))
            if sp is None:
                continue
            cx, top, w, _ = sp
            if w < 40:
                continue
            bw = max(40, min(110, int(w * 0.5)))
            frac = r.hp / r.max_hp
            y = int(top) - 12
            bar(surf, (int(cx - bw / 2), y, bw, 8), frac, health_color(frac))
            label = r.name if not r.weapon else f"{r.name} [{r.weapon}]"
            blit_text(surf, label, 18, (cx, y - 9), WHITE, anchor="center")
