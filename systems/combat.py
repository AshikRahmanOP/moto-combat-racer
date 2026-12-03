"""Melee combat while riding: punch / kick / weapon with windup-active-recovery phases."""
from core import data
from settings import COMBAT_DZ, KO_BONUS, KO_RESPAWN_TIME
from systems.physics import crash

REGEN_DELAY = 4.0
REGEN_RATE = 4.0
RIVAL_VS_RIVAL = 0.6      # rivals hurt each other less, so the pack isn't wiped out by itself


def phase_of(spec, t):
    if t < spec["windup"]:
        return "windup"
    if t < spec["windup"] + spec["active"]:
        return "active"
    if t < spec["windup"] + spec["active"] + spec["recovery"]:
        return "recovery"
    return None


def start_attack(r, kind, side):
    if r.state != "riding" or r.attack is not None or r.attack_cd > 0:
        return False
    if kind == "punch" and r.weapon:
        kind = "weapon"
    r.attack = kind
    r.attack_side = -1 if side < 0 else 1
    r.attack_t = 0.0
    r.attack_phase = "windup"
    r.attack_hits.clear()
    return True


def nearest_target(world, r, max_dz=COMBAT_DZ * 1.6, max_dx=0.9):
    best, best_d = None, 1e9
    for o in world.riders:
        if o is r or o.state != "riding":
            continue
        dz = abs(o.z - r.z)
        dx = abs(o.x - r.x)
        if dz < max_dz and dx < max_dx:
            d = dz / COMBAT_DZ + dx
            if d < best_d:
                best, best_d = o, d
    return best


def choose_side(world, r, inp):
    if inp.left and not inp.right:
        return -1
    if inp.right and not inp.left:
        return 1
    t = nearest_target(world, r)
    if t is not None:
        return -1 if t.x < r.x else 1
    return 1


def _apply_hit(world, attacker, target, kind, spec):
    dmg = spec["damage"] * attacker.bike.get("power", 1.0)
    if target.is_player:
        dmg *= world.damage_to_player
    elif not attacker.is_player:
        dmg *= RIVAL_VS_RIVAL
    blocked = (target.attack is not None and target.attack_phase in ("windup", "active")
               and target.attack_side == -attacker.attack_side)
    if blocked:
        dmg *= 0.5
    target.hp -= dmg
    target.flash = 0.18
    target.since_hit = 0.0
    target.x += spec["push"] * attacker.attack_side
    target.speed *= 0.97
    attacker.hits_landed += 1
    attacker.attack_hits.add(id(target))
    stolen = False
    if kind == "kick" and target.weapon and attacker.weapon is None and world.rng.random() < 0.4:
        attacker.weapon, target.weapon = target.weapon, None
        stolen = True
    if target.is_player:
        world.damage_bike(target, dmg * spec.get("durability", 0.1))
    world.emit("hit", attacker=attacker, target=target, kind=kind, damage=dmg, blocked=blocked)
    if stolen:
        world.emit("steal", attacker=attacker, target=target, weapon=attacker.weapon)
    if target.hp <= 0:
        knockout(world, target, attacker)


def knockout(world, target, attacker=None):
    target.hp = 0
    if target.is_player:
        target.respawn_hp = target.max_hp * 0.6
        target.invuln = 0.0
        crash(world, target, KO_RESPAWN_TIME, cause="ko")
        world.damage_bike(target, 6)
    else:
        target.invuln = 0.0
        if crash(world, target, KO_RESPAWN_TIME, cause="ko"):
            target.state = "out"
            target.knocked_out = True
    if attacker is not None:
        attacker.kos += 1
    world.emit("ko", attacker=attacker, target=target,
               bonus=KO_BONUS if attacker is not None and attacker.is_player and not target.is_police else 0)


def update(world, dt):
    specs = data.attacks()
    riders = world.riders
    for r in riders:
        if r.attack_cd > 0:
            r.attack_cd -= dt
        r.since_hit += dt
        if r.state == "riding" and r.since_hit > REGEN_DELAY and r.hp < r.max_hp:
            r.hp = min(r.max_hp, r.hp + REGEN_RATE * dt)
        if r.state != "riding":
            continue
        inp = r.input
        if world.phase in ("race", "outro") and not r.finished:
            if inp.punch:
                start_attack(r, "punch", choose_side(world, r, inp))
            elif inp.kick:
                start_attack(r, "kick", choose_side(world, r, inp))
        if r.attack is None:
            continue
        spec = specs[r.attack]
        r.attack_t += dt
        r.attack_phase = phase_of(spec, r.attack_t)
        if r.attack_phase is None:
            r.attack = None
            r.attack_cd = 0.06
            continue
        if r.attack_phase == "windup" and r.attack_t <= dt:
            world.emit("swing", rider=r, kind=r.attack)
        if r.attack_phase != "active":
            continue
        for t in riders:
            if t is r or t.state != "riding" or id(t) in r.attack_hits or t.invuln > 0:
                continue
            if abs(t.z - r.z) > COMBAT_DZ:
                continue
            dx = (t.x - r.x) * r.attack_side
            if 0.04 < dx < spec["reach"]:
                _apply_hit(world, r, t, r.attack, spec)
