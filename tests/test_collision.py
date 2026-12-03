from entities.traffic import Car
from settings import MAX_SPEED, STEP
from systems import collision, physics


def isolate(world):
    world.phase = "race"
    world.cars = []
    for i, r in enumerate(world.riders):
        r.z = r.prev_z = 20000 + i * 20000
        r.x = 0.0
        r.ai = None
    return world.player


def advance(world, seconds):
    for _ in range(int(seconds / STEP)):
        for r in world.riders:
            physics.update_rider(r, world.road, STEP)
        for c in world.cars:
            c.prev_z = c.z
            c.z = (c.z + c.speed * STEP) % world.road.length
        collision.update(world, STEP)


def test_head_on_with_oncoming_car_crashes(world):
    p = isolate(world)
    p.speed = MAX_SPEED * 0.6
    p.x = -0.25
    world.cars = [Car("sedan", 0, p.z + 3000, 1, -MAX_SPEED * 0.35, True)]
    advance(world, 1.0)
    assert p.state == "crashed"
    assert world.condition < 100


def test_gentle_rear_bump_does_not_crash(world):
    p = isolate(world)
    p.speed = MAX_SPEED * 0.45
    p.x = 0.25
    world.cars = [Car("sedan", 0, p.z + 800, 2, MAX_SPEED * 0.35, False)]
    advance(world, 1.0)
    assert p.state == "riding"
    assert p.speed <= MAX_SPEED * 0.45


def test_fast_rear_end_crashes(world):
    p = isolate(world)
    p.speed = MAX_SPEED * 0.74
    p.x = 0.25
    world.cars = [Car("truck", 0, p.z + 1500, 2, MAX_SPEED * 0.2, False)]
    advance(world, 1.0)
    assert p.state == "crashed"


def test_scenery_crash_offroad(world):
    p = isolate(world)
    road = world.road
    # find a solid collider ahead and aim at it
    target = None
    start = int(p.z // 200)
    for i in range(start + 5, start + 600):
        for lo, hi in world.colliders[i % len(road.segments)]:
            if 1.05 < abs((lo + hi) / 2) < 2.4:      # reachable (inside the steering clamp)
                target = (i, (lo, hi))
                break
        if target:
            break
    assert target is not None
    i, (lo, hi) = target
    p.x = (lo + hi) / 2
    p.z = p.prev_z = (i - 3) * 200
    p.speed = MAX_SPEED * 0.4
    advance(world, 0.5)
    assert p.state == "crashed"


def test_riders_push_apart(world):
    p = isolate(world)
    rival = world.rivals[0]
    rival.z = rival.prev_z = p.z
    rival.x = p.x + 0.05
    p.speed = rival.speed = 3000
    collision.update(world, STEP)
    assert abs(rival.x - p.x) >= 0.13
