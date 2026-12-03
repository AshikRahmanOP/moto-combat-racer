"""Game: window, fixed-timestep main loop, scene stack, shared services (save, audio, sprites)."""
import os

import pygame

from core.audio import Audio
from core.input import Controls
from core.save import SaveData
from core.scene import SceneManager
from settings import FPS, HEIGHT, STEP, TITLE, WIDTH

MAX_STEPS_PER_FRAME = 6


class Game:
    def __init__(self, opts):
        self.opts = opts
        self.headless = bool(getattr(opts, "headless", False))
        if self.headless:
            os.environ["SDL_VIDEODRIVER"] = "dummy"
            os.environ["SDL_AUDIODRIVER"] = "dummy"
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        self.save = SaveData.load(getattr(opts, "save", None))
        self.screen = self._make_window()
        pygame.display.set_caption(TITLE)
        self._set_icon()
        self.clock = pygame.time.Clock()
        self.audio = Audio(self.save.settings, enabled=not getattr(opts, "mute", False))
        self.audio.load()
        self.controls = Controls(self.save.settings.get("keys"))
        self._libs = {}
        self.scenes = SceneManager()
        self.running = True
        self.frame = 0
        self.fps = 0.0
        self._script = self._parse_script(getattr(opts, "script", None))
        self._shots = set(int(s) for s in str(getattr(opts, "shots", "") or "").split(",") if s.strip())

    # ------------------------------------------------------------------ window
    def _make_window(self):
        flags = 0
        if not self.headless:
            flags = pygame.SCALED | pygame.RESIZABLE
            if self.save.settings.get("fullscreen"):
                flags |= pygame.FULLSCREEN
        try:
            return pygame.display.set_mode((WIDTH, HEIGHT), flags, vsync=0 if self.headless else 1)
        except pygame.error:
            return pygame.display.set_mode((WIDTH, HEIGHT), flags)

    def _set_icon(self):
        from core.assets import resource_path
        try:
            icon = pygame.image.load(resource_path(os.path.join("assets", "icon.png")))
            icon = pygame.transform.smoothscale(icon, (64, 64))
        except (pygame.error, FileNotFoundError):
            icon = pygame.Surface((32, 32), pygame.SRCALPHA)
            pygame.draw.circle(icon, (255, 140, 0), (16, 16), 15)
        pygame.display.set_icon(icon)

    def toggle_fullscreen(self):
        if self.headless:
            return
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error:
            return
        self.save.settings["fullscreen"] = not self.save.settings.get("fullscreen", False)
        self.save.save()

    # ------------------------------------------------------------------ services
    def library(self, night=False):
        from gfx.sprites import SpriteLibrary
        lib = self._libs.get(night)
        if lib is None:
            lib = SpriteLibrary(night=night)
            self._libs[night] = lib
        return lib

    def quit(self):
        self.running = False

    # ------------------------------------------------------------------ scripted input (tests)
    @staticmethod
    def _parse_script(spec):
        out = {}
        if not spec:
            return out
        for part in spec.split(","):
            part = part.strip()
            if not part:
                continue
            frame, key = part.split(":")
            out.setdefault(int(frame), []).append(key.strip())
        return out

    def _inject_script(self):
        for name in self._script.get(self.frame, ()):
            code = pygame.key.key_code(name)
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=code, mod=0, unicode="", scancode=0))
            pygame.event.post(pygame.event.Event(pygame.KEYUP, key=code, mod=0, unicode="", scancode=0))

    def screenshot(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        pygame.image.save(self.screen, path)

    # ------------------------------------------------------------------ main loop
    def run(self, first_scene):
        self.scenes.push(first_scene)
        acc = 0.0
        max_frames = int(getattr(self.opts, "frames", 0) or 0)
        shot = getattr(self.opts, "screenshot", None)
        fps_log = getattr(self.opts, "fps_log", False)
        fps_t = 0.0
        while self.running and self.scenes.top is not None:
            if self.headless:
                self.clock.tick()
                frame_dt = STEP
            else:
                frame_dt = min(self.clock.tick(FPS) / 1000.0, 0.25)
            self._inject_script()
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                    self.toggle_fullscreen()
                    continue
                self.controls.process_event(e)
                self.scenes.handle_event(e)
            acc += frame_dt
            steps = 0
            while acc >= STEP - 1e-9 and steps < MAX_STEPS_PER_FRAME:
                self.scenes.update(STEP)
                acc -= STEP
                steps += 1
            if steps >= MAX_STEPS_PER_FRAME:
                acc = 0.0
            if self.scenes.top is None:
                break
            self.scenes.render(self.screen)
            pygame.display.flip()
            self.frame += 1
            self.fps = self.clock.get_fps()
            if fps_log:
                fps_t += frame_dt
                if fps_t >= 2.0:
                    fps_t = 0.0
                    print(f"[fps] frame {self.frame}: {self.fps:.1f}", flush=True)
            if shot and self.frame in self._shots:
                root, ext = os.path.splitext(shot)
                self.screenshot(f"{root}_{self.frame}{ext or '.png'}")
            if max_frames and self.frame >= max_frames:
                if shot:
                    self.screenshot(shot)
                break
        self.audio.stop_loops()
        try:
            self.save.save()
        except OSError:
            pass
        if not getattr(self.opts, "keep_pygame", False):
            pygame.quit()
