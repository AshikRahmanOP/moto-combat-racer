"""Tiny offline synthesizer. Generates every sound effect and music loop as 16-bit mono WAV.

Used by tools/make_audio.py (pre-generates into assets/) and, as a fallback, at runtime into the
user cache folder. Pure Python (no numpy) so it works everywhere the game runs.
"""
import array
import math
import os
import random
import wave

SR = 22050
TAU = 2 * math.pi
ENGINE_FREQS = (35, 50, 60, 75, 85, 100, 110, 125)


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def lowpass(xs, cutoff):
    a = 1.0 - math.exp(-TAU * cutoff / SR)
    y = 0.0
    out = []
    ap = out.append
    for x in xs:
        y += a * (x - y)
        ap(y)
    return out


def highpass(xs, cutoff):
    lp = lowpass(xs, cutoff)
    return [x - l for x, l in zip(xs, lp)]


def write_wav(path, samples, peak=0.89):
    m = max(1e-6, max(abs(s) for s in samples))
    g = peak / m
    data = array.array("h", (int(max(-1.0, min(1.0, s * g)) * 32767) for s in samples))
    if data.itemsize != 2:
        raise RuntimeError("unexpected sample size")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def _n(sec):
    return int(sec * SR)


def _noise(rng, n):
    u = rng.uniform
    return [u(-1.0, 1.0) for _ in range(n)]


# ----------------------------------------------------------------------------- SFX
def sfx_punch():
    rng = random.Random(1)
    n = _n(0.17)
    nz = lowpass(_noise(rng, n), 2500)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 150 - 380 * t
        ph += TAU * max(40.0, f) / SR
        out.append(0.9 * math.sin(ph) * math.exp(-t * 26) + 0.8 * nz[i] * math.exp(-t * 45))
    return out


def sfx_kick():
    rng = random.Random(2)
    n = _n(0.26)
    nz = lowpass(_noise(rng, n), 1500)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        ph += TAU * max(35.0, 110 - 260 * t) / SR
        out.append(1.0 * math.sin(ph) * math.exp(-t * 16) + 0.6 * nz[i] * math.exp(-t * 30))
    return out


def sfx_weapon():
    rng = random.Random(3)
    n = _n(0.5)
    nz = highpass(_noise(rng, n), 2000)
    partials = ((523, 1.0, 9), (1187, 0.6, 12), (1840, 0.45, 16), (2650, 0.3, 20), (3410, 0.2, 26))
    out = []
    for i in range(n):
        t = i / SR
        v = sum(a * math.sin(TAU * f * t) * math.exp(-t * d) for f, a, d in partials)
        out.append(0.6 * v + 0.7 * nz[i] * math.exp(-t * 60))
    return out


def sfx_swing():
    rng = random.Random(4)
    n = _n(0.2)
    nz = lowpass(highpass(_noise(rng, n), 600), 3000)
    return [nz[i] * math.sin(math.pi * i / n) ** 2 for i in range(n)]


def sfx_crash():
    rng = random.Random(5)
    n = _n(1.2)
    rumble = lowpass(_noise(rng, n), 300)
    scrape = highpass(_noise(rng, n), 1800)
    out = []
    for i in range(n):
        t = i / SR
        crack = 1.0 if rng.random() < 0.004 * math.exp(-t * 3) else 0.0
        v = 1.4 * rumble[i] * math.exp(-t * 3.0) + 0.5 * scrape[i] * math.exp(-t * 2.2) * (0.6 + 0.4 * math.sin(t * 60))
        out.append(v + crack * rng.uniform(-1, 1))
    return lowpass(out, 6000)


def sfx_car_crash():
    rng = random.Random(6)
    n = _n(1.4)
    base = sfx_crash()
    glass = highpass(_noise(rng, n), 4000)
    out = []
    for i in range(n):
        t = i / SR
        b = base[i] if i < len(base) else 0.0
        g = glass[i] * (math.exp(-t * 4) if rng.random() < 0.35 else 0.0)
        thump = math.sin(TAU * 55 * t) * math.exp(-t * 9)
        out.append(b + 0.5 * g + 0.9 * thump)
    return out


