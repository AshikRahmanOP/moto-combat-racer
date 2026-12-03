"""Audio manager: SFX, crossfaded engine loop, siren loop, streamed music. Fails silently when
no audio device is available (headless / no sound card)."""
import os

import pygame

from core import synth
from core.assets import cache_dir, resource_path

ENGINE_STEPS = len(synth.ENGINE_FREQS)


def sound_path(name, folder):
    bundled = resource_path(os.path.join("assets", folder, f"{name}.wav"))
    if os.path.exists(bundled):
        return bundled
    cached = os.path.join(cache_dir(), f"{name}.wav")
    if not os.path.exists(cached):
        synth.generate(name, cached)
    return cached


class Audio:
    def __init__(self, settings, enabled=True):
        self.settings = settings
        self.ok = False
        self.sounds = {}
        self.music_name = None
        self.engine_lo = None
        self.siren_on = False
        if not enabled:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 512)
            pygame.mixer.set_num_channels(32)
            pygame.mixer.set_reserved(3)
            self.ch_engine = (pygame.mixer.Channel(0), pygame.mixer.Channel(1))
            self.ch_siren = pygame.mixer.Channel(2)
            self.ok = True
        except pygame.error:
            self.ok = False

    @property
    def sfx_vol(self):
        return float(self.settings.get("sfx", 0.8))

    @property
    def music_vol(self):
        return float(self.settings.get("music", 0.6))

    def load(self):
        if not self.ok:
            return
        for name in synth.SFX:
            try:
                self.sounds[name] = pygame.mixer.Sound(sound_path(name, "sounds"))
            except (pygame.error, OSError):
                pass

    def play(self, name, vol=1.0):
        if not self.ok:
            return
        s = self.sounds.get(name)
        if s is None:
            return
        ch = s.play()
        if ch is not None:
            ch.set_volume(max(0.0, min(1.0, vol * self.sfx_vol)))

    # --- music -----------------------------------------------------------------
    def music(self, name):
        if not self.ok or self.music_name == name:
            return
        try:
            pygame.mixer.music.load(sound_path(name, "music"))
            pygame.mixer.music.set_volume(self.music_vol)
            pygame.mixer.music.play(-1, fade_ms=600)
            self.music_name = name
        except (pygame.error, OSError):
            self.music_name = None

    def stop_music(self, fade_ms=500):
        if self.ok:
            pygame.mixer.music.fadeout(fade_ms)
        self.music_name = None

    def refresh_volume(self):
        if self.ok:
            pygame.mixer.music.set_volume(self.music_vol)

    # --- engine loop (two channels crossfading between pitch samples) -------------
    def engine(self, speed_pct, active=True, throttle=True):
        if not self.ok:
            return
        if not active:
            self.engine_stop()
            return
        f = max(0.0, min(0.999, speed_pct)) * (ENGINE_STEPS - 1)
        lo = int(f)
        frac = f - lo
        if lo != self.engine_lo:
            a = self.sounds.get(f"engine{lo}")
            b = self.sounds.get(f"engine{min(ENGINE_STEPS - 1, lo + 1)}")
            if a is None or b is None:
                return
            self.ch_engine[0].play(a, loops=-1)
            self.ch_engine[1].play(b, loops=-1)
            self.engine_lo = lo
        base = (0.32 if throttle else 0.22) * self.sfx_vol
        self.ch_engine[0].set_volume(base * (1 - frac))
        self.ch_engine[1].set_volume(base * frac)

    def engine_stop(self):
        if self.ok and self.engine_lo is not None:
            self.ch_engine[0].stop()
            self.ch_engine[1].stop()
        self.engine_lo = None

    def siren(self, vol):
        if not self.ok:
            return
        if vol <= 0.01:
            if self.siren_on:
                self.ch_siren.stop()
                self.siren_on = False
            return
        if not self.siren_on and "siren" in self.sounds:
            self.ch_siren.play(self.sounds["siren"], loops=-1)
            self.siren_on = True
        self.ch_siren.set_volume(min(1.0, vol) * 0.5 * self.sfx_vol)

    def stop_loops(self):
        self.engine_stop()
        self.siren(0)
