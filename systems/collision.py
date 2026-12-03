"""Collisions: rider vs traffic (swept along z), rider vs rider (side bumps), rider vs scenery."""
from settings import MAX_SPEED, RIDER_W, SEGMENT_LENGTH
from systems.physics import crash

RIDER_HALF_Z = 70


def build_colliders(road, lib):
    """Per-segment list of solid x-intervals (x units) for roadside sprites."""
    from settings import ROAD_WIDTH
    out = []
    for seg in road.segments:
        cols = []
        for name, offset in seg.sprites:
            spr = lib.scenery.get(name)
            if spr is None or not spr.solid:
                continue
            w = spr.world_w / ROAD_WIDTH
            if spr.centered:
                lo, hi = offset - w / 2, offset + w / 2
            elif offset < 0:
                lo, hi = offset - w, offset
            else:
                lo, hi = offset, offset + w
            c = (lo + hi) / 2
            half = w * spr.hit / 2
            cols.append((c - half, c + half))
        out.append(cols)
    return out


def _rider_vs_scenery(world, r):
    if abs(r.x) <= 1.0:
        return
    road = world.road
    n = len(road.segments)
    i0 = int(r.prev_z // SEGMENT_LENGTH)
    i1 = int(r.z // SEGMENT_LENGTH)
    for i in range(i0, i1 + 1):
        for lo, hi in world.colliders[i % n]:
            if lo - RIDER_W * 0.5 < r.x < hi + RIDER_W * 0.5:
                if r.speed > MAX_SPEED * 0.12:
                    if crash(world, r, cause="scenery"):
                        world.emit("crash_scenery", rider=r)
                        if r.is_player:
                            world.damage_bike(r, 3 + 8 * r.speed_pct)
                else:
                    r.speed = 0.0
                    r.x += 0.04 if r.x < 0 else -0.04
                return


def _rider_vs_cars(world, r):
    road = world.road
    for c in world.cars:
        d1 = road.wrap_dz(r.z, c.z)
        if abs(d1) > 1500:
            continue
        if abs(r.x - c.x) >= c.half_w + RIDER_W * 0.42:
            continue
        d0 = road.wrap_dz(r.prev_z, c.prev_z)
        half = c.length * 0.5 + RIDER_HALF_Z
        if min(d0, d1) > half or max(d0, d1) < -half:
            continue
        # contact!
        if c.oncoming:
            rel = r.speed - c.speed
        else:
            rel = r.speed - c.speed if d0 >= 0 else c.speed - r.speed
        if c.oncoming or rel > MAX_SPEED * 0.3:
            if crash(world, r, cause="car"):
                world.emit("crash_car", rider=r, car=c)
                if r.is_player:
                    world.damage_bike(r, 4 + 12 * min(1.0, rel / MAX_SPEED))
                c.speed *= 0.5
        elif d0 >= 0:
            # rider bumped into the back of a slower car
            r.speed = max(0.0, c.speed * 0.85)
            r.z = r.prev_z
            r.x += 0.05 if r.x >= c.x else -0.05
            world.emit("bump", rider=r)
            if r.is_player:
                world.damage_bike(r, 1.5)
        else:
            # car rear-ended a slow rider: car brakes, rider nudged
            c.speed = min(c.speed, r.speed)
            c.z = (r.z - half - 5) % road.length
        return


def _rider_vs_rider(world):
    riders = [r for r in world.riders if r.state == "riding"]
    min_dx = RIDER_W * 0.95
    for i in range(len(riders)):
        a = riders[i]
        for j in range(i + 1, len(riders)):
            b = riders[j]
            dz = b.z - a.z
            if abs(dz) > 110:
                continue
            dx = b.x - a.x
            if abs(dx) >= min_dx:
                continue
            push = (min_dx - abs(dx)) * 0.5
            sgn = 1 if dx >= 0 else -1
            a.x -= sgn * push
            b.x += sgn * push
            back, front = (a, b) if dz >= 0 else (b, a)
            if back.speed > front.speed:
                back.speed = front.speed * 0.98
            if a.is_player or b.is_player:
                world.emit("bump", rider=a if a.is_player else b)


def update(world, dt):
    for r in world.riders:
        if r.state != "riding":
            continue
        _rider_vs_cars(world, r)
        if r.state == "riding":
            _rider_vs_scenery(world, r)
    _rider_vs_rider(world)
