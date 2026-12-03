"""Draw the game icon (assets/icon.png + assets/icon.ico, PNG-in-ICO). Run: python tools/make_icon.py"""
import io
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402


def draw(size=256):
    k = size / 256

    def p(v):
        return int(v * k)

    s = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(s, (24, 24, 32), (0, 0, size, size), border_radius=p(48))
    pygame.draw.rect(s, (255, 140, 0), (0, 0, size, size), p(10), border_radius=p(48))
    # road vanishing toward the helmet
    pygame.draw.polygon(s, (70, 70, 80), [(p(100), p(120)), (p(156), p(120)), (p(236), p(246)), (p(20), p(246))])
    pygame.draw.polygon(s, (250, 200, 40), [(p(126), p(130)), (p(130), p(130)), (p(134), p(246)), (p(122), p(246))])
    # helmet: orange disc with a white racing stripe, masked to the circle
    r = p(75)
    d = r * 2 + 2
    helmet = pygame.Surface((d, d), pygame.SRCALPHA)
    helmet.fill((255, 140, 0, 255))
    pygame.draw.rect(helmet, (20, 20, 24), (d // 2 - p(18), 0, p(36), d))
    pygame.draw.rect(helmet, (255, 255, 255), (d // 2 - p(12), 0, p(24), d))
    mask = pygame.Surface((d, d), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (d // 2, d // 2), r)
    helmet.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    center = (p(128), p(104))
    s.blit(helmet, helmet.get_rect(center=center))
    pygame.draw.circle(s, (20, 20, 24), center, r + p(3), p(6))
    pygame.draw.ellipse(s, (255, 230, 190), (p(80), p(50), p(40), p(22)))
    return s


def write_ico(png_bytes, path):
    header = struct.pack("<HHH", 0, 1, 1)                       # reserved, type=icon, 1 image
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png_bytes), 6 + 16)   # 256x256 (0=256)
    with open(path, "wb") as fh:
        fh.write(header + entry + png_bytes)


def main():
    pygame.init()
    pygame.display.set_mode((8, 8))
    img = draw(256)
    pygame.image.save(img, os.path.join(ROOT, "assets", "icon.png"))
    buf = io.BytesIO()
    pygame.image.save(img, buf, "icon.png")
    write_ico(buf.getvalue(), os.path.join(ROOT, "assets", "icon.ico"))
    print("wrote assets/icon.png and assets/icon.ico")


if __name__ == "__main__":
    main()
