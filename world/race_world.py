"""RaceWorld: all simulation state for one race + the fixed-step update that runs the systems."""
import random

from core import data
from entities.rider import Rider
from gfx.sprites import player_scheme
from settings import (COUNTDOWN, MAX_SPEED, PLAYER_Z, RUBBER_BAND_MAX, RUBBER_BAND_RANGE,
                      SEGMENT_LENGTH)
from systems import ai, collision, combat, physics, traffic
from world.track_loader import build_road, start_z

DIFFICULTY = {
    "easy": {"pace": 0.95, "damage": 0.65, "aggression": 0.75, "bike": 0.7},
    "normal": {"pace": 1.0, "damage": 0.85, "aggression": 1.0, "bike": 1.0},
    "hard": {"pace": 1.04, "damage": 1.1, "aggression": 1.25, "bike": 1.15},
}
POLICE_BIKE = {"id": "police", "name": "Interceptor", "max_speed": 1.0, "accel": 1.35, "handling": 1.1,
               "durability": 200, "power": 1.1}
PAR_BIKE = (0, 0, 1, 1, 2)          # expected bike index per track difficulty 1..5 (level 1)
GRID_X = (-0.5, 0.0, 0.5)
GRID_ROW_GAP = 2.2 * SEGMENT_LENGTH
PLAYER_SLOT = 7


