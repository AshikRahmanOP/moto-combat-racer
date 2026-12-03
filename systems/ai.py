"""Rival / police / autopilot brains.

think() runs at ~10 Hz and picks a target lateral position, a target speed and whether to fight.
control() runs every step and turns that into analogue steering + throttle (with centrifugal
feed-forward so riders hold their line through curves)."""
from settings import (AI_THINK_INTERVAL, CENTRIFUGAL, COMBAT_DZ, MAX_SPEED, RIDER_W,
                      SEGMENT_LENGTH)
from systems import combat

LINES = (-0.55, -0.2, 0.2, 0.55)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Brain:
    def __init__(self, rider, skill, aggression, rng, police=False, autopilot=False):
        self.r = rider
        self.skill = skill
        self.aggr = aggression
        self.rng = rng
        self.police = police
        self.autopilot = autopilot
        self.state = "race"
        self.state_t = 0.0
        self.calm_t = 0.0 if police else rng.uniform(2.0, 6.0)
        self.think_t = rng.uniform(0, AI_THINK_INTERVAL)
        self.home_x = rng.choice(LINES)
        self.target_x = rider.x
        self.target = None
        self.desired_speed = 0.0
        self.attack_wait = rng.uniform(0.3, 1.0)
        self.blocked = False
        self.fight_side = 1
        self.fight_time = 6.0
        self.wander_t = rng.uniform(3, 8)
        self.retreat = False
        self.chase_limit = rng.uniform(25.0, 35.0)

    # ------------------------------------------------------------------
    def _cruise_speed(self, world):
        r = self.r
        frac = (0.86 + 0.14 * self.skill) * world.rival_pace
        if self.autopilot:
            frac = 1.0
        speed = r.max_speed * frac
        # slow for sharp curves ahead (keep centrifugal push below steering authority)
        road = world.road
        worst = 0.0
        for k in range(0, 14, 2):
            worst = max(worst, abs(road.segment_at(r.z + k * SEGMENT_LENGTH).curve))
        if worst > 0.5:
            cap = 0.9 * r.bike["handling"] / (worst * CENTRIFUGAL) * MAX_SPEED
            speed = min(speed, cap)
        return speed

    def _pick_target(self, world):
        r = self.r
        if self.police:
            return world.player   # the cop always hunts the player (even while crashed)
        best, best_score = None, 0.0
        for o in world.riders:
            if o is r or o.state != "riding" or o.finished or o.is_police:
                continue
            dz = o.z - r.z
            if -700 < dz < 1100 and abs(o.x - r.x) < 1.1 and o.speed > MAX_SPEED * 0.25:
                score = (2.0 if o.is_player else 0.35) * (1.0 - abs(dz) / 1200)
                if self.autopilot and not o.is_player:
                    score = 1.0 - abs(dz) / 1200
                if score > best_score:
                    best, best_score = o, score
        return best

    def _avoid(self, world, want_x):
        r = self.r
        road = world.road
        if self.rng.random() < 0.06 * (1.0 - self.skill) and not self.autopilot:
            return want_x, False  # didn't notice: occasional mistakes make races lively
        look_t = 0.9 + 0.7 * self.skill
        threats = []
        for c in world.cars:
            d = road.wrap_dz(r.z, c.z)
            if d < -c.length * 0.5 or d > 5000:
                continue
            closing = r.speed - c.speed
            if d > 0 and closing <= 0:
                continue
            t = d / closing if closing > 1 else 0.0
            if t > look_t:
                continue
            threats.append(c)
        if not threats:
            return want_x, False

        def blocked(x):
            return any(abs(x - c.x) < c.half_w + RIDER_W * 0.65 for c in threats)

        if not blocked(want_x):
            return want_x, False
        cands = (want_x, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, r.x - 0.35, r.x + 0.35, -0.92, 0.92)
        free = [x for x in cands if abs(x) <= 0.95 and not blocked(x)]
        if free:
            return min(free, key=lambda x: abs(x - r.x) + 0.3 * abs(x - want_x)), False
        return r.x, True

    def think(self, world):
        r = self.r
        self.state_t += AI_THINK_INTERVAL
        if r.finished:
            self.state = "cruise"
            self.target_x = clamp(r.x, -0.6, 0.6)
            self.desired_speed = r.max_speed * 0.55
            self.blocked = False
            return

        if self.calm_t > 0:
            self.calm_t -= AI_THINK_INTERVAL

        target = self._pick_target(world)
        aggr = self.aggr * world.rival_aggression
        # no brawling on the start line: wait until the pack is moving
        can_fight = self.police or (world.time > 6.0 and r.speed > MAX_SPEED * 0.3)
        if self.police and self.state_t > self.chase_limit and not self.retreat:
            self.retreat = True   # the cop gives up the chase and drops back
            self.state = "race"
            self.target = None
        if self.retreat:
            p = world.player
            self.target_x = clamp(r.x, -0.6, 0.6)
            self.desired_speed = max(0.0, p.speed * 0.7)
            self.blocked = False
            return
        if self.autopilot:
            target = None   # autopilot never chases fights; it punches whoever is alongside (see control)
        if self.state == "race":
            chance = aggr * (0.06 if (target is not None and target.is_player) else 0.025)
            if target is not None and can_fight and self.calm_t <= 0 and (self.police or self.rng.random() < chance):
                self.state = "fight"
                self.state_t = 0.0
                self.target = target
                self.fight_time = self.rng.uniform(3.0, 7.0) * (0.7 + 0.5 * aggr)
                self.fight_side = 1 if r.x >= target.x else -1
        elif self.state == "fight":
            t = self.target
            if self.police:
                lost = t is None or t.finished
            else:
                lost = (t is None or t.state != "riding" or abs(t.z - r.z) > 2200 or t.finished)
            if lost or (self.state_t > self.fight_time and not self.police):
                self.state = "race"
                self.target = None
                self.calm_t = self.rng.uniform(3.0, 8.0) * max(0.3, 1.4 - aggr)
                if self.police and t is not None and t.state != "riding":
                    self.calm_t = 0.5

        cruise = self._cruise_speed(world)
        if self.state == "fight" and self.target is not None:
            t = self.target
            if abs(t.x - r.x) > 0.6:
                self.fight_side = 1 if r.x >= t.x else -1
            want_x = clamp(t.x + self.fight_side * 0.28, -0.9, 0.9)
            if abs(want_x - t.x) < 0.2:  # pinned at the edge: switch sides
                self.fight_side = -self.fight_side
                want_x = clamp(t.x + self.fight_side * 0.28, -0.9, 0.9)
            dz = t.z - r.z
            speed = t.speed + clamp(dz * 2.2, -MAX_SPEED * 0.18, MAX_SPEED * 0.18)
            top = r.max_speed * (1.04 if self.police else 1.0)
            self.desired_speed = clamp(speed, 0.0, top)
        else:
            self.wander_t -= AI_THINK_INTERVAL
            if self.wander_t <= 0:
                self.home_x = self.rng.choice(LINES)
                self.wander_t = self.rng.uniform(4, 10)
            want_x = self.home_x
            self.desired_speed = cruise
        if not self.police:
            self.desired_speed = min(self.desired_speed, cruise * 1.05)
        self.target_x, self.blocked = self._avoid(world, want_x)

    # ------------------------------------------------------------------
    def control(self, world, dt):
        r = self.r
        inp = r.input
        inp.accel = inp.brake = inp.left = inp.right = False
        inp.steer = 0.0
        self.think_t -= dt
        if self.think_t <= 0:
            self.think_t += AI_THINK_INTERVAL
            self.think(world)
        if world.phase == "countdown" or r.state != "riding":
            return
        seg = world.road.segment_at(r.z)
        err = self.target_x - r.x
        ff = r.speed_pct * seg.curve * CENTRIFUGAL / r.bike["handling"]
        steer = err / 0.12 + ff
        if abs(err) < 0.012 and abs(ff) < 0.05:
            steer = 0.0
        inp.steer = clamp(steer, -1.0, 1.0)
        if self.blocked:
            inp.brake = r.speed > MAX_SPEED * 0.15
        elif r.speed < self.desired_speed - 60:
            inp.accel = True
        elif r.speed > self.desired_speed + 500:
            inp.brake = True

        # attacking
        if self.autopilot:
            if r.attack is None and not r.finished and world.phase == "race":
                t = combat.nearest_target(world, r, COMBAT_DZ * 0.85, 0.5 if r.weapon else 0.42)
                if t is not None and abs(t.x - r.x) > 0.1:
                    self.attack_wait -= dt
                    if self.attack_wait <= 0:
                        kind = "punch" if (r.weapon or self.rng.random() < 0.55) else "kick"
                        combat.start_attack(r, kind, 1 if t.x > r.x else -1)
                        self.attack_wait = self.rng.uniform(0.25, 0.6)
            return
        if self.state != "fight" or self.target is None or r.attack is not None or r.finished or self.retreat:
            return
        t = self.target
        if t.state != "riding" or world.phase != "race":
            return
        dz = abs(t.z - r.z)
        dx = t.x - r.x
        reach = 0.58 if r.weapon else 0.46
        if dz < COMBAT_DZ * 0.85 and 0.1 < abs(dx) < reach * 0.92:
            self.attack_wait -= dt
            if self.attack_wait <= 0:
                kind = "punch" if (r.weapon or self.rng.random() < 0.6) else "kick"
                combat.start_attack(r, kind, 1 if dx > 0 else -1)
                aggr = self.aggr * world.rival_aggression
                if self.autopilot:
                    self.attack_wait = self.rng.uniform(0.3, 0.7)
                else:
                    self.attack_wait = self.rng.uniform(0.6, 1.5) * (1.5 - 0.7 * min(1.0, aggr))
                    if self.police:
                        self.attack_wait *= 1.3
