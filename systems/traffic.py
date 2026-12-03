"""Traffic spawning and driving (lane keeping, following, occasional lane changes)."""
from entities.traffic import LANE_X, ONCOMING_LANES, SAME_DIR_LANES, Car
from gfx.sprites import CAR_COLORS
from settings import MAX_SPEED, SEGMENT_LENGTH


def spawn_traffic(world, track, rng, keep_clear=(0.0, 0.0)):
    spec = track.get("traffic", {})
    count = int(spec.get("count", 20))
    oncoming_ratio = spec.get("oncoming", 0.4)
    kinds = spec.get("kinds", ["sedan", "compact", "van", "truck"])
    L = world.road.length
    lo, hi = keep_clear
    cars = []
    attempts = 0
    while len(cars) < count and attempts < count * 20:
        attempts += 1
        z = rng.uniform(0, L)
        if lo <= z <= hi:
            continue
        oncoming = rng.random() < oncoming_ratio
        lane = rng.choice(ONCOMING_LANES if oncoming else SAME_DIR_LANES)
        if any(c.lane == lane and abs(world.road.wrap_dz(c.z, z)) < 1500 for c in cars):
            continue
        kind = rng.choice(kinds)
        base = rng.uniform(0.26, 0.42) * MAX_SPEED
        if kind == "truck":
            base *= 0.85
        speed = -base if oncoming else base
        cars.append(Car(kind, rng.randrange(len(CAR_COLORS)), z, lane, speed, oncoming))
    return cars


def update(world, dt):
    road = world.road
    L = road.length
    cars = world.cars
    rng = world.rng
    riders = world.riders
    for c in cars:
        c.prev_z = c.z
        if c.honk_cd > 0:
            c.honk_cd -= dt
        if c.lane_cd > 0:
            c.lane_cd -= dt
        direction = -1 if c.oncoming else 1
        desired = c.cruise
        # follow slower traffic / riders ahead in the same lane
        look = 900 + abs(c.speed) * 0.6
        for o in cars:
            if o is c or o.oncoming != c.oncoming or abs(o.x - c.x) > 0.3:
                continue
            ahead = road.wrap_dz(c.z, o.z) * direction
            if 0 < ahead < look and abs(o.speed) < abs(desired):
                desired = o.speed
                if c.lane_cd <= 0 and rng.random() < 0.02:
                    lanes = ONCOMING_LANES if c.oncoming else SAME_DIR_LANES
                    other = lanes[1] if c.lane == lanes[0] else lanes[0]
                    if not any(abs(road.wrap_dz(c.z, q.z)) < 900 and q.lane == other for q in cars if q is not c):
                        c.lane = other
                        c.target_x = LANE_X[other]
                        c.lane_cd = 4.0
        if not c.oncoming:
            for r in riders:
                if r.state == "riding" and abs(r.x - c.x) < c.half_w + 0.1:
                    ahead = road.wrap_dz(c.z, r.z)
                    if 0 < ahead < 700 and r.speed < abs(desired):
                        desired = max(r.speed, 0.0)
                        if r.is_player and c.honk_cd <= 0:
                            world.emit("honk", car=c)
                            c.honk_cd = 3.0
        # ease toward desired speed and lane
        k = min(1.0, dt * 2.0)
        c.speed += (desired - c.speed) * k
        if abs(c.target_x - c.x) > 0.005:
            step = 0.35 * dt
            c.x += max(-step, min(step, c.target_x - c.x))
        c.z = (c.z + c.speed * dt) % L

    # whoosh when a car passes close to the player
    p = world.player
    if p is not None and p.state == "riding" and p.speed > MAX_SPEED * 0.3:
        for c in cars:
            d = road.wrap_dz(p.z, c.z)
            if abs(d) < SEGMENT_LENGTH * 2:
                if not c.passed_player and abs(c.x - p.x) < 0.75 and d < 0:
                    c.passed_player = True
                    world.emit("whoosh", car=c)
            elif abs(d) > SEGMENT_LENGTH * 6:
                c.passed_player = False
