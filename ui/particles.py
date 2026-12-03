"""Screen-space particles (hit sparks, dust, debris) and floating comic hit words."""
import math
import random

import pygame

from core.assets import text

HIT_WORDS = ("POW!", "WHAM!", "BAM!", "SMACK!", "THUD!", "CRACK!")


class Particles:
    def __init__(self, seed=9):
        self.items = []     # [x, y, vx, vy, life, max_life, size, color, gravity]
        self.words = []     # [x, y, life, label, color]
        self.rng = random.Random(seed)

    def burst(self, x, y, n, colors, speed=(80, 260), life=(0.25, 0.6), size=(2, 5), gravity=500,
              angle=-math.pi / 2, spread=math.pi * 2):
        rng = self.rng
        for _ in range(n):
            a = angle + rng.uniform(-spread / 2, spread / 2)
            s = rng.uniform(*speed)
            lf = rng.uniform(*life)
            self.items.append([x, y, math.cos(a) * s, math.sin(a) * s, lf, lf, rng.uniform(*size),
                               rng.choice(colors), gravity])
        if len(self.items) > 600:
            del self.items[:len(self.items) - 600]

    def word(self, x, y, color=(255, 220, 60), label=None):
        self.words.append([x, y, 0.7, label or self.rng.choice(HIT_WORDS), color])

    def update(self, dt):
        alive = []
        for p in self.items:
            p[4] -= dt
            if p[4] <= 0:
                continue
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += p[8] * dt
            p[2] *= 0.98
            alive.append(p)
        self.items = alive
        for w in self.words:
            w[2] -= dt
            w[1] -= 40 * dt
        self.words = [w for w in self.words if w[2] > 0]

    def draw(self, surf):
        for x, y, _, _, life, max_life, size, color, _ in self.items:
            r = max(1, int(size * (life / max_life) + 0.5))
            pygame.draw.circle(surf, color, (int(x), int(y)), r)
        for x, y, life, label, color in self.words:
            img = text(label, 40, color, shadow=False, outline=3, italic=True)
            k = min(1.0, life / 0.25)
            scale = 1.0 + (0.7 - life) * 0.6
            if scale != 1.0:
                img = pygame.transform.rotozoom(img, 8, scale)
            if k < 1.0:
                img.set_alpha(int(255 * k))
            surf.blit(img, img.get_rect(center=(int(x), int(y))))
