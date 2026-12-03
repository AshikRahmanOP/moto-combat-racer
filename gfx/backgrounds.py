"""Procedural parallax backgrounds: sky gradient (+sun/moon/stars), clouds, far mountains,
near layer (hills / trees / city / dunes). All layers are 2x screen width and tile seamlessly."""
import math
import random

import pygame

from gfx.colors import mix, shade, tup


class Layer:
    __slots__ = ("surf", "speed", "yfactor")

    def __init__(self, surf, speed, yfactor):
        self.surf = surf
        self.speed = speed
        self.yfactor = yfactor


def _gradient(W, H, top, bottom, horizon):
    surf = pygame.Surface((W, H))
    for y in range(H):
        t = min(1.0, y / max(1, horizon))
        surf.fill(mix(top, bottom, t), (0, y, W, 1))
    return surf


def _ridge(x, width, terms):
    v = 0.0
    for amp, freq, ph, sharp in terms:
        s = abs(math.sin(math.pi * freq * x / width + ph))
        v += amp * ((1.0 - s) ** sharp if sharp else (0.5 + 0.5 * math.sin(2 * math.pi * freq * x / width + ph)))
    return v


def _silhouette(width, height, base_y, terms, color, step=3):
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    pts = [(x, base_y - _ridge(x, width, terms)) for x in range(0, width + step, step)]
    pygame.draw.polygon(surf, color, pts + [(width, height), (0, height)])
    return surf, pts


def _wrap_blit(surf, img, x, y):
    w = surf.get_width()
    surf.blit(img, (x, y))
    if x + img.get_width() > w:
        surf.blit(img, (x - w, y))
    if x < 0:
        surf.blit(img, (x + w, y))


