import math
import wave

import pytest

from core import synth


@pytest.mark.parametrize("name", sorted(synth.SFX))
def test_sfx_generate(name):
    samples = synth.SFX[name]()
    assert len(samples) > 100
    assert all(math.isfinite(s) for s in samples[::97])
    assert max(abs(s) for s in samples) > 0.01


def test_engine_loops_are_seamless():
    # the jump across the loop point must be no worse than the jumps inside the waveform itself
    for k in range(len(synth.ENGINE_FREQS)):
        s = synth.sfx_engine(k)
        inner = max(abs(s[i + 1] - s[i]) for i in range(len(s) - 1))
        assert abs(s[0] - s[-1]) <= inner * 1.05


def test_wav_written(tmp_path):
    path = str(tmp_path / "x.wav")
    synth.generate("punch", path)
    with wave.open(path) as w:
        assert w.getframerate() == synth.SR
        assert w.getnchannels() == 1
        assert w.getnframes() > 1000


def test_song_renders():
    s = synth.render_song("menu")
    assert len(s) > synth.SR * 5
    assert max(abs(v) for v in s) <= 1.0