def sfx_bump():
    rng = random.Random(7)
    n = _n(0.13)
    nz = lowpass(_noise(rng, n), 900)
    return [(0.8 * math.sin(TAU * 70 * i / SR) + 0.6 * nz[i]) * math.exp(-i / SR * 30) for i in range(n)]


def sfx_whoosh():
    rng = random.Random(8)
    n = _n(0.7)
    raw = _noise(rng, n)
    out = []
    y = 0.0
    for i in range(n):
        t = i / n
        cutoff = 2600 - 2000 * t
        a = 1.0 - math.exp(-TAU * cutoff / SR)
        y += a * (raw[i] - y)
        out.append(y * math.sin(math.pi * t) ** 1.5)
    return out


def _tone(freqs, sec, wave_kind="sq", decay=0.0, vol=1.0, duty=0.5, attack=0.005, release=0.03):
    n = _n(sec)
    out = [0.0] * n
    for f in freqs:
        period = SR / f
        for i in range(n):
            ph = (i % period) / period
            if wave_kind == "sq":
                v = 1.0 if ph < duty else -1.0
            elif wave_kind == "tri":
                v = 4.0 * abs(ph - 0.5) - 1.0
            elif wave_kind == "saw":
                v = 2.0 * ph - 1.0
            else:
                v = math.sin(TAU * ph)
            t = i / SR
            env = min(1.0, t / attack) * math.exp(-t * decay) * min(1.0, (sec - t) / release)
            out[i] += v * env * vol
    return out


def sfx_honk():
    return lowpass(_tone((392, 494), 0.45, "sq", 0.5, 0.5, 0.5, 0.01, 0.05), 2200)


def sfx_count():
    return lowpass(_tone((660,), 0.2, "sq", 4, 0.6, 0.5), 4000)


def sfx_go():
    return lowpass(_tone((990,), 0.55, "sq", 2, 0.6, 0.5), 5000)


def sfx_menu_move():
    return _tone((1200,), 0.05, "tri", 30, 0.6)


def sfx_menu_select():
    return _tone((880,), 0.07, "sq", 10, 0.4, 0.25) + _tone((1320,), 0.1, "sq", 10, 0.4, 0.25)


def sfx_menu_back():
    return _tone((600,), 0.06, "tri", 10, 0.6) + _tone((400,), 0.08, "tri", 10, 0.6)


def sfx_cash():
    out = []
    for f in (988, 1319, 1976):
        out += _tone((f,), 0.09, "sq", 12, 0.35, 0.25)
    return out + _tone((1976,), 0.25, "tri", 8, 0.4)


def sfx_ko():
    n = _n(0.8)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 420 * math.exp(-t * 2.6) + 50
        ph += TAU * f / SR
        v = (2 * ((ph / TAU) % 1.0) - 1.0)
        out.append(v * min(1.0, t / 0.01) * math.exp(-t * 2.5))
    return lowpass(out, 2500)


def sfx_steal():
    n = _n(0.32)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        ph += TAU * (500 + 2400 * t) / SR
        out.append((1.0 if math.sin(ph) > 0 else -1.0) * 0.4 * (1 - t / 0.32))
    return lowpass(out, 5000)


def sfx_finish():
    out = []
    for m in (60, 64, 67, 72):
        out += _tone((note(m + 12),), 0.13, "sq", 6, 0.35, 0.25)
    out += [a + b for a, b in zip(_tone((note(84),), 0.9, "sq", 2.5, 0.35, 0.25),
                                  _tone((note(76), note(79)), 0.9, "tri", 2.5, 0.35))]
    return out


def sfx_fail():
    out = []
    for m, d in ((67, 0.3), (66, 0.3), (65, 0.3), (64, 0.9)):
        tone = _tone((note(m - 12),), d, "saw", 1.5, 0.5)
        out += lowpass(tone, 1400)
    return out


