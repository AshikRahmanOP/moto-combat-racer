from core import data
from core.input import RiderInput
from entities.rider import Rider
from settings import MAX_SPEED, OFFROAD_LIMIT, STEP
from systems import physics
from world.road import Road


def flat_road(curve=0.0, n=600):
    road = Road()
    road.add_road(0, n, 0, curve, 0)
    road.finalize()
    return road


def make_rider():
    r = Rider("T", 1, data.bike("sparrow"))
    r.z = 1000
    return r


def run(r, road, inp, seconds):
    r.input = inp
    for _ in range(int(seconds / STEP)):
        physics.update_rider(r, road, STEP)


def test_accelerates_to_top_speed():
    road = flat_road()
    r = make_rider()
    run(r, road, RiderInput(accel=True), 4.0)
    assert r.speed > 0.5 * r.max_speed
    run(r, road, RiderInput(accel=True), 20.0)
    assert abs(r.speed - r.max_speed) < r.max_speed * 0.02


def test_brake_and_coast():
    road = flat_road()
    r = make_rider()
    r.speed = r.max_speed
    run(r, road, RiderInput(brake=True), 0.5)
    assert r.speed < r.max_speed * 0.5
    r.speed = r.max_speed
    run(r, road, RiderInput(), 0.5)
    assert r.max_speed * 0.5 < r.speed < r.max_speed


def test_offroad_slows_down():
    road = flat_road()
    r = make_rider()
    r.speed = r.max_speed
    r.x = 1.5
    run(r, road, RiderInput(accel=True), 2.0)
    assert r.speed <= OFFROAD_LIMIT + 1


def test_centrifugal_pushes_outward():
    road = flat_road(curve=4.0)
    r = make_rider()
    r.speed = r.max_speed
    run(r, road, RiderInput(accel=True), 1.0)
    assert r.x < -0.3     # right-hand curve pushes the bike to the left


def test_steering_needs_speed():
    road = flat_road()
    r = make_rider()
    run(r, road, RiderInput(right=True), 0.5)
    assert r.x == 0.0
    r.speed = MAX_SPEED * 0.5
    run(r, road, RiderInput(right=True), 0.5)
    assert r.x > 0.2


def test_crash_and_respawn():
    road = flat_road()
    r = make_rider()
    r.speed = r.max_speed
    r.x = 1.8
    assert physics.crash(None, r)
    assert r.state == "crashed"
    assert not physics.crash(None, r)      # can't crash twice
    run(r, road, RiderInput(accel=True), 3.0)
    assert r.state == "riding"
    assert abs(r.x) <= 0.8
    assert r.invuln > 0
