"""Rider entity (player, rivals and police share this class; logic lives in systems/)."""
from core.input import RiderInput
from gfx.sprites import flashed
from settings import MAX_SPEED


class Rider:
    def __init__(self, name, scheme, bike, hp=100, is_player=False, number=None):
        self.name = name
        self.scheme = scheme
        self.bike = bike                  # dict from bikes.json
        self.number = number
        self.is_player = is_player
        self.is_police = False
        # motion
        self.z = 0.0
        self.prev_z = 0.0
        self.x = 0.0
        self.speed = 0.0
        self.speed_mult = 1.0             # rubber band / difficulty
        self.steer = 0.0                  # last applied steering (-1..1)
        # health
        self.max_hp = float(hp)
        self.hp = float(hp)
        self.since_hit = 99.0
        self.respawn_hp = None
        # state: riding | crashed | out
        self.state = "riding"
        self.crash_t = 0.0
        self.crash_total = 0.0
        self.invuln = 0.0
        self.knocked_out = False
        # combat
        self.attack = None
        self.attack_side = 1
        self.attack_t = 0.0
        self.attack_phase = None
        self.attack_hits = set()
        self.attack_cd = 0.0
        self.weapon = None
        self.flash = 0.0
        self.kos = 0
        self.hits_landed = 0
        # race
        self.finished = False
        self.finish_time = None
        self.ai = None
        self.input = RiderInput()
        self.anim = 0.0
        self.offroad_t = 0.0

    # ------------------------------------------------------------------
    @property
    def max_speed(self):
        return MAX_SPEED * self.bike["max_speed"] * self.speed_mult

    @property
    def riding(self):
        return self.state == "riding"

    @property
    def speed_pct(self):
        return self.speed / MAX_SPEED

    def pose(self):
        if self.state in ("crashed", "out"):
            if self.speed > 300:
                return "crash_a" if int(self.anim * 8) % 2 == 0 else "crash_b"
            return "crash_b"
        if self.attack and self.attack_phase in ("windup", "active"):
            side = "l" if self.attack_side < 0 else "r"
            return f"{self.attack}_{side}"
        if self.steer < -0.3 and self.speed > 200:
            return "lean_l"
        if self.steer > 0.3 and self.speed > 200:
            return "lean_r"
        return "straight"

    def sprite(self, lib):
        siren = 0
        if self.is_police:
            siren = 1 if int(self.anim * 6) % 2 == 0 else 2
        spr = lib.rider(self.scheme, self.pose(), self.weapon if self.state == "riding" else None,
                        siren, self.number)
        if self.flash > 0 and int(self.flash * 40) % 2 == 0:
            return flashed(spr)
        if self.invuln > 0 and self.state == "riding" and int(self.invuln * 12) % 2 == 0:
            return flashed(spr)
        return spr
