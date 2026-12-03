"""Bike handling: acceleration, braking, steering, centrifugal drift, off-road, crashes."""
from settings import (ACCEL, BRAKING, CENTRIFUGAL, CRASH_TIME, DECEL, MAX_SPEED, OFFROAD_DECEL,
                      OFFROAD_LIMIT, STEER_RATE)

X_LIMIT = 2.6


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def crash(world, r, duration=CRASH_TIME, cause="crash"):
    """Knock a rider off the bike. Returns False if the rider can't crash right now."""
    if r.state != "riding" or r.invuln > 0:
        return False
    r.state = "crashed"
    r.crash_t = r.crash_total = duration
    r.attack = None
    r.attack_phase = None
    r.weapon = None
    if world is not None:
        world.on_crash(r, cause)
    return True


def respawn(r):
    r.state = "riding"
    r.x = clamp(r.x, -0.8, 0.8)
    r.speed = 0.0
    r.invuln = 1.6
    if r.respawn_hp is not None:
        r.hp = r.respawn_hp
        r.respawn_hp = None


def update_rider(r, road, dt, frozen=False):
    r.prev_z = r.z
    r.anim += dt
    if r.invuln > 0:
        r.invuln = max(0.0, r.invuln - dt)
    if r.flash > 0:
        r.flash = max(0.0, r.flash - dt)

    if r.state != "riding":
        # sliding along the road after a crash
        r.speed = max(0.0, r.speed - MAX_SPEED * 1.1 * dt)
        r.z += r.speed * dt
        r.steer = 0.0
        if r.state == "crashed":
            r.crash_t -= dt
            if r.crash_t <= 0:
                respawn(r)
        return

    if frozen:
        r.speed = 0.0
        return

    inp = r.input
    bike = r.bike
    seg = road.segment_at(r.z)
    speed_pct = r.speed / MAX_SPEED
    steer = clamp((1.0 if inp.right else 0.0) - (1.0 if inp.left else 0.0) + inp.steer, -1.0, 1.0)
    dx = dt * STEER_RATE * speed_pct
    r.x += steer * dx * bike["handling"]
    r.x -= dx * speed_pct * seg.curve * CENTRIFUGAL
    r.steer = steer

    top = r.max_speed
    if inp.accel:
        falloff = 1.0 - 0.55 * min(1.0, r.speed / max(1.0, top))
        r.speed += ACCEL * bike["accel"] * falloff * dt
    elif inp.brake:
        r.speed -= BRAKING * dt
    else:
        r.speed -= DECEL * dt

    if abs(r.x) > 1.0:
        r.offroad_t += dt
        if r.speed > OFFROAD_LIMIT:
            r.speed = max(OFFROAD_LIMIT, r.speed - OFFROAD_DECEL * dt)
    else:
        r.offroad_t = 0.0

    if r.attack and r.attack_phase == "active":
        r.speed -= r.speed * 0.12 * dt

    if r.speed > top:  # e.g. rubber band dropped: ease down instead of snapping
        r.speed = max(top, r.speed - DECEL * 1.5 * dt)
    r.speed = clamp(r.speed, 0.0, MAX_SPEED * 1.2)
    r.x = clamp(r.x, -X_LIMIT, X_LIMIT)
    r.z += r.speed * dt
