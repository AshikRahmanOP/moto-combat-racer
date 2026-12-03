"""Chase camera that follows a rider, with screen shake."""
import random

from settings import CAMERA_HEIGHT, PLAYER_Z, ROAD_WIDTH


class Camera:
    def __init__(self):
        self.z = 0.0
        self.x = 0.0
        self.y = CAMERA_HEIGHT
        self.shake_t = 0.0
        self.shake_dur = 0.0
        self.shake_mag = 0.0
        self.ox = 0.0
        self.oy = 0.0
        self._rng = random.Random(3)

    def shake(self, magnitude, duration=0.25):
        if magnitude >= self.shake_mag * (self.shake_t / self.shake_dur if self.shake_dur else 0):
            self.shake_mag = magnitude
            self.shake_t = self.shake_dur = duration

    def follow(self, target, road, dt):
        self.z = target.z - PLAYER_Z
        self.x = target.x * ROAD_WIDTH
        self.y = road.height_at(target.z) + CAMERA_HEIGHT
        if self.shake_t > 0:
            self.shake_t = max(0.0, self.shake_t - dt)
            k = self.shake_mag * (self.shake_t / self.shake_dur)
            self.ox = self._rng.uniform(-1, 1) * k * 60
            self.oy = self._rng.uniform(-1, 1) * k * 30
        else:
            self.ox = self.oy = 0.0
            self.shake_mag = 0.0

    @property
    def render_x(self):
        return self.x + self.ox

    @property
    def render_y(self):
        return self.y + self.oy
