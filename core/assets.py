"""Paths, fonts and cached text rendering. Works in dev and inside a PyInstaller bundle."""
import os
import sys
from collections import OrderedDict

import pygame

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_path(rel):
    """Absolute path to a bundled read-only resource (assets/, data/)."""
    base = getattr(sys, "_MEIPASS", PROJECT_ROOT)
    return os.path.join(base, rel)


def user_dir():
    """Writable per-user folder for saves, caches and logs."""
    override = os.environ.get("THROTTLE_BRAWL_HOME")
    if override:
        path = override
    elif os.environ.get("APPDATA"):
        path = os.path.join(os.environ["APPDATA"], "ThrottleBrawl")
    else:
        path = os.path.join(os.path.expanduser("~"), ".throttlebrawl")
    os.makedirs(path, exist_ok=True)
    return path


def cache_dir():
    path = os.path.join(user_dir(), "cache")
    os.makedirs(path, exist_ok=True)
    return path


# --- fonts & text ----------------------------------------------------------
_fonts = {}
_text_cache = OrderedDict()
_TEXT_CACHE_MAX = 600


def font(size, bold=True, italic=False):
    key = (size, bold, italic)
    f = _fonts.get(key)
    if f is None:
        f = pygame.font.Font(None, size)  # bundled default font -> identical on every PC
        f.set_bold(bold)
        f.set_italic(italic)
        _fonts[key] = f
    return f


def text(s, size, color=(255, 255, 255), shadow=True, bold=True, italic=False, outline=0):
    """Render (and cache) a text surface, optionally with drop shadow or outline."""
    key = (s, size, color, shadow, bold, italic, outline)
    surf = _text_cache.get(key)
    if surf is not None:
        _text_cache.move_to_end(key)
        return surf
    f = font(size, bold, italic)
    main = f.render(str(s), True, color)
    if outline:
        o = outline
        dark = f.render(str(s), True, (0, 0, 0))
        surf = pygame.Surface((main.get_width() + 2 * o, main.get_height() + 2 * o), pygame.SRCALPHA)
        for dx in (-o, 0, o):
            for dy in (-o, 0, o):
                if dx or dy:
                    surf.blit(dark, (o + dx, o + dy))
        surf.blit(main, (o, o))
    elif shadow:
        off = max(1, size // 16)
        dark = f.render(str(s), True, (0, 0, 0))
        dark.set_alpha(170)
        surf = pygame.Surface((main.get_width() + off, main.get_height() + off), pygame.SRCALPHA)
        surf.blit(dark, (off, off))
        surf.blit(main, (0, 0))
    else:
        surf = main
    _text_cache[key] = surf
    if len(_text_cache) > _TEXT_CACHE_MAX:
        _text_cache.popitem(last=False)
    return surf


def blit_text(surface, s, size, pos, color=(255, 255, 255), anchor="topleft", **kw):
    img = text(s, size, color, **kw)
    rect = img.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    surface.blit(img, rect)
    return rect
