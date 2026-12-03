"""Civilian traffic cars. Two left lanes = oncoming, two right lanes = same direction."""
from gfx.sprites import CAR_KINDS
from settings import ROAD_WIDTH

LANE_X = (-0.75, -0.25, 0.25, 0.75)
ONCOMING_LANES = (0, 1)
SAME_DIR_LANES = (2, 3)


class Car:
    def __init__(self, kind, color, z, lane, speed, oncoming):
        self.kind = kind
        self.color = color
        self.z = z
        self.prev_z = z
        self.lane = lane
        self.x = LANE_X[lane]
        self.target_x = self.x
        self.speed = speed              # negative when oncoming
        self.cruise = speed
        self.oncoming = oncoming
        spec = CAR_KINDS[kind]
        self.length = spec["length"]
        self.half_w = spec["world_w"] / ROAD_WIDTH * 0.5 * 0.86   # collision half-width (x units)
        self.honk_cd = 0.0
        self.lane_cd = 0.0
        self.passed_player = False

    def sprite(self, lib):
        return lib.car(self.kind, self.color, self.oncoming)
