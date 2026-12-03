"""Road model: a looped list of segments with curves (x accumulation) and hills (y)."""
import math

from settings import SEGMENT_LENGTH, RUMBLE_LENGTH


def ease_in(a, b, p):
    return a + (b - a) * p * p


def ease_out(a, b, p):
    return a + (b - a) * (1 - (1 - p) * (1 - p))


def ease_in_out(a, b, p):
    return a + (b - a) * ((-math.cos(p * math.pi) / 2) + 0.5)


class Point:
    __slots__ = ("wy", "wz", "cz", "sx", "sy", "sw", "scale")

    def __init__(self, wy, wz):
        self.wy = wy
        self.wz = wz
        self.cz = 0.0
        self.sx = self.sy = self.sw = 0.0
        self.scale = 0.0


class Segment:
    __slots__ = ("index", "p1", "p2", "curve", "sprites", "entities", "dark", "clip", "in_front",
                 "fog_n", "kind")

    def __init__(self, index, y1, y2, curve):
        self.index = index
        self.p1 = Point(y1, index * SEGMENT_LENGTH)
        self.p2 = Point(y2, (index + 1) * SEGMENT_LENGTH)
        self.curve = curve
        self.sprites = []          # [(sprite_name, offset_x)]
        self.entities = []         # filled per frame by the renderer: [(entity, pct)]
        self.dark = (index // RUMBLE_LENGTH) % 2 == 1
        self.clip = 0.0
        self.in_front = False
        self.fog_n = 0
        self.kind = None           # "start" -> checkered paint


class Road:
    def __init__(self):
        self.segments = []
        self.length = 0

    def last_y(self):
        return self.segments[-1].p2.wy if self.segments else 0.0

    def add_segment(self, curve, y):
        n = len(self.segments)
        self.segments.append(Segment(n, self.last_y(), y, curve))

    def add_road(self, enter, hold, leave, curve, hill):
        start_y = self.last_y()
        end_y = start_y + hill * SEGMENT_LENGTH
        total = enter + hold + leave
        if total <= 0:
            return
        k = 0
        for n in range(enter):
            k += 1
            self.add_segment(ease_in(0, curve, n / enter), ease_in_out(start_y, end_y, k / total))
        for n in range(hold):
            k += 1
            self.add_segment(curve, ease_in_out(start_y, end_y, k / total))
        for n in range(leave):
            k += 1
            self.add_segment(ease_in_out(curve, 0, n / leave), ease_in_out(start_y, end_y, k / total))

    def add_straight(self, num):
        self.add_road(0, num, 0, 0, 0)

    def finalize(self):
        self.length = len(self.segments) * SEGMENT_LENGTH

    # --- queries -------------------------------------------------------------
    def index_at(self, z):
        return int(z // SEGMENT_LENGTH) % len(self.segments)

    def segment_at(self, z):
        return self.segments[int(z // SEGMENT_LENGTH) % len(self.segments)]

    def height_at(self, z):
        seg = self.segment_at(z)
        pct = (z % SEGMENT_LENGTH) / SEGMENT_LENGTH
        return seg.p1.wy + (seg.p2.wy - seg.p1.wy) * pct

    def curve_at(self, z):
        return self.segment_at(z).curve

    def wrap_dz(self, a, b):
        """Shortest signed distance from z=a to z=b on the looped track."""
        L = self.length
        d = (b - a) % L
        return d - L if d > L / 2 else d