def sfx_siren():
    # hi-lo two-tone, both tones have an integer number of cycles -> seamless loop
    return lowpass(_tone((950,), 0.4, "tri", 0, 0.5, attack=0.002, release=0.002)
                   + _tone((650,), 0.4, "tri", 0, 0.5, attack=0.002, release=0.002), 3000)


def sfx_engine(k):
    f = ENGINE_FREQS[k]
    n = _n(0.4)
    rng = random.Random(20 + k)
    out = []
    for i in range(n):
        t = i / SR
        ph = (f * t) % 1.0
        v = 0.55 * (2 * ph - 1.0) + 0.3 * math.sin(TAU * 2 * f * t) + 0.18 * math.sin(TAU * 3 * f * t + 0.5)
        am = 0.75 + 0.25 * math.sin(TAU * (f / 2) * t)   # firing rhythm
        out.append(v * am + 0.06 * rng.uniform(-1, 1))
    lp = lowpass(out + out, min(4000, f * 10))       # filter a doubled buffer, keep the steady half
    return lp[n:]


SFX = {
    "punch": sfx_punch, "kick": sfx_kick, "weapon": sfx_weapon, "swing": sfx_swing,
    "crash": sfx_crash, "car_crash": sfx_car_crash, "bump": sfx_bump, "whoosh": sfx_whoosh,
    "honk": sfx_honk, "count": sfx_count, "go": sfx_go, "menu_move": sfx_menu_move,
    "menu_select": sfx_menu_select, "menu_back": sfx_menu_back, "cash": sfx_cash, "ko": sfx_ko,
    "steal": sfx_steal, "finish": sfx_finish, "fail": sfx_fail, "siren": sfx_siren,
}
for _k in range(len(ENGINE_FREQS)):
    SFX[f"engine{_k}"] = (lambda k=_k: sfx_engine(k))


# ----------------------------------------------------------------------------- music
CHORDS = {
    "C": (48, 52, 55), "Am": (45, 48, 52), "F": (41, 45, 48), "G": (43, 47, 50), "Em": (40, 43, 47),
    "D": (38, 42, 45), "Dm": (38, 41, 45), "Bb": (46, 50, 53), "A": (45, 49, 52), "E": (40, 44, 47),
}
SONGS = {
    "menu": dict(bpm=104, chords=["C", "Am", "F", "G"], bars=2, seed=11, drive=0.5, scale=(0, 2, 4, 7, 9)),
    "race1": dict(bpm=150, chords=["Am", "F", "C", "G"], bars=2, seed=21, drive=1.0, scale=(0, 3, 5, 7, 10)),
    "race2": dict(bpm=158, chords=["Em", "C", "G", "D"], bars=2, seed=31, drive=1.0, scale=(0, 3, 5, 7, 10)),
    "race3": dict(bpm=144, chords=["Dm", "Bb", "C", "A"], bars=2, seed=41, drive=1.0, scale=(0, 2, 3, 7, 8)),
}


