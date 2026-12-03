from settings import STEP
from systems import combat


def setup_pair(world):
    p = world.player
    rival = world.rivals[0]
    world.phase = "race"
    for r in world.riders:
        r.z = 10000 + 5000 * world.riders.index(r)  # spread everyone out
    p.z = rival.z = 50000
    p.x, rival.x = 0.0, 0.3
    p.speed = rival.speed = 5000
    rival.weapon = None
    rival.ai = None
    return p, rival


def step(world, n=1):
    for _ in range(n):
        combat.update(world, STEP)
        for r in world.riders:
            r.input.punch = r.input.kick = False


def test_punch_hits_once(world):
    p, rival = setup_pair(world)
    hp0 = rival.hp
    assert combat.start_attack(p, "punch", 1)
    step(world, 40)
    assert rival.hp < hp0
    hits = [e for e in world.drain_events() if e[0] == "hit"]
    assert len(hits) == 1
    assert p.attack is None


def test_punch_wrong_side_misses(world):
    p, rival = setup_pair(world)
    hp0 = rival.hp
    combat.start_attack(p, "punch", -1)
    step(world, 40)
    assert rival.hp == hp0


def test_out_of_reach_misses(world):
    p, rival = setup_pair(world)
    rival.x = 0.9
    hp0 = rival.hp
    combat.start_attack(p, "kick", 1)
    step(world, 40)
    assert rival.hp == hp0


def test_kick_pushes_target(world):
    p, rival = setup_pair(world)
    x0 = rival.x
    combat.start_attack(p, "kick", 1)
    step(world, 40)
    assert rival.x > x0 + 0.2


def test_knockout_removes_rival(world):
    p, rival = setup_pair(world)
    rival.hp = 1
    combat.start_attack(p, "punch", 1)
    step(world, 40)
    assert rival.state == "out"
    assert rival.knocked_out
    assert p.kos == 1
    kos = [e for e in world.drain_events() if e[0] == "ko"]
    assert kos and kos[0][1]["bonus"] > 0


def test_player_ko_respawns(world):
    p, rival = setup_pair(world)
    p.hp = 1
    combat.start_attack(rival, "punch", -1)
    step(world, 40)
    assert p.state == "crashed"
    assert p.respawn_hp is not None


def test_weapon_replaces_punch_and_hits_harder(world):
    p, rival = setup_pair(world)
    p.weapon = "pipe"
    hp0 = rival.hp
    combat.start_attack(p, "punch", 1)
    assert p.attack == "weapon"
    step(world, 40)
    assert hp0 - rival.hp >= 14


def test_auto_side_choice(world):
    from core.input import RiderInput
    p, rival = setup_pair(world)
    rival.x = -0.3
    assert combat.choose_side(world, p, RiderInput()) == -1
    assert combat.choose_side(world, p, RiderInput(right=True)) == 1


def test_no_attack_while_crashed(world):
    p, rival = setup_pair(world)
    p.state = "crashed"
    assert not combat.start_attack(p, "punch", 1)