def fmt_time(t):
    if t is None:
        return "--:--.--"
    m = int(t // 60)
    s = t - m * 60
    return f"{m}:{s:05.2f}"


class RaceWorld:
    def __init__(self, track, lib, player_bike, *, level=1, difficulty="normal", rubber_band=True,
                 condition=100.0, seed=None, autopilot=False):
        self.track = track
        self.lib = lib
        self.rng = random.Random(seed if seed is not None else random.randrange(1 << 30))
        self.road = build_road(track)
        self.colliders = collision.build_colliders(self.road, lib)
        self.level = level
        self.difficulty = difficulty if difficulty in DIFFICULTY else "normal"
        diff = DIFFICULTY[self.difficulty]
        self.rival_pace = diff["pace"]
        self.rival_aggression = diff["aggression"]
        self.damage_to_player = diff["damage"]
        self.bike_damage = diff["bike"]
        self.rubber_band = rubber_band
        self.events = []
        self.phase = "countdown"     # countdown -> race -> outro/fail -> done
        self.countdown = COUNTDOWN
        self.time = 0.0
        self.laps = int(track.get("laps", 1))
        self.start_z = start_z()
        self.finish_z = self.start_z + self.laps * self.road.length
        self.condition = float(condition)
        self.fail_reason = None
        self.end_t = 0.0
        self.finish_order = []
        self.ko_bonus = 0
        self.player_place = None

        # --- riders -----------------------------------------------------------
        self.player = Rider("YOU", player_scheme(player_bike.get("color", (255, 120, 0))), player_bike,
                            hp=100, is_player=True, number=1)
        if autopilot:
            self.player.ai = ai.Brain(self.player, 0.95, 0.7, random.Random(99), autopilot=True)
        self.riders = [self.player]
        pool = list(data.riders())
        picks = self.rng.sample(pool, min(int(track.get("rivals", 8)), len(pool)))
        # "par" bike for this track/level; rider tier 0/1/2 rides one below / at / above par
        par = PAR_BIKE[max(0, min(4, int(track.get("difficulty", 1)) - 1))] + (level - 1)
        bikes = data.bikes()
        for i, spec in enumerate(picks):
            tier = max(0, min(len(bikes) - 1, par + spec.get("tier", 1) - 1))
            hp = spec.get("hp", 100) * (1 + 0.1 * (level - 1))
            r = Rider(spec["name"], spec["scheme"], bikes[tier], hp=hp, number=i + 2)
            if spec.get("weapon") and self.rng.random() < spec.get("weapon_chance", 0):
                r.weapon = spec["weapon"]
            skill = min(0.98, spec.get("skill", 0.7) + 0.05 * (level - 1)
                        + 0.02 * (int(track.get("difficulty", 1)) - 1))
            r.ai = ai.Brain(r, skill, spec.get("aggression", 0.5), random.Random(self.rng.random()))
            self.riders.append(r)
        slots = list(range(len(self.riders)))
        slots.remove(PLAYER_SLOT if PLAYER_SLOT < len(slots) else slots[-1])
        order = [PLAYER_SLOT if PLAYER_SLOT < len(self.riders) else len(self.riders) - 1] + slots
        for r, slot in zip(self.riders, order):
            row, col = divmod(slot, 3)
            r.z = r.prev_z = self.start_z - (row + 1) * GRID_ROW_GAP
            r.x = GRID_X[col]
        self.standings = list(self.riders)

        # --- traffic & police -------------------------------------------------------
        clear = (self.start_z - 35 * SEGMENT_LENGTH, self.start_z + 45 * SEGMENT_LENGTH)
        self.cars = traffic.spawn_traffic(self, track, self.rng, keep_clear=clear)
        self.has_police = bool(track.get("police", False))
        self.cop = None
        self.cop_next = self.start_z + self.road.length * self.rng.uniform(0.15, 0.3) if self.has_police else None
        self.busted_t = 0.0

    # ------------------------------------------------------------------ events
    def emit(self, event_type, **kw):
        self.events.append((event_type, kw))

    def drain_events(self):
        ev = self.events
        self.events = []
        return ev

    def on_crash(self, r, cause):
        self.emit("crash", rider=r, cause=cause)

    def damage_bike(self, r, amount):
        if not r.is_player or self.phase == "done" or self.fail_reason:
            return
        self.condition -= amount * self.bike_damage * 100.0 / r.bike.get("durability", 100)
        if self.condition <= 0:
            self.condition = 0.0
            self._fail("wrecked")

    def _fail(self, reason):
        if self.fail_reason or self.phase in ("outro", "done"):
            return
        self.fail_reason = reason
        self.phase = "fail"
        self.end_t = 3.0
        self.emit(reason)

    # ------------------------------------------------------------------ queries
    @property
    def rivals(self):
        return [r for r in self.riders if not r.is_player and not r.is_police]

    def progress(self, r):
        return max(0.0, min(1.0, (r.z - self.start_z) / (self.finish_z - self.start_z)))

    def position_of(self, r):
        racers = [x for x in self.standings if not x.is_police]
        return racers.index(r) + 1 if r in racers else len(racers)

    def racer_count(self):
        return len([r for r in self.riders if not r.is_police])

    def _standing_key(self, r):
        if r.finished:
            return (0, r.finish_time)
        if r.knocked_out:
            return (2, -r.z)
        return (1, -r.z)

    # ------------------------------------------------------------------ update
    def update(self, dt):
        if self.phase == "done":
            return
        if self.phase == "countdown":
            prev = self.countdown
            self.countdown -= dt
            if int(prev) != int(self.countdown) and self.countdown > 0:
                self.emit("count", n=int(prev))
            if self.countdown <= 0:
                self.phase = "race"
                self.emit("go")
        else:
            self.time += dt
        frozen = self.phase == "countdown"
        p = self.player

        if self.rubber_band:
            for r in self.riders:
                if r.is_player or r.is_police:
                    continue
                gap = (p.z - r.z) / RUBBER_BAND_RANGE
                r.speed_mult = 1.0 + max(-1.0, min(1.0, gap)) * RUBBER_BAND_MAX
        if p.finished and p.ai is None:
            # outro: coast to a stop in the middle of the road
            p.input.accel = False
            p.input.brake = p.speed > MAX_SPEED * 0.4
            p.input.left = p.input.right = False
            p.input.steer = max(-1.0, min(1.0, -p.x * 3))

        for r in self.riders:
            if r.ai is not None:
                r.ai.control(self, dt)
        for r in self.riders:
            physics.update_rider(r, self.road, dt, frozen)
        traffic.update(self, dt)
        collision.update(self, dt)
        combat.update(self, dt)
        for r in self.riders:
            r.input.punch = r.input.kick = False
        self._police(dt)
        self._race_rules(dt)

    def _cop_mult(self):
        """The cop is always a little faster than the player's bike - you can't simply outrun it."""
        return self.player.bike["max_speed"] * 1.08 / POLICE_BIKE["max_speed"]

    def _police(self, dt):
        if not self.has_police or self.phase not in ("race",):
            return
        p = self.player
        if self.cop is None and self.cop_next is not None and p.z > self.cop_next:
            cop = Rider("POLICE", "police", POLICE_BIKE, hp=110)
            cop.is_police = True
            cop.z = cop.prev_z = p.z - PLAYER_Z - 400
            cop.x = max(-0.8, min(0.8, p.x + (0.45 if p.x < 0.3 else -0.45)))
            cop.speed = p.speed
            cop.speed_mult = self._cop_mult()
            cop.ai = ai.Brain(cop, 0.95, 1.0, random.Random(self.rng.random()), police=True)
            self.cop = cop
            self.cop_next = None
            self.riders.append(cop)
            self.emit("police")
            return
        cop = self.cop
        if cop is None:
            return
        cop.speed_mult = self._cop_mult()
        if cop.state == "out" or cop.z < p.z - 6000:
            # cop lost or knocked out: remove once well behind, maybe schedule another
            if abs(cop.z - p.z) > 3000 or cop.z < p.z - 6000:
                self.riders.remove(cop)
                self.cop = None
                remaining = self.finish_z - p.z
                if remaining > self.road.length * 0.3:
                    self.cop_next = p.z + self.road.length * self.rng.uniform(0.2, 0.3)
            return
        near = abs(cop.z - p.z) < 450 and cop.state == "riding"
        if near and (p.state == "crashed" or p.speed < MAX_SPEED * 0.08):
            self.busted_t += dt
            if self.busted_t > (0.6 if p.state == "crashed" else 2.0):
                self._fail("busted")
        else:
            self.busted_t = max(0.0, self.busted_t - dt)

    def _race_rules(self, dt):
        for r in self.riders:
            if r.is_police or r.finished or r.knocked_out:
                continue
            if r.z >= self.finish_z:
                r.finished = True
                r.finish_time = self.time
                self.finish_order.append(r)
                if r.ai is not None:
                    r.ai.state = "cruise"
                if r.is_player and self.phase == "race":
                    self.player_place = len(self.finish_order)
                    self.phase = "outro"
                    self.end_t = 3.5
                    if p_ai := self.player.ai:
                        p_ai.state = "cruise"
                    self.emit("finish", place=self.player_place)
        self.standings.sort(key=self._standing_key)
        if self.phase in ("outro", "fail"):
            self.end_t -= dt
            if self.end_t <= 0:
                self.phase = "done"

    # ------------------------------------------------------------------ results
    def results(self):
        """Final classification. Unfinished riders get a projected finishing time."""
        rows = []
        for r in self.riders:
            if r.is_police:
                continue
            if r.finished:
                t, status = r.finish_time, fmt_time(r.finish_time)
            elif r.knocked_out:
                t, status = 1e9 + (self.finish_z - r.z), "KO"
            elif r.is_player and self.fail_reason:
                t, status = 2e9, self.fail_reason.upper()
            else:
                avg = max(MAX_SPEED * 0.3, r.max_speed * 0.85)
                t = self.time + (self.finish_z - r.z) / avg
                status = fmt_time(t)
            rows.append({"rider": r, "name": r.name, "time": t, "status": status, "is_player": r.is_player,
                         "kos": r.kos})
        rows.sort(key=lambda row: row["time"])
        for i, row in enumerate(rows):
            row["place"] = i + 1
        player_row = next(row for row in rows if row["is_player"])
        place = None if self.fail_reason else player_row["place"]
        return {"rows": rows, "place": place, "fail": self.fail_reason, "time": self.player.finish_time,
                "kos": self.player.kos, "condition": self.condition}