def render_song(name):
    spec = SONGS[name]
    rng = random.Random(spec["seed"])
    bpm = spec["bpm"]
    six = 60.0 / bpm / 4.0
    steps_per_chord = 16 * spec["bars"]
    passes = spec.get("passes", 2)
    pass_steps = steps_per_chord * len(spec["chords"])
    total_steps = pass_steps * passes
    n = int(total_steps * six * SR)
    out = [0.0] * n
    drive = spec["drive"]

    def add(step, length, freq, vol, kind="sq", duty=0.5, decay=2.0):
        s0 = int(step * six * SR)
        ln = int(length * six * SR)
        period = SR / freq
        rel = min(300, ln // 3)
        for i in range(ln):
            j = s0 + i
            if j >= n:
                break
            ph = (i % period) / period
            if kind == "sq":
                v = 1.0 if ph < duty else -1.0
            elif kind == "tri":
                v = 4.0 * abs(ph - 0.5) - 1.0
            else:
                v = 2.0 * ph - 1.0
            env = min(1.0, i / 60.0) * math.exp(-decay * i / SR)
            if i > ln - rel:
                env *= (ln - i) / rel
            out[j] += v * vol * env

    def kick(step):
        s0 = int(step * six * SR)
        ph = 0.0
        for i in range(int(0.16 * SR)):
            if s0 + i >= n:
                break
            t = i / SR
            ph += TAU * (140 * math.exp(-t * 22) + 42) / SR
            out[s0 + i] += 0.9 * math.sin(ph) * math.exp(-t * 14)

    def snare(step, vol=0.45):
        s0 = int(step * six * SR)
        for i in range(int(0.14 * SR)):
            if s0 + i >= n:
                break
            t = i / SR
            out[s0 + i] += vol * (rng.uniform(-1, 1) * math.exp(-t * 22) + 0.5 * math.sin(TAU * 190 * t) * math.exp(-t * 30))

    def hat(step, vol=0.12):
        s0 = int(step * six * SR)
        prev = 0.0
        for i in range(int(0.04 * SR)):
            if s0 + i >= n:
                break
            x = rng.uniform(-1, 1)
            out[s0 + i] += vol * (x - prev) * math.exp(-i / SR * 70)
            prev = x

    scale = spec["scale"]
    motifs = []
    for _ in range(2):  # A and B motifs, each reused with variations -> sounds composed
        motifs.append([(rng.choice((0, 2, 2, 4)), rng.choice(scale), rng.choice((2, 2, 4))) for _ in range(8)])

    sections = [(p, ci, cname) for p in range(passes) for ci, cname in enumerate(spec["chords"])]
    for p, ci, cname in sections:
        motif = motifs[p % 2]
        chord = CHORDS[cname]
        root = chord[0]
        base = p * pass_steps + ci * steps_per_chord
        for s in range(0, steps_per_chord, 2):  # bass 8ths
            m = root - 12 if (s // 2) % 4 != 2 else root
            if p % 2 == 1 and (s // 2) % 8 == 7:
                m = root + 7 - 12   # walk up to the fifth in the B section
            add(base + s, 2, note(m), 0.34 * (0.7 + 0.3 * drive), "tri" if drive < 1 else "sq", 0.5, 3.0)
        for s in range(steps_per_chord):  # arpeggio 16ths (reversed + higher in the B section)
            idx = s % 3 if p % 2 == 0 else 2 - (s % 3)
            m = chord[idx] + 24 + (12 if ((s // 3) % 4 == 3) != (p % 2 == 1) else 0)
            add(base + s, 1, note(m), 0.07, "sq", 0.125, 6.0)
        # melody: motif over the chord root, transposed into a singing register
        pos = 0
        k = 0
        while pos < steps_per_chord:
            gap, deg, length = motif[(k + ci * 3) % len(motif)]
            if ci % 2 == 1 and k % 3 == 2:
                deg = rng.choice(scale)
            m = root + 36 + deg - (12 if root + 36 + deg > 86 else 0)
            if pos + length <= steps_per_chord and rng.random() < 0.85:
                add(base + pos, length, note(m), 0.16, "sq", 0.25, 2.5)
            pos += max(2, gap + length)
            k += 1
        last_bar_of_pass = ci == len(spec["chords"]) - 1
        if drive >= 1.0:
            for bar in range(spec["bars"]):
                b = base + bar * 16
                fill = last_bar_of_pass and bar == spec["bars"] - 1
                for s in (0, 8, 10):
                    kick(b + s)
                snare(b + 4)
                snare(b + 12)
                if fill:  # snare roll into the next section
                    for s in (13, 14, 15):
                        snare(b + s, 0.3)
                for s in range(0, 16, 2):
                    hat(b + s)
                if bar % 2 == 1:
                    hat(b + 15, 0.08)
        else:
            for bar in range(spec["bars"]):
                b = base + bar * 16
                kick(b)
                snare(b + 8, 0.18)
                for s in range(0, 16, 4):
                    hat(b + s, 0.07)
    # gentle soft clip
    return [math.tanh(v * 1.1) for v in out]


def generate(name, path):
    if name in SFX:
        samples = SFX[name]()
    elif name in SONGS:
        samples = render_song(name)
    else:
        raise KeyError(name)
    write_wav(path, samples, peak=0.8 if name in SONGS else 0.89)
    return path
