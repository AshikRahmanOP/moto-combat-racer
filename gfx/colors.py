"""Small colour helpers."""


def clamp8(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def shade(c, f):
    """f < 1 darkens toward black, f > 1 lightens toward white."""
    if f <= 1:
        return (clamp8(c[0] * f), clamp8(c[1] * f), clamp8(c[2] * f))
    t = f - 1
    return (clamp8(c[0] + (255 - c[0]) * t), clamp8(c[1] + (255 - c[1]) * t), clamp8(c[2] + (255 - c[2]) * t))


def mix(a, b, t):
    return (clamp8(a[0] + (b[0] - a[0]) * t), clamp8(a[1] + (b[1] - a[1]) * t), clamp8(a[2] + (b[2] - a[2]) * t))


def rgba(c, a):
    return (c[0], c[1], c[2], a)


def tup(c):
    """JSON list -> tuple colour."""
    return tuple(int(v) for v in c)
