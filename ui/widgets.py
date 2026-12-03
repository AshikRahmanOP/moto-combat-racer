"""Reusable UI pieces: translucent panels, bars, a keyboard/gamepad menu list."""
import math

import pygame

from core.assets import blit_text, text
from core.input import menu_action
from settings import UI_ACCENT, UI_DIM, WHITE

_panel_cache = {}


def panel(surf, rect, alpha=150, color=(10, 12, 20), border=None, radius=10):
    rect = pygame.Rect(rect)
    key = (rect.size, alpha, color, border, radius)
    img = _panel_cache.get(key)
    if img is None:
        img = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(img, (*color, alpha), img.get_rect(), border_radius=radius)
        if border:
            pygame.draw.rect(img, border, img.get_rect(), 2, border_radius=radius)
        _panel_cache[key] = img
    surf.blit(img, rect)


def bar(surf, rect, frac, color, back=(40, 40, 48), border=(0, 0, 0)):
    rect = pygame.Rect(rect)
    frac = max(0.0, min(1.0, frac))
    pygame.draw.rect(surf, back, rect, border_radius=3)
    if frac > 0:
        pygame.draw.rect(surf, color, (rect.x, rect.y, max(2, int(rect.w * frac)), rect.h), border_radius=3)
    pygame.draw.rect(surf, border, rect, 2, border_radius=3)


def health_color(frac):
    if frac > 0.6:
        return (90, 210, 90)
    if frac > 0.3:
        return (240, 200, 50)
    return (230, 60, 50)


class MenuItem:
    def __init__(self, label, action=None, value=None, adjust=None, enabled=True, hint=""):
        self.label = label          # str or callable -> str
        self.action = action        # called on select
        self.value = value          # callable -> str shown on the right
        self.adjust = adjust        # called with -1/+1 on left/right
        self.enabled = enabled
        self.hint = hint

    def get_label(self):
        return self.label() if callable(self.label) else self.label


class Menu:
    def __init__(self, items, game=None, width=420, spacing=46, size=34):
        self.items = items
        self.index = 0
        self.game = game
        self.width = width
        self.spacing = spacing
        self.size = size
        self.t = 0.0
        self._skip_disabled(1)

    def _skip_disabled(self, step):
        for _ in range(len(self.items)):
            if self.items[self.index].enabled:
                return
            self.index = (self.index + step) % len(self.items)

    def _sound(self, name):
        if self.game is not None:
            self.game.audio.play(name)

    def handle_event(self, event):
        act = menu_action(event)
        if act is None:
            return None
        item = self.items[self.index]
        if act in ("up", "down"):
            step = -1 if act == "up" else 1
            self.index = (self.index + step) % len(self.items)
            self._skip_disabled(step)
            self._sound("menu_move")
        elif act in ("left", "right") and item.adjust and item.enabled:
            item.adjust(-1 if act == "left" else 1)
            self._sound("menu_move")
        elif act == "select" and item.enabled:
            self._sound("menu_select")
            if item.action:
                item.action()
            elif item.adjust:
                item.adjust(1)
        return act

    def update(self, dt):
        self.t += dt

    def draw(self, surf, center_x, top):
        for i, item in enumerate(self.items):
            y = top + i * self.spacing
            sel = i == self.index
            if sel:
                pulse = 0.5 + 0.5 * math.sin(self.t * 6)
                r = pygame.Rect(0, 0, self.width, self.spacing - 6)
                r.center = (center_x, y)
                panel(surf, r, alpha=int(170 + 50 * pulse), color=(40, 26, 8), border=UI_ACCENT, radius=8)
            color = WHITE if item.enabled else (90, 92, 100)
            if sel and item.enabled:
                color = UI_ACCENT
            label = item.get_label()
            if item.value is not None:
                blit_text(surf, label, self.size, (center_x - self.width // 2 + 22, y), color, anchor="midleft")
                val = item.value()
                arrows = f"<  {val}  >" if (sel and item.adjust) else val
                blit_text(surf, arrows, self.size, (center_x + self.width // 2 - 22, y), color, anchor="midright")
            else:
                blit_text(surf, label, self.size, (center_x, y), color, anchor="center")
        hint = self.items[self.index].hint
        if hint:
            blit_text(surf, hint, 22, (center_x, top + len(self.items) * self.spacing + 6), UI_DIM, anchor="center")


def draw_title(surf, label, y, size=64, color=UI_ACCENT):
    img = text(label, size, color, shadow=False, outline=3, italic=True)
    surf.blit(img, img.get_rect(center=(surf.get_width() // 2, y)))
