"""Procedural sprite library: riders (rear view, many poses), cars (rear + front), scenery.

Every image is drawn with pygame.draw at start-up (or lazily) — no external art files needed.
A Sprite knows its width in *world units*; the renderer scales it by perspective.
"""
import math
import random
from collections import OrderedDict

import pygame

from core.assets import font
from gfx.colors import mix, shade

# ---------------------------------------------------------------------------
# Sprite + scaled-surface cache
# ---------------------------------------------------------------------------
_SCALE_CACHE = OrderedDict()
_SCALE_CACHE_MAX = 3000
_CACHE_PIXEL_BUDGET = 24_000_000     # ~96 MB of 32-bit pixels
_CACHE_MAX_W = 520                   # bigger sprites only exist for a few frames: don't cache them
_cache_pixels = [0]
_uid = [0]


class Sprite:
    __slots__ = ("name", "surf", "w", "h", "world_w", "solid", "hit", "centered", "mips", "uid", "smooth_up")

    def __init__(self, name, surf, world_w, solid=False, hit=0.35, centered=False, smooth_up=False):
        self.smooth_up = smooth_up   # smoothscale when enlarging (riders/cars close to the camera)
        try:
            surf = surf.convert_alpha()
        except pygame.error:
            pass  # no display yet (tests) -> keep raw surface
        self.name = name
        self.surf = surf
        self.w, self.h = surf.get_size()
        self.world_w = world_w
        self.solid = solid
        self.hit = hit              # fraction of sprite width that is solid
        self.centered = centered    # scenery anchored at centre instead of road-side edge
        mips = [surf]
        s = surf
        while s.get_width() >= 32 and s.get_height() >= 32:
            s = pygame.transform.smoothscale(s, (s.get_width() // 2, s.get_height() // 2))
            mips.append(s)
        self.mips = mips
        _uid[0] += 1
        self.uid = _uid[0]

    @property
    def world_h(self):
        return self.world_w * self.h / self.w

    def scaled(self, dest_w):
        """Surface scaled to ~dest_w px wide (quantised + cached, picks nearest mip)."""
        if dest_w < 1:
            return None
        if dest_w < 48:
            q = int(dest_w)
        elif dest_w < 160:
            q = int(dest_w) // 2 * 2
        elif dest_w < 400:
            q = int(dest_w) // 4 * 4
        else:
            q = int(dest_w) // 8 * 8
        key = (self.uid, q)
        img = _SCALE_CACHE.get(key)
        if img is not None:
            _SCALE_CACHE.move_to_end(key)
            return img
        qh = max(1, int(q * self.h / self.w + 0.5))
        src = self.mips[0]
        for m in self.mips:
            if m.get_width() >= q:
                src = m
            else:
                break
        if src.get_size() == (q, qh):
            img = src
        elif self.smooth_up and q > self.w:
            img = pygame.transform.smoothscale(src, (q, qh))
        else:
            img = pygame.transform.scale(src, (q, qh))
        if q > _CACHE_MAX_W:
            return img
        _SCALE_CACHE[key] = img
        _cache_pixels[0] += q * qh
        while len(_SCALE_CACHE) > _SCALE_CACHE_MAX or _cache_pixels[0] > _CACHE_PIXEL_BUDGET:
            _, old = _SCALE_CACHE.popitem(last=False)
            ow, oh = old.get_size()
            _cache_pixels[0] -= ow * oh
        return img


def clear_scale_cache():
    _SCALE_CACHE.clear()
    _cache_pixels[0] = 0


_FLASH = {}


def flashed(spr):
    """Brightened copy of a sprite, used for the hit-flash effect (cached)."""
    f = _FLASH.get(spr.uid)
    if f is None:
        surf = spr.surf.copy()
        surf.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGB_ADD)
        f = Sprite(spr.name + "_flash", surf, spr.world_w, smooth_up=spr.smooth_up)
        _FLASH[spr.uid] = f
    return f


def player_scheme(bike_color):
    """Rider colours for the player: fixed outfit, bike painted in the owned bike's colour."""
    base = SCHEMES[0]
    return (base["jacket"], base["accent"], base["helmet"], tuple(bike_color), base["pants"])


# ---------------------------------------------------------------------------
# drawing helpers
# ---------------------------------------------------------------------------
def _limb(s, color, a, b, width):
    pygame.draw.line(s, color, a, b, width)
    r = max(1, width // 2)
    pygame.draw.circle(s, color, (int(a[0]), int(a[1])), r)
    pygame.draw.circle(s, color, (int(b[0]), int(b[1])), r)


def _rot_poly(center, w, h, angle_deg):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((center[0] + dx * ca - dy * sa, center[1] + dx * sa + dy * ca))
    return pts


def _glow(s, color, center, radius, alpha=110, rings=4):
    for i in range(rings, 0, -1):
        r = int(radius * i / rings)
        a = int(alpha * (1 - (i - 1) / rings) * 0.6)
        g = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(g, (*color[:3], a), (r + 1, r + 1), r)
        s.blit(g, (center[0] - r - 1, center[1] - r - 1))


def _masked_circle(radius, color, stripe=None, stripe_w=8):
    d = radius * 2 + 2
    surf = pygame.Surface((d, d), pygame.SRCALPHA)
    surf.fill((*color, 255))
    if stripe:
        pygame.draw.rect(surf, stripe, (d // 2 - stripe_w // 2, 0, stripe_w, d))
        pygame.draw.rect(surf, shade(stripe, 0.7), (d // 2 - stripe_w // 2 - 3, 0, 3, d))
        pygame.draw.rect(surf, shade(stripe, 0.7), (d // 2 + stripe_w // 2, 0, 3, d))
    # lower half slightly darker (curvature)
    dark = pygame.Surface((d, d // 2), pygame.SRCALPHA)
    dark.fill((0, 0, 0, 45))
    surf.blit(dark, (0, d // 2))
    mask = pygame.Surface((d, d), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (d // 2, d // 2), radius)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pygame.draw.ellipse(surf, (255, 255, 255, 110), (d * 0.22, d * 0.14, d * 0.32, d * 0.2))
    return surf


# ---------------------------------------------------------------------------
# riders
# ---------------------------------------------------------------------------
RIDER_CANVAS = (224, 200)
RIDER_BODY_PX = 128
RIDER_WORLD_W = 300 * RIDER_CANVAS[0] / RIDER_BODY_PX     # 525 world units for the canvas

SCHEMES = [
    # 0 player
    dict(jacket=(24, 24, 30), accent=(255, 150, 20), helmet=(255, 140, 0), bike=(255, 120, 0), pants=(36, 38, 48)),
    dict(jacket=(190, 30, 36), accent=(250, 250, 250), helmet=(210, 30, 40), bike=(170, 20, 28), pants=(40, 34, 40)),
    dict(jacket=(30, 80, 190), accent=(255, 220, 40), helmet=(40, 100, 220), bike=(28, 70, 170), pants=(30, 34, 60)),
    dict(jacket=(30, 140, 70), accent=(240, 240, 240), helmet=(40, 170, 80), bike=(25, 120, 60), pants=(34, 44, 36)),
    dict(jacket=(120, 40, 150), accent=(255, 120, 200), helmet=(140, 50, 180), bike=(100, 30, 130), pants=(40, 30, 50)),
    dict(jacket=(230, 210, 40), accent=(30, 30, 30), helmet=(250, 230, 50), bike=(220, 190, 20), pants=(50, 50, 40)),
    dict(jacket=(235, 235, 240), accent=(220, 30, 30), helmet=(245, 245, 250), bike=(225, 225, 232), pants=(60, 60, 70)),
    dict(jacket=(20, 160, 170), accent=(20, 20, 20), helmet=(30, 190, 200), bike=(20, 140, 150), pants=(30, 40, 46)),
    dict(jacket=(110, 70, 40), accent=(240, 190, 90), helmet=(60, 60, 64), bike=(90, 90, 96), pants=(50, 40, 32)),
    dict(jacket=(240, 90, 150), accent=(255, 255, 255), helmet=(250, 110, 170), bike=(220, 70, 130), pants=(50, 36, 50)),
]
POLICE_SCHEME = dict(jacket=(26, 44, 108), accent=(250, 250, 250), helmet=(245, 245, 250), bike=(236, 236, 242),
                     pants=(24, 30, 62))
POSES = ("straight", "lean_l", "lean_r", "punch_l", "punch_r", "kick_l", "kick_r",
         "weapon_l", "weapon_r", "crash_a", "crash_b")
WEAPONS = ("pipe", "chain", "bat")
LEAN_DEG = 11


def _draw_weapon(s, kind, a, b):
    if kind == "pipe":
        pygame.draw.line(s, (120, 124, 132), a, b, 8)
        pygame.draw.line(s, (205, 210, 220), (a[0] + 1, a[1] - 2), (b[0] + 1, b[1] - 2), 2)
    elif kind == "bat":
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        nx, ny = -math.sin(ang), math.cos(ang)
        pts = [(a[0] + nx * 3, a[1] + ny * 3), (b[0] + nx * 6, b[1] + ny * 6),
               (b[0] - nx * 6, b[1] - ny * 6), (a[0] - nx * 3, a[1] - ny * 3)]
        pygame.draw.polygon(s, (160, 108, 56), pts)
        pygame.draw.polygon(s, (110, 70, 34), pts, 2)
    else:  # chain
        steps = 9
        for i in range(steps + 1):
            t = i / steps
            x = a[0] + (b[0] - a[0]) * t
            y = a[1] + (b[1] - a[1]) * t + math.sin(t * math.pi) * 10
            pygame.draw.circle(s, (70, 70, 78), (int(x), int(y)), 5)
            pygame.draw.circle(s, (185, 185, 195), (int(x), int(y)), 3)


def _draw_rider(sc, pose, weapon=None, siren=0, number=None):
    W, H = RIDER_CANVAS
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    cx = W // 2

    def P(x, y):
        return (cx + x, H - y)

    jacket, accent, helmet, bike, pants = sc["jacket"], sc["accent"], sc["helmet"], sc["bike"], sc["pants"]
    glove = (28, 28, 32)
    pygame.draw.ellipse(s, (0, 0, 0, 85), (cx - 50, H - 16, 100, 16))

    if pose.startswith("crash"):
        _draw_crash(s, sc, pose, P)
        return s

    side = -1 if pose.endswith("_l") else (1 if pose.endswith("_r") else 0)
    action = pose.split("_")[0]

    # --- bike (rear) ---
    pygame.draw.rect(s, (24, 24, 28), (cx - 15, H - 66, 30, 62), border_radius=11)
    for y in range(H - 60, H - 8, 7):
        pygame.draw.line(s, (48, 48, 54), (cx - 10, y), (cx + 10, y), 2)
    pygame.draw.rect(s, (176, 176, 186), (cx + 16, H - 64, 14, 36), border_radius=6)
    pygame.draw.line(s, (225, 225, 232), (cx + 19, H - 60), (cx + 19, H - 38), 2)
    pygame.draw.circle(s, (70, 70, 76), (cx + 23, H - 34), 6)
    pygame.draw.circle(s, (16, 16, 16), (cx + 23, H - 34), 3)
    pygame.draw.polygon(s, shade(bike, 0.85), [P(-34, 84), P(-47, 96), P(-45, 113), P(-30, 106)])
    pygame.draw.polygon(s, shade(bike, 0.85), [P(34, 84), P(47, 96), P(45, 113), P(30, 106)])
    pygame.draw.polygon(s, shade(bike, 0.55), [P(-17, 62), P(17, 62), P(13, 80), P(-13, 80)])
    pygame.draw.rect(s, (236, 232, 214), (cx - 13, H - 81, 26, 13))
    pygame.draw.rect(s, (50, 50, 50), (cx - 13, H - 81, 26, 13), 1)
    pygame.draw.line(s, (90, 90, 90), (cx - 8, H - 75), (cx + 8, H - 75), 2)
    pygame.draw.polygon(s, bike, [P(-34, 84), P(34, 84), P(26, 107), P(-26, 107)])
    pygame.draw.line(s, shade(bike, 1.35), P(-25, 106), P(25, 106), 3)
    pygame.draw.rect(s, (235, 30, 35), (cx - 13, H - 96, 26, 8), border_radius=3)
    pygame.draw.rect(s, (255, 130, 120), (cx - 9, H - 94, 18, 3))
    if siren:
        blue_on = siren == 1
        pygame.draw.line(s, (60, 60, 66), P(-28, 104), P(-28, 116), 3)
        pygame.draw.line(s, (60, 60, 66), P(28, 104), P(28, 116), 3)
        pygame.draw.rect(s, (60, 120, 255) if blue_on else (20, 40, 110), (cx - 34, H - 124, 12, 9), border_radius=2)
        pygame.draw.rect(s, (255, 50, 50) if not blue_on else (110, 20, 20), (cx + 22, H - 124, 12, 9), border_radius=2)
        if blue_on:
            _glow(s, (80, 140, 255), P(-28, 120), 22, 160)
        else:
            _glow(s, (255, 70, 70), P(28, 120), 22, 160)

    # handlebar + mirrors (behind the rider)
    pygame.draw.line(s, (34, 34, 40), P(-57, 122), P(57, 122), 5)
    for d in (-1, 1):
        if action == "punch" and d == side:
            continue
        pygame.draw.line(s, (50, 50, 56), P(d * 50, 124), P(d * 60, 142), 3)
        mx, my = P(d * 66, 150)
        pygame.draw.ellipse(s, (64, 68, 78), (mx - 9, my - 5, 18, 11))
        pygame.draw.ellipse(s, (150, 170, 192), (mx - 6, my - 3, 12, 6))

    # legs
    for d in (-1, 1):
        if action == "kick" and d == side:
            hip, knee, foot = P(d * 18, 108), P(d * 60, 106), P(d * 102, 100)
            _limb(s, pants, hip, knee, 18)
            _limb(s, pants, knee, foot, 15)
            pygame.draw.rect(s, (24, 24, 26), (foot[0] - 12 + d * 4, foot[1] - 9, 24, 18), border_radius=5)
            for k in range(3):  # motion streaks
                yy = foot[1] - 10 + k * 10
                pygame.draw.line(s, (255, 255, 255, 120), (foot[0] - d * 30, yy), (foot[0] - d * 52, yy), 2)
        else:
            hip, knee, foot = P(d * 18, 108), P(d * 42, 98), P(d * 36, 72)
            _limb(s, pants, hip, knee, 18)
            _limb(s, pants, knee, foot, 15)
            pygame.draw.rect(s, (24, 24, 26), (foot[0] - 9, foot[1] - 7, 18, 15), border_radius=4)

    # torso
    pygame.draw.rect(s, jacket, (cx - 34, H - 153, 68, 53), border_radius=16)
    pygame.draw.rect(s, shade(jacket, 0.72), (cx - 33, H - 114, 66, 12), border_radius=6)
    pygame.draw.rect(s, accent, (cx - 24, H - 150, 7, 38))
    pygame.draw.rect(s, accent, (cx + 17, H - 150, 7, 38))
    if number is not None:
        label = str(number)
        img = font(30 if len(label) < 3 else 17, True).render(label, True, accent)
        s.blit(img, img.get_rect(center=P(0, 128)))
    pygame.draw.rect(s, shade(jacket, 0.65), (cx - 10, H - 162, 20, 12), border_radius=4)
    for d in (-1, 1):
        pygame.draw.circle(s, jacket, P(d * 27, 140), 14)

    # arms
    for d in (-1, 1):
        sh = P(d * 30, 141)
        if action == "punch" and d == side:
            elbow, fist = P(d * 70, 147), P(d * 102, 147)
            _limb(s, jacket, sh, elbow, 14)
            _limb(s, jacket, elbow, fist, 13)
            pygame.draw.circle(s, glove, fist, 11)
            pygame.draw.circle(s, (70, 70, 76), (fist[0] - 3, fist[1] - 4), 4)
            for k in range(3):
                yy = fist[1] - 9 + k * 9
                pygame.draw.line(s, (255, 255, 255, 130), (fist[0] - d * 26, yy), (fist[0] - d * 50, yy), 2)
        elif action == "weapon" and d == side:
            hand = P(d * 74, 162)
            _limb(s, jacket, sh, P(d * 52, 156), 14)
            _limb(s, jacket, P(d * 52, 156), hand, 13)
            _draw_weapon(s, weapon or "pipe", hand, P(d * 110, 116))
            pygame.draw.circle(s, glove, hand, 8)
        else:
            elbow, grip = P(d * 48, 131), P(d * 55, 122)
            _limb(s, jacket, sh, elbow, 13)
            _limb(s, jacket, elbow, grip, 12)
            pygame.draw.circle(s, glove, grip, 7)
            if weapon and d == 1 and action != "weapon":
                _draw_weapon(s, weapon, grip, P(70, 170))
                pygame.draw.circle(s, glove, grip, 7)

    # helmet
    hel = _masked_circle(22, helmet, stripe=accent, stripe_w=8)
    s.blit(hel, hel.get_rect(center=P(0, 170)))
    return s


def _draw_crash(s, sc, pose, P):
    bike = sc["bike"]
    # bike on its side
    for wx in (-54, 54):
        pygame.draw.circle(s, (24, 24, 28), P(wx, 20), 18)
        pygame.draw.circle(s, (130, 130, 138), P(wx, 20), 8)
    pygame.draw.polygon(s, bike, [P(-42, 22), P(42, 22), P(32, 46), P(-24, 48)])
    pygame.draw.polygon(s, shade(bike, 0.6), [P(-24, 48), P(8, 48), P(4, 56), P(-20, 56)])
    pygame.draw.line(s, (40, 40, 44), P(30, 46), P(52, 64), 4)
    rng = random.Random(7 if pose == "crash_a" else 11)
    for _ in range(6):  # debris / sparks
        x, y = P(rng.randint(-80, 80), rng.randint(10, 60))
        pygame.draw.circle(s, (255, rng.randint(150, 230), 60), (x, y), rng.randint(2, 4))
    if pose == "crash_a":
        body_c, ang, head = P(-12, 92), 55, P(-46, 110)
        limbs = [((-12, 92), (24, 124)), ((-12, 92), (-50, 70)), ((-4, 80), (30, 64)), ((-20, 104), (-58, 140))]
    else:
        body_c, ang, head = P(26, 40), 100, P(64, 44)
        limbs = [((26, 40), (-6, 64)), ((26, 40), (56, 74)), ((18, 30), (-12, 20)), ((34, 50), (70, 18))]
    for a, b in limbs:
        _limb(s, sc["pants"] if a[1] < 90 else sc["jacket"], P(*a), P(*b), 12)
    pygame.draw.polygon(s, sc["jacket"], _rot_poly(body_c, 64, 40, ang))
    hel = _masked_circle(19, sc["helmet"], stripe=sc["accent"], stripe_w=7)
    s.blit(hel, hel.get_rect(center=head))


def _lean(surf, angle):
    W, H = surf.get_size()
    canvas = pygame.Surface((W, H), pygame.SRCALPHA)
    pivot = pygame.math.Vector2(W / 2, H - 6)
    rotated = pygame.transform.rotozoom(surf, angle, 1.0)
    offset = pygame.math.Vector2(W / 2, H / 2) - pivot
    center = pivot + offset.rotate(-angle)
    canvas.blit(rotated, rotated.get_rect(center=(round(center.x), round(center.y))))
    return canvas


# ---------------------------------------------------------------------------
# cars
# ---------------------------------------------------------------------------
CAR_KINDS = {
    "sedan": dict(size=(200, 128), world_w=680, length=380),
    "compact": dict(size=(184, 124), world_w=620, length=330),
    "van": dict(size=(206, 190), world_w=720, length=470),
    "pickup": dict(size=(210, 140), world_w=710, length=440),
    "truck": dict(size=(236, 262), world_w=830, length=780),
}
CAR_COLORS = [(200, 40, 40), (40, 90, 200), (232, 232, 236), (34, 34, 40), (240, 200, 40), (60, 160, 80),
              (160, 162, 170), (120, 40, 140), (230, 120, 30), (30, 140, 150)]
GLASS = (44, 60, 82)


def _car_wheels(s, W, H, wide=False):
    ww = 34 if wide else 30
    pygame.draw.rect(s, (20, 20, 22), (12, H - 36, ww, 32), border_radius=6)
    pygame.draw.rect(s, (20, 20, 22), (W - 12 - ww, H - 36, ww, 32), border_radius=6)


def _draw_car(kind, color, front):
    W, H = CAR_KINDS[kind]["size"]
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (0, 0, 0, 90), (4, H - 16, W - 8, 16))
    dark = shade(color, 0.72)
    light = shade(color, 1.3)

    if kind == "truck":
        _car_wheels(s, W, H, True)
        if front:
            pygame.draw.rect(s, color, (10, 40, W - 20, H - 78), border_radius=14)
            pygame.draw.rect(s, GLASS, (24, 54, W - 48, 70), border_radius=8)
            pygame.draw.polygon(s, (90, 120, 150), [(34, 58), (70, 58), (44, 118), (28, 118)])
            pygame.draw.circle(s, (30, 30, 34), (W // 2 - 40, 104), 12)  # driver
            pygame.draw.rect(s, (36, 36, 40), (W // 2 - 56, 140, 112, 60), border_radius=6)
            for y in range(146, 196, 9):
                pygame.draw.line(s, (80, 80, 88), (W // 2 - 50, y), (W // 2 + 50, y), 3)
            for x in (18, W - 58):
                pygame.draw.rect(s, (250, 246, 220), (x, 168, 40, 22), border_radius=5)
                _glow(s, (255, 240, 200), (x + 20, 179), 30, 120)
            pygame.draw.rect(s, (60, 60, 66), (6, H - 50, W - 12, 16), border_radius=4)
            pygame.draw.rect(s, light, (10, 40, W - 20, 8), border_radius=4)
        else:
            body = shade(color, 1.55)
            pygame.draw.rect(s, body, (8, 4, W - 16, H - 52), border_radius=6)
            pygame.draw.rect(s, shade(body, 0.8), (8, 4, W - 16, H - 52), 3, border_radius=6)
            pygame.draw.line(s, shade(body, 0.7), (W // 2, 10), (W // 2, H - 54), 3)
            for x in (W // 2 - 16, W // 2 + 12):
                pygame.draw.rect(s, (90, 90, 96), (x, 60, 5, 110))
            pygame.draw.rect(s, color, (8, 24, W - 16, 22))
            pygame.draw.rect(s, (40, 40, 44), (4, H - 50, W - 8, 16), border_radius=3)
            for x in (10, W - 40):
                pygame.draw.rect(s, (220, 30, 36), (x, H - 74, 30, 14), border_radius=3)
            pygame.draw.rect(s, (230, 228, 210), (W // 2 - 22, H - 72, 44, 14))
            pygame.draw.rect(s, (16, 16, 16), (16, H - 38, 22, 28))
            pygame.draw.rect(s, (16, 16, 16), (W - 38, H - 38, 22, 28))
        return s

    if kind == "van":
        _car_wheels(s, W, H)
        pygame.draw.rect(s, color, (8, 10, W - 16, H - 40), border_radius=20)
        pygame.draw.rect(s, light, (14, 12, W - 28, 6), border_radius=3)
        if front:
            pygame.draw.rect(s, GLASS, (22, 26, W - 44, 64), border_radius=10)
            pygame.draw.polygon(s, (100, 130, 160), [(30, 30), (64, 30), (40, 86), (26, 86)])
            pygame.draw.circle(s, (30, 30, 34), (W // 2 - 34, 66), 12)
            pygame.draw.rect(s, (36, 36, 40), (W // 2 - 40, 118, 80, 22), border_radius=5)
            for x in (16, W - 58):
                pygame.draw.rect(s, (250, 246, 220), (x, 116, 42, 18), border_radius=5)
                _glow(s, (255, 240, 200), (x + 21, 125), 26, 120)
        else:
            pygame.draw.rect(s, GLASS, (22, 26, W // 2 - 30, 52), border_radius=6)
            pygame.draw.rect(s, GLASS, (W // 2 + 8, 26, W // 2 - 30, 52), border_radius=6)
            pygame.draw.line(s, dark, (W // 2, 20), (W // 2, H - 40), 3)
            for x in (12, W - 28):
                pygame.draw.rect(s, (215, 28, 34), (x, 86, 16, 50), border_radius=4)
            pygame.draw.rect(s, (230, 228, 210), (W // 2 - 22, H - 66, 44, 15))
        pygame.draw.rect(s, (38, 38, 42), (4, H - 40, W - 8, 14), border_radius=6)
        return s

    # sedan / compact / pickup share a low body
    _car_wheels(s, W, H)
    pygame.draw.rect(s, color, (6, H - 88, W - 12, 64), border_radius=14)
    pygame.draw.rect(s, dark, (6, H - 88, 10, 64), border_radius=6)
    pygame.draw.rect(s, dark, (W - 16, H - 88, 10, 64), border_radius=6)
    if kind == "pickup" and not front:
        pygame.draw.rect(s, shade(color, 0.9), (34, H - 136, W - 68, 50), border_radius=10)
        pygame.draw.rect(s, GLASS, (46, H - 128, W - 92, 32), border_radius=6)
        pygame.draw.line(s, dark, (14, H - 76), (W - 14, H - 76), 3)
        pygame.draw.line(s, dark, (14, H - 52), (W - 14, H - 52), 2)
    else:
        top = H - 128 if kind != "compact" else H - 124
        cab = [(26, H - 86), (W - 26, H - 86), (W - 48, top), (48, top)]
        pygame.draw.polygon(s, shade(color, 0.9), cab)
        win = [(34, H - 90), (W - 34, H - 90), (W - 52, top + 6), (52, top + 6)]
        pygame.draw.polygon(s, GLASS, win)
        pygame.draw.polygon(s, (96, 126, 158), [(60, top + 6), (82, top + 6), (52, H - 90), (36, H - 90)])
        pygame.draw.line(s, light, (48, top), (W - 48, top), 3)
        if front:
            pygame.draw.circle(s, (28, 28, 32), (W // 2 - 30, H - 104), 11)
            pygame.draw.circle(s, (28, 28, 32), (W // 2 + 30, H - 104), 10)
    if front:
        pygame.draw.rect(s, (32, 32, 36), (W // 2 - 40, H - 78, 80, 20), border_radius=5)
        for y in range(H - 74, H - 60, 5):
            pygame.draw.line(s, (80, 80, 88), (W // 2 - 34, y), (W // 2 + 34, y), 2)
        for x in (12, W - 56):
            pygame.draw.rect(s, (250, 246, 222), (x, H - 80, 44, 16), border_radius=6)
            _glow(s, (255, 240, 200), (x + 22, H - 72), 28, 120)
    else:
        pygame.draw.line(s, dark, (14, H - 70), (W - 14, H - 70), 2)
        for x in (12, W - 54):
            pygame.draw.rect(s, (205, 24, 30), (x, H - 82, 42, 15), border_radius=4)
            pygame.draw.rect(s, (255, 96, 86), (x + 4, H - 79, 34, 5))
    pygame.draw.rect(s, (230, 228, 210), (W // 2 - 22, H - 58, 44, 15))
    pygame.draw.rect(s, (40, 40, 40), (W // 2 - 22, H - 58, 44, 15), 1)
    pygame.draw.rect(s, (38, 38, 42), (4, H - 40, W - 8, 14), border_radius=6)
    return s


# ---------------------------------------------------------------------------
# scenery
# ---------------------------------------------------------------------------
def _palm(rng, night=False):
    W, H = 260, 560
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    bend = rng.choice((-1, 1)) * rng.randint(20, 50)
    top = (W // 2 + bend, 120)
    base = (W // 2, H - 6)
    ctrl = (W // 2 - bend * 0.2, H * 0.55)
    n = 22
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * base[0] + 2 * (1 - t) * t * ctrl[0] + t * t * top[0]
        y = (1 - t) ** 2 * base[1] + 2 * (1 - t) * t * ctrl[1] + t * t * top[1]
        w = 30 - 12 * t
        c = (150, 108, 64) if i % 2 else (124, 86, 50)
        pygame.draw.ellipse(s, c, (x - w / 2, y - 12, w, 24))
    greens = [(40, 130, 50), (56, 150, 60), (30, 110, 44), (70, 165, 70)]
    for k, ang in enumerate((-170, -140, -110, -75, -45, -12, 18, 200, 230)):
        a = math.radians(ang)
        length = rng.randint(95, 125)
        left, right = [], []
        for i in range(12):
            t = i / 11
            px = top[0] + math.cos(a) * length * t
            py = top[1] + math.sin(a) * length * t + (length * 0.55) * t * t
            hw = 16 * math.sin(math.pi * t) + 1
            left.append((px - math.sin(a) * hw, py + math.cos(a) * hw))
            right.append((px + math.sin(a) * hw, py - math.cos(a) * hw))
        pygame.draw.polygon(s, greens[k % len(greens)], left + right[::-1])
        pygame.draw.lines(s, shade(greens[k % len(greens)], 0.7), False,
                          [((l[0] + r[0]) / 2, (l[1] + r[1]) / 2) for l, r in zip(left, right)], 2)
    for dx in (-8, 6, -1):
        pygame.draw.circle(s, (100, 70, 30), (top[0] + dx, top[1] + 10), 8)
    return s


def _pine(rng, night=False, snow=False):
    W, H = 220, 470
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.rect(s, (96, 66, 40), (W // 2 - 11, H - 70, 22, 70))
    base_c = rng.choice([(26, 92, 50), (30, 100, 56), (22, 82, 46)])
    tiers = 5
    for i in range(tiers):
        t = i / tiers
        y_bot = H - 50 - i * 78
        half = int((W / 2 - 6) * (1 - t * 0.72))
        apex = y_bot - 130
        pts = [(W // 2 - half, y_bot), (W // 2, apex), (W // 2 + half, y_bot)]
        pygame.draw.polygon(s, shade(base_c, 0.85 + t * 0.25), pts)
        pygame.draw.polygon(s, shade(base_c, 1.12 + t * 0.2), [(W // 2 - half, y_bot), (W // 2, apex),
                                                               (W // 2 - half * 0.25, y_bot)])
        if snow:
            pygame.draw.polygon(s, (240, 244, 250), [(W // 2 - half * 0.35, apex + 45), (W // 2, apex),
                                                     (W // 2 + half * 0.35, apex + 45)])
    return s


def _tree(rng, night=False):
    W, H = 280, 360
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.polygon(s, (100, 70, 44), [(W // 2 - 16, H), (W // 2 + 16, H), (W // 2 + 9, 170), (W // 2 - 9, 170)])
    base_c = rng.choice([(56, 140, 56), (70, 150, 50), (44, 120, 60)])
    blobs = [(W // 2 + rng.randint(-80, 80), 130 + rng.randint(-60, 50), rng.randint(46, 72)) for _ in range(10)]
    for x, y, r in blobs:
        pygame.draw.circle(s, shade(base_c, 0.8), (x, y + 6), r)
    for x, y, r in blobs:
        pygame.draw.circle(s, base_c, (x, y), r - 4)
    for x, y, r in blobs[:5]:
        pygame.draw.circle(s, shade(base_c, 1.25), (x - r // 3, y - r // 3), r // 3)
    return s


def _bush(rng, night=False, color=None):
    W, H = 220, 120
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    c = color or rng.choice([(50, 130, 50), (66, 140, 46), (40, 110, 58)])
    for _ in range(9):
        x = rng.randint(50, W - 50)
        y = rng.randint(55, 80)
        r = rng.randint(30, 48)
        pygame.draw.circle(s, shade(c, rng.uniform(0.8, 1.15)), (x, y), r)
    pygame.draw.rect(s, (0, 0, 0, 0), (0, H - 4, W, 4))
    return s


def _rock(rng, night=False, color=(130, 126, 120)):
    W, H = 220, 150
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    pts = []
    for i in range(9):
        a = math.pi + i / 8 * math.pi
        r = rng.uniform(0.75, 1.0)
        pts.append((W / 2 + math.cos(a) * (W / 2 - 6) * r, H - 4 + math.sin(a) * (H - 12) * r))
    pygame.draw.polygon(s, color, pts)
    facet = [pts[0], pts[2], pts[4], (W / 2, H - 30), (W / 2 - 40, H - 4)]
    pygame.draw.polygon(s, shade(color, 1.18), facet)
    pygame.draw.polygon(s, shade(color, 0.7), pts, 3)
    pygame.draw.line(s, shade(color, 0.6), (W * 0.55, H * 0.35), (W * 0.62, H * 0.7), 3)
    return s


def _cactus(rng, night=False):
    W, H = 150, 300
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    g = (60, 140, 70)
    d = shade(g, 0.7)
    pygame.draw.rect(s, g, (W // 2 - 18, 30, 36, H - 30), border_radius=18)
    ly = rng.randint(120, 160)
    pygame.draw.rect(s, g, (W // 2 - 60, ly, 48, 22), border_radius=11)
    pygame.draw.rect(s, g, (W // 2 - 60, ly - 70, 22, 92), border_radius=11)
    ry = rng.randint(90, 130)
    pygame.draw.rect(s, g, (W // 2 + 12, ry, 48, 22), border_radius=11)
    pygame.draw.rect(s, g, (W // 2 + 38, ry - 60, 22, 82), border_radius=11)
    for x in (W // 2 - 8, W // 2 + 6):
        pygame.draw.line(s, d, (x, 44), (x, H - 6), 2)
    return s


BILLBOARDS = [("GAS 24H", (250, 210, 40), (30, 30, 30)), ("MOTEL", (30, 150, 160), (255, 255, 255)),
              ("BURGERS", (200, 40, 40), (255, 240, 200)), ("TIRES & OIL", (40, 80, 180), (255, 255, 255)),
              ("RIDE HARD", (24, 24, 28), (255, 150, 20)), ("DINER", (240, 120, 160), (255, 255, 255))]


def _billboard(idx, night=False):
    label, bg, fg = BILLBOARDS[idx % len(BILLBOARDS)]
    W, H = 380, 300
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    for x in (80, W - 96):
        pygame.draw.rect(s, (110, 110, 118), (x, 130, 16, H - 130))
    pygame.draw.rect(s, (60, 60, 66), (8, 8, W - 16, 140), border_radius=6)
    pygame.draw.rect(s, bg, (16, 16, W - 32, 124), border_radius=4)
    img = font(64 if len(label) < 9 else 50, True).render(label, True, fg)
    s.blit(img, img.get_rect(center=(W // 2, 78)))
    if night:
        for x in (60, W // 2, W - 60):
            pygame.draw.line(s, (60, 60, 66), (x, 148), (x, 160), 3)
    return s


def _sign(direction):
    W, H = 130, 200
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.rect(s, (120, 120, 128), (W // 2 - 5, 100, 10, H - 100))
    cx, cy, r = W // 2, 62, 58
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    pygame.draw.polygon(s, (250, 200, 30), pts)
    pygame.draw.polygon(s, (20, 20, 20), pts, 5)
    d = 1 if direction > 0 else -1
    for off in (-14, 10):
        pygame.draw.lines(s, (20, 20, 20), False,
                          [(cx - d * 14 + off * d, cy - 22), (cx + d * 8 + off * d, cy), (cx - d * 14 + off * d, cy + 22)], 9)
    return s


def _lamp(night=False):
    W, H = 110, 420
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    if night:
        _glow(s, (255, 220, 140), (W // 2, 40), 52, 150)
    pygame.draw.rect(s, (70, 72, 80), (W // 2 - 5, 34, 10, H - 34))
    pygame.draw.rect(s, (70, 72, 80), (W // 2 - 26, 30, 52, 8), border_radius=3)
    pygame.draw.ellipse(s, (255, 236, 170) if night else (210, 210, 200), (W // 2 - 22, 34, 44, 14))
    pygame.draw.rect(s, (60, 60, 66), (W // 2 - 10, H - 20, 20, 20))
    return s


def _house(rng, night=False):
    W, H = 340, 260
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    wall = rng.choice([(230, 220, 196), (200, 220, 230), (236, 200, 170), (210, 230, 200)])
    roof = rng.choice([(160, 60, 50), (90, 70, 60), (60, 80, 110)])
    pygame.draw.rect(s, wall, (30, 112, W - 60, H - 112))
    pygame.draw.rect(s, (220, 220, 225), (W - 100, 40, 26, 50))
    pygame.draw.polygon(s, roof, [(10, 118), (W // 2, 24), (W - 10, 118)])
    pygame.draw.polygon(s, shade(roof, 0.75), [(10, 118), (W // 2, 24), (W // 2, 118)], 0)
    pygame.draw.rect(s, (110, 70, 44), (W // 2 - 22, H - 80, 44, 80))
    win = (255, 220, 120) if night else (120, 160, 200)
    for x in (60, W - 120):
        pygame.draw.rect(s, win, (x, 146, 60, 46))
        pygame.draw.rect(s, (255, 255, 255), (x, 146, 60, 46), 4)
        pygame.draw.line(s, (255, 255, 255), (x + 30, 146), (x + 30, 192), 3)
    return s


def _building(rng, night=False):
    W, H = 300, 560
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    c = rng.choice([(54, 58, 74), (70, 64, 80), (48, 66, 76), (84, 74, 70)])
    pygame.draw.rect(s, c, (0, 20, W, H - 20))
    pygame.draw.rect(s, shade(c, 1.2), (0, 20, W, 10))
    for row in range(15):
        for col in range(6):
            lit = rng.random() < (0.55 if night else 0.2)
            wc = rng.choice([(255, 214, 120), (255, 190, 90), (210, 230, 255)]) if lit else shade(c, 0.6)
            pygame.draw.rect(s, wc, (18 + col * 46, 44 + row * 34, 28, 20))
    if rng.random() < 0.6:
        neon = rng.choice([(255, 60, 160), (60, 230, 255), (255, 200, 60)])
        label = rng.choice(["HOTEL", "BAR", "24/7", "CLUB", "PIZZA"])
        img = font(58, True).render(label, True, neon)
        pygame.draw.rect(s, (20, 20, 26), (W // 2 - img.get_width() // 2 - 10, H - 150, img.get_width() + 20, 56))
        s.blit(img, img.get_rect(center=(W // 2, H - 122)))
    pygame.draw.rect(s, (30, 30, 36), (W // 2 - 40, H - 70, 80, 70))
    return s


def _post():
    W, H = 36, 96
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.rect(s, (238, 238, 238), (10, 8, 16, H - 8), border_radius=3)
    pygame.draw.rect(s, (30, 30, 30), (10, 8, 16, 14), border_radius=3)
    pygame.draw.rect(s, (230, 40, 30), (13, 28, 10, 12))
    return s


def _gantry():
    W, H = 1000, 300
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    for x in (0, W - 40):
        pygame.draw.rect(s, (90, 92, 100), (x, 0, 40, H))
        pygame.draw.rect(s, (130, 132, 140), (x + 6, 0, 8, H))
    sq = 25
    for row in range(3):
        for col in range(W // sq):
            c = (20, 20, 22) if (row + col) % 2 else (245, 245, 245)
            pygame.draw.rect(s, c, (col * sq, row * sq, sq, sq))
    pygame.draw.rect(s, (200, 30, 30), (W // 2 - 190, 4, 380, 66), border_radius=6)
    img = font(64, True).render("START / FINISH", True, (255, 255, 255))
    s.blit(img, img.get_rect(center=(W // 2, 38)))
    return s


def _mesa(rng, night=False):
    W, H = 520, 280
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    c = (176, 84, 54)
    pts = [(0, H), (30, 90), (90, 60), (150, 70), (210, 40), (330, 46), (400, 80), (460, 74), (W, H)]
    pygame.draw.polygon(s, c, pts)
    for i, y in enumerate(range(90, H, 34)):
        pygame.draw.line(s, shade(c, 0.85 if i % 2 else 1.12), (10, y), (W - 10, y), 6)
    pygame.draw.polygon(s, shade(c, 0.75), pts, 4)
    return s


class SpriteLibrary:
    """Holds scenery sprites (built eagerly) and rider/car frames (built lazily on demand)."""

    def __init__(self, night=False):
        self.night = night
        self._riders = {}
        self._cars = {}
        self.scenery = {}
        self._build_scenery()

    def _add(self, name, surf, world_w, solid=True, hit=0.35, centered=False):
        self.scenery[name] = Sprite(name, surf, world_w, solid, hit, centered)

    def _build_scenery(self):
        rng = random.Random(1234)
        n = self.night
        for i in range(3):
            self._add(f"palm{i}", _palm(rng, n), 1700, True, 0.16)
            self._add(f"pine{i}", _pine(rng, n), 1500, True, 0.18)
            self._add(f"snowpine{i}", _pine(rng, n, snow=True), 1500, True, 0.18)
            self._add(f"tree{i}", _tree(rng, n), 1900, True, 0.16)
            self._add(f"bush{i}", _bush(rng, n), 1000, False)
            self._add(f"drybush{i}", _bush(rng, n, color=(150, 140, 70)), 900, False)
            self._add(f"rock{i}", _rock(rng, n), 1100, True, 0.8)
            self._add(f"redrock{i}", _rock(rng, n, color=(170, 90, 60)), 1200, True, 0.8)
            self._add(f"cactus{i}", _cactus(rng, n), 800, True, 0.35)
            self._add(f"house{i}", _house(rng, n), 3400, True, 0.9)
            self._add(f"building{i}", _building(rng, n), 3600, True, 0.95)
        for i in range(len(BILLBOARDS)):
            self._add(f"billboard{i}", _billboard(i, n), 2600, True, 0.7)
        self._add("sign_l", _sign(-1), 560, True, 0.25)
        self._add("sign_r", _sign(1), 560, True, 0.25)
        self._add("lamp", _lamp(n), 420, True, 0.2)
        self._add("post", _post(), 160, True, 0.6)
        self._add("gantry", _gantry(), 4800, False, 0.0, centered=True)
        self._add("mesa0", _mesa(rng, n), 5200, True, 0.9)

    # --- lazily generated frames --------------------------------------------
    def rider(self, scheme, pose="straight", weapon=None, siren=0, number=None):
        key = (scheme, pose, weapon, siren, number)
        spr = self._riders.get(key)
        if spr is None:
            if scheme == "police":
                sc = POLICE_SCHEME
            elif isinstance(scheme, tuple):
                sc = dict(zip(("jacket", "accent", "helmet", "bike", "pants"), scheme))
            else:
                sc = SCHEMES[scheme % len(SCHEMES)]
            if pose in ("lean_l", "lean_r"):
                base = _draw_rider(sc, "straight", weapon, siren, number)
                surf = _lean(base, LEAN_DEG if pose == "lean_l" else -LEAN_DEG)
            else:
                surf = _draw_rider(sc, pose, weapon, siren, number)
            spr = Sprite(f"rider_{scheme}_{pose}", surf, RIDER_WORLD_W, solid=False, smooth_up=True)
            self._riders[key] = spr
        return spr

    def car(self, kind, color_idx, front=False):
        key = (kind, color_idx, front)
        spr = self._cars.get(key)
        if spr is None:
            surf = _draw_car(kind, CAR_COLORS[color_idx % len(CAR_COLORS)], front)
            spr = Sprite(f"car_{kind}_{color_idx}_{front}", surf, CAR_KINDS[kind]["world_w"], solid=False,
                         smooth_up=True)
            self._cars[key] = spr
        return spr

    def get(self, name):
        return self.scenery[name]
