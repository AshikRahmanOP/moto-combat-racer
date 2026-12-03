"""Pseudo-3D road renderer: background parallax, road segments (near->far with clip), then
sprites + entities (far->near painter's order) clipped against hill crests."""
import math
import random

import pygame

from gfx import backgrounds
from gfx.colors import mix, tup
from settings import (CAMERA_DEPTH, DRAW_DISTANCE, FOG_DENSITY, LANES, ROAD_WIDTH,
                      SEGMENT_LENGTH)

_COLOR_KEYS = ("grass_light", "grass_dark", "road_light", "road_dark", "rumble_light", "rumble_dark",
               "lane", "center_line")


class RoadRenderer:
    def __init__(self, road, theme, lib, size):
        self.road = road
        self.theme = theme
        self.lib = lib
        self.W, self.H = size
        self.sky, self.layers = backgrounds.build(theme, self.W, self.H)
        self.offsets = [0.0] * len(self.layers)
        density = theme.get("fog_density", FOG_DENSITY)
        fog = tup(theme["fog"])
        base = [tup(theme[k]) for k in _COLOR_KEYS]
        self.fog_table = []
        for n in range(DRAW_DISTANCE):
            d = n / DRAW_DISTANCE
            f = 1.0 - math.exp(-(d * d) * density)
            self.fog_table.append(tuple(mix(c, fog, f) for c in base))
        self.screen_pos = {}     # id(entity) -> (center_x, top_y, width, bottom_y)
        self._touched = []
        self._rng = random.Random(5)

    # ------------------------------------------------------------------------------
    def advance(self, dz, curve):
        """Scroll parallax layers; dz = distance travelled this step."""
        segs_moved = dz / SEGMENT_LENGTH
        for i, layer in enumerate(self.layers):
            self.offsets[i] = (self.offsets[i] + layer.speed * curve * segs_moved) % 1.0

    def _draw_background(self, surf, cam_y_rel):
        surf.blit(self.sky, (0, 0))
        for i, layer in enumerate(self.layers):
            img = layer.surf
            lw = img.get_width()
            ox = int(self.offsets[i] * lw) % lw
            oy = int(max(-70, min(70, cam_y_rel * layer.yfactor)))
            surf.blit(img, (-ox, oy))
            if lw - ox < self.W:
                surf.blit(img, (lw - ox, oy))

    # ------------------------------------------------------------------------------
    def render(self, surf, cam, entities=(), focus=None, bounce=0.0, post_road=None):
        """Draw a frame. post_road(surf) is called after the road and before any sprite
        (used for light pools that should brighten the asphalt but not the riders)."""
        W, H = self.W, self.H
        hw, hh = W * 0.5, H * 0.5
        road = self.road
        segs = road.segments
        N = len(segs)
        L = road.length
        pos = cam.z % L
        bi = int(pos // SEGMENT_LENGTH) % N
        base = segs[bi]
        base_pct = (pos % SEGMENT_LENGTH) / SEGMENT_LENGTH
        cam_x = cam.render_x
        cam_y = cam.render_y

        self._draw_background(surf, cam.y - 1000)

        # distribute entities into segments
        touched = self._touched
        for e in entities:
            zz = e.z % L
            si = int(zz // SEGMENT_LENGTH) % N
            if (si - bi) % N >= DRAW_DISTANCE:
                continue
            seg = segs[si]
            seg.entities.append((e, (zz % SEGMENT_LENGTH) / SEGMENT_LENGTH))
            touched.append(seg)

        x = 0.0
        dx = -(base.curve * base_pct)
        maxy = float(H)
        fog_table = self.fog_table
        draw_poly = pygame.draw.polygon
        fill = surf.fill
        lane_w_div = max(32, 8 * LANES)
        rumble_div = max(6, 2 * LANES)

        for n in range(DRAW_DISTANCE):
            idx = bi + n
            looped = idx >= N
            seg = segs[idx - N if looped else idx]
            off = pos - L if looped else pos
            p1 = seg.p1
            p2 = seg.p2
            cz1 = p1.wz - off
            cz2 = p2.wz - off
            p1.cz = cz1
            p2.cz = cz2
            s1 = CAMERA_DEPTH / cz1 if cz1 > 1e-3 else 1e3
            s2 = CAMERA_DEPTH / cz2 if cz2 > 1e-3 else 1e3
            p1.scale = s1
            p1.sx = hw + s1 * (x - cam_x) * hw
            p1.sy = hh - s1 * (p1.wy - cam_y) * hh
            p1.sw = s1 * ROAD_WIDTH * hw
            p2.scale = s2
            p2.sx = hw + s2 * (x + dx - cam_x) * hw
            p2.sy = hh - s2 * (p2.wy - cam_y) * hh
            p2.sw = s2 * ROAD_WIDTH * hw
            x += dx
            dx += seg.curve
            seg.clip = maxy
            seg.fog_n = n
            seg.in_front = cz1 > CAMERA_DEPTH
            if not seg.in_front or p2.sy >= p1.sy or p2.sy >= maxy:
                continue

            colors = fog_table[n]
            dark = seg.dark
            grass = colors[1] if dark else colors[0]
            road_c = colors[3] if dark else colors[2]
            rumble = colors[5] if dark else colors[4]
            x1, y1, w1 = p1.sx, p1.sy, p1.sw
            x2, y2, w2 = p2.sx, p2.sy, p2.sw
            surf.set_clip((0, 0, W, int(maxy) + 1))
            yi1 = int(y1 + 0.5)
            yi2 = int(y2 + 0.5)
            if yi1 > yi2:
                fill(grass, (0, yi2, W, yi1 - yi2))
            r1 = w1 / rumble_div
            r2 = w2 / rumble_div
            draw_poly(surf, rumble, ((x1 - w1 - r1, y1), (x1 - w1, y1), (x2 - w2, y2), (x2 - w2 - r2, y2)))
            draw_poly(surf, rumble, ((x1 + w1 + r1, y1), (x1 + w1, y1), (x2 + w2, y2), (x2 + w2 + r2, y2)))
            draw_poly(surf, road_c, ((x1 - w1, y1), (x1 + w1, y1), (x2 + w2, y2), (x2 - w2, y2)))
            if seg.kind == "start":
                cols = 10
                for c in range(cols):
                    if (c + seg.index) % 2:
                        continue
                    a1 = x1 - w1 + 2 * w1 * c / cols
                    b1 = x1 - w1 + 2 * w1 * (c + 1) / cols
                    a2 = x2 - w2 + 2 * w2 * c / cols
                    b2 = x2 - w2 + 2 * w2 * (c + 1) / cols
                    draw_poly(surf, (245, 245, 245), ((a1, y1), (b1, y1), (b2, y2), (a2, y2)))
            elif y1 - y2 >= 0.5:
                l1 = w1 / lane_w_div
                l2 = w2 / lane_w_div
                lw1 = 2 * w1 / LANES
                lw2 = 2 * w2 / LANES
                if not dark:
                    lane_c = colors[6]
                    for lane in range(1, LANES):
                        if lane * 2 == LANES:
                            continue
                        lx1 = x1 - w1 + lw1 * lane
                        lx2 = x2 - w2 + lw2 * lane
                        draw_poly(surf, lane_c, ((lx1 - l1 / 2, y1), (lx1 + l1 / 2, y1),
                                                 (lx2 + l2 / 2, y2), (lx2 - l2 / 2, y2)))
                # double centre line (always drawn)
                cc = colors[7]
                for sgn in (-1, 1):
                    cx1 = x1 + sgn * l1 * 0.9
                    cx2 = x2 + sgn * l2 * 0.9
                    draw_poly(surf, cc, ((cx1 - l1 * 0.4, y1), (cx1 + l1 * 0.4, y1),
                                         (cx2 + l2 * 0.4, y2), (cx2 - l2 * 0.4, y2)))
            maxy = y2
        surf.set_clip(None)
        if post_road is not None:
            post_road(surf)

        # sprites & entities, far to near
        self.screen_pos.clear()
        hwr = ROAD_WIDTH * hw
        lib = self.lib
        scenery = lib.scenery
        blit = self._blit_sprite
        for n in range(DRAW_DISTANCE - 1, 0, -1):
            idx = bi + n
            seg = segs[idx - N if idx >= N else idx]
            if not seg.in_front:
                continue
            p1 = seg.p1
            clip = seg.clip
            if seg.sprites:
                s1 = p1.scale
                for name, offset in seg.sprites:
                    spr = scenery[name]
                    sx = p1.sx + s1 * offset * hwr
                    anchor = -0.5 if spr.centered else (-1.0 if offset < 0 else 0.0)
                    blit(surf, spr, s1, sx, p1.sy, anchor, clip)
            if seg.entities:
                p2 = seg.p2
                ents = seg.entities
                if len(ents) > 1:
                    ents.sort(key=lambda t: -t[1])
                for e, pct in ents:
                    sc = p1.scale + (p2.scale - p1.scale) * pct
                    sx = p1.sx + (p2.sx - p1.sx) * pct + sc * e.x * hwr
                    sy = p1.sy + (p2.sy - p1.sy) * pct
                    if e is focus:
                        sy += bounce
                    spr = e.sprite(lib)
                    r = blit(surf, spr, sc, sx, sy, -0.5, clip)
                    if r is not None:
                        self.screen_pos[id(e)] = (sx, r[1], r[2], sy)
        for seg in touched:
            seg.entities.clear()
        touched.clear()

    def _blit_sprite(self, surf, spr, scale, sx, sy, anchor_x, clip):
        dw = spr.world_w * scale * self.W * 0.5
        if dw < 2.0 or dw > self.W * 2.5:
            return None
        x = sx + dw * anchor_x
        if x > self.W or x + dw < 0:
            return None
        img = spr.scaled(dw)
        if img is None:
            return None
        iw, ih = img.get_size()
        x = sx + iw * anchor_x
        y = sy - ih
        if y >= clip:
            return None
        if sy > clip:
            visible = int(clip - y)
            if visible <= 0:
                return None
            surf.blit(img, (int(x), int(y)), (0, 0, iw, visible))
        else:
            surf.blit(img, (int(x), int(y)))
        return (x, y, iw, ih)