def build(theme, W, H, seed=7):
    rng = random.Random(seed)
    LW = W * 2
    horizon = int(H * 0.56)
    sky_top, sky_bot = tup(theme["sky_top"]), tup(theme["sky_bottom"])
    sky = _gradient(W, H, sky_top, sky_bot, horizon)

    if theme.get("stars"):
        for _ in range(140):
            x, y = rng.randrange(W), rng.randrange(int(H * 0.45))
            b = rng.randint(150, 255)
            sky.fill((b, b, min(255, b + 20)), (x, y, 1 if rng.random() < 0.8 else 2, 1))
    if theme.get("sun"):
        sx, sy, r = theme["sun"][:3]
        col = tup(theme["sun"][3])
        cx, cy = int(sx * W), int(sy * H)
        glow = pygame.Surface((r * 8, r * 8), pygame.SRCALPHA)
        for i in range(10, 0, -1):
            pygame.draw.circle(glow, (*col, int(10 + 6 * (10 - i))), (r * 4, r * 4), int(r * (1 + i * 0.3)))
        sky.blit(glow, (cx - r * 4, cy - r * 4))
        pygame.draw.circle(sky, shade(col, 1.25), (cx, cy), r)
        if theme.get("moon"):
            pygame.draw.circle(sky, mix(sky_top, sky_bot, sy * H / horizon), (cx + r // 2, cy - r // 3), r)

    layers = []
    # --- clouds -----------------------------------------------------------------
    if theme.get("clouds"):
        cc = tup(theme["clouds"])
        clouds = pygame.Surface((LW, H), pygame.SRCALPHA)
        for _ in range(16):
            cx, cy = rng.randrange(LW), rng.randint(int(H * 0.06), int(H * 0.36))
            puff = pygame.Surface((260, 110), pygame.SRCALPHA)
            for _ in range(7):
                px, py, pr = rng.randint(50, 210), rng.randint(40, 70), rng.randint(22, 42)
                pygame.draw.circle(puff, (*cc, 120), (px, py), pr)
            pygame.draw.ellipse(puff, (*shade(cc, 0.9), 90), (30, 60, 200, 40))
            _wrap_blit(clouds, puff, cx - 130, cy - 55)
        layers.append(Layer(clouds.convert_alpha() if pygame.display.get_surface() else clouds, 0.0005, 0.0012))

    # --- far mountains ---------------------------------------------------------
    far_c = tup(theme["far"])
    terms = [(rng.uniform(60, 90), 3, rng.uniform(0, 3), 1.6),
             (rng.uniform(25, 45), 7, rng.uniform(0, 3), 1.3),
             (rng.uniform(10, 20), 17, rng.uniform(0, 3), 1.0)]
    if theme.get("far_style") == "mesas":
        terms = [(rng.uniform(40, 60), 4, rng.uniform(0, 3), 0), (rng.uniform(10, 20), 11, 0.5, 0)]
    far, pts = _silhouette(LW, H, horizon + 6, terms, far_c)
    if theme.get("far_style") == "mesas":
        # flatten tops -> table mountains
        far = pygame.Surface((LW, H), pygame.SRCALPHA)
        flat = [(x, max(y, horizon - 70) if y < horizon - 40 else y) for x, y in pts]
        pygame.draw.polygon(far, far_c, flat + [(LW, H), (0, H)])
        for k in range(4):
            yy = horizon - 60 + k * 16
            pygame.draw.line(far, shade(far_c, 0.9 if k % 2 else 1.08), (0, yy), (LW, yy), 3)
        # remove lines above silhouette: redraw sky-transparent mask
        mask = pygame.Surface((LW, H), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), flat + [(LW, H), (0, H)])
        far.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    if theme.get("snow"):
        snow_y = horizon - 105
        top = [(x, y) for x, y in pts]
        bottom = [(x, max(y, snow_y + (8 * math.sin(x * 0.05)))) for x, y in pts]
        pygame.draw.polygon(far, (236, 240, 248), top + bottom[::-1])
    shade_poly = [(x, y) for x, y in pts]
    pygame.draw.lines(far, shade(far_c, 1.15), False, shade_poly, 2)
    layers.append(Layer(far, 0.001, 0.0025))

    # --- near layer ---------------------------------------------------------------
    near_c = tup(theme["near"])
    style = theme.get("near_style", "hills")
    near = pygame.Surface((LW, H), pygame.SRCALPHA)
    base = horizon + 22
    if style == "hills" or style == "dunes":
        terms = [(rng.uniform(18, 30), 4, rng.uniform(0, 6), 0), (rng.uniform(8, 14), 9, rng.uniform(0, 6), 0)]
        pts = [(x, base - _ridge(x, LW, terms)) for x in range(0, LW + 4, 4)]
        pygame.draw.polygon(near, near_c, pts + [(LW, H), (0, H)])
        if style == "dunes":
            pygame.draw.lines(near, shade(near_c, 1.2), False, pts, 3)
        else:
            for _ in range(160):  # scattered trees on the hills
                x = rng.randrange(LW)
                y = base - _ridge(x, LW, terms) + rng.randint(2, 18)
                pygame.draw.circle(near, shade(near_c, 0.75), (x, int(y)), rng.randint(3, 6))
    elif style == "trees":
        pygame.draw.rect(near, near_c, (0, base, LW, H - base))
        x = 0
        while x < LW:
            h = rng.randint(18, 58)
            hw = rng.randint(7, 14)
            tri = pygame.Surface((hw * 2 + 2, h + 2), pygame.SRCALPHA)
            pygame.draw.polygon(tri, shade(near_c, rng.uniform(0.85, 1.1)), [(0, h + 1), (hw, 0), (hw * 2, h + 1)])
            _wrap_blit(near, tri, x - hw, base - h + 1)
            x += rng.randint(6, 14)
    elif style == "city":
        pygame.draw.rect(near, near_c, (0, base, LW, H - base))
        x = 0
        while x < LW:
            bw, bh = rng.randint(30, 80), rng.randint(40, 170)
            b = pygame.Surface((bw, bh), pygame.SRCALPHA)
            b.fill(shade(near_c, rng.uniform(0.8, 1.25)))
            for wy in range(6, bh - 6, 9):
                for wx in range(5, bw - 5, 8):
                    if rng.random() < 0.32:
                        b.fill(rng.choice([(255, 210, 120), (255, 180, 90), (180, 220, 255)]), (wx, wy, 3, 4))
            _wrap_blit(near, b, x, base - bh)
            x += bw + rng.randint(0, 10)
    layers.append(Layer(near, 0.0016, 0.005))
    try:
        sky = sky.convert()
        for layer in layers:
            layer.surf = layer.surf.convert_alpha()
    except pygame.error:
        pass
    return sky, layers
