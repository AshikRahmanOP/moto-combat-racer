"""Small menu scenes: pause overlay, options, controls/how-to-play, confirmation dialog."""
import pygame

from core.assets import blit_text
from core.input import menu_action
from core.scene import Scene
from settings import UI_ACCENT, UI_BG, UI_DIM, WHITE
from ui.widgets import Menu, MenuItem, draw_title, panel

_dim_cache = {}


def dim(surf, alpha=150):
    key = (surf.get_size(), alpha)
    img = _dim_cache.get(key)
    if img is None:
        img = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        img.fill((0, 0, 0, alpha))
        _dim_cache[key] = img
    surf.blit(img, (0, 0))


def menu_background(surf, t=0.0):
    """Shared animated background for menu screens (diagonal stripes on dark)."""
    W, H = surf.get_size()
    surf.fill(UI_BG)
    off = int(t * 40) % 80
    for i in range(-2, W // 40 + 4):
        x = i * 80 - off
        pygame.draw.polygon(surf, (22, 24, 34), [(x, 0), (x + 40, 0), (x + 40 - H // 2, H), (x - H // 2, H)])
    pygame.draw.rect(surf, (255, 140, 0), (0, H - 6, W, 6))


class PauseScene(Scene):
    transparent = True

    def __init__(self, game, race):
        super().__init__(game)
        self.race = race
        self.menu = Menu([
            MenuItem("Resume", self.resume),
            MenuItem("Restart Race", self.restart),
            MenuItem("Options", lambda: game.scenes.push(OptionsScene(game, overlay=True))),
            MenuItem("Quit to Menu", self.quit_to_menu, hint="Progress in this race will be lost"),
        ], game, width=380)

    def resume(self):
        self.game.scenes.pop()

    def restart(self):
        self.game.scenes.pop()
        self.race.restart()

    def quit_to_menu(self):
        from scenes.title import TitleScene
        self.game.scenes.reset(TitleScene(self.game))

    def handle_event(self, e):
        if e.type == pygame.KEYDOWN and self.game.controls.is_action_key("pause", e.key) \
                and e.key != pygame.K_x:
            self.resume()
            return
        act = self.menu.handle_event(e)
        if act == "back":
            self.resume()

    def update(self, dt):
        self.menu.update(dt)

    def render(self, surf):
        dim(surf, 160)
        draw_title(surf, "PAUSED", 140, 72)
        self.menu.draw(surf, surf.get_width() // 2, 240)


class ConfirmScene(Scene):
    transparent = True

    def __init__(self, game, question, on_yes):
        super().__init__(game)
        self.question = question
        self.menu = Menu([MenuItem("No", lambda: game.scenes.pop()),
                          MenuItem("Yes", lambda: (game.scenes.pop(), on_yes()))], game, width=260)

    def handle_event(self, e):
        if self.menu.handle_event(e) == "back":
            self.game.scenes.pop()

    def update(self, dt):
        self.menu.update(dt)

    def render(self, surf):
        dim(surf, 190)
        W = surf.get_width()
        panel(surf, (W // 2 - 260, 150, 520, 260), alpha=230, border=UI_ACCENT)
        blit_text(surf, self.question, 32, (W // 2, 200), WHITE, anchor="center")
        self.menu.draw(surf, W // 2, 280)


class OptionsScene(Scene):
    def __init__(self, game, overlay=False):
        super().__init__(game)
        self.overlay = overlay
        self.transparent = overlay
        self.t = 0.0
        st = game.save.settings

        def pct(key):
            return lambda: f"{int(round(st.get(key, 0) * 100))}%"

        def adj(key, sample=None):
            def f(d):
                st[key] = round(max(0.0, min(1.0, st.get(key, 0) + 0.1 * d)), 2)
                game.audio.refresh_volume()
                if sample:
                    game.audio.play(sample)
            return f

        def onoff(key):
            return lambda: "On" if st.get(key) else "Off"

        def toggle(key):
            def f(_d=1):
                st[key] = not st.get(key)
            return f

        diffs = ["easy", "normal", "hard"]

        def diff_adj(d):
            i = diffs.index(st.get("difficulty", "normal")) if st.get("difficulty") in diffs else 1
            st["difficulty"] = diffs[(i + d) % 3]

        items = [
            MenuItem("Music Volume", value=pct("music"), adjust=adj("music")),
            MenuItem("Effects Volume", value=pct("sfx"), adjust=adj("sfx", "punch")),
            MenuItem("Fullscreen", value=lambda: "On" if st.get("fullscreen") else "Off",
                     adjust=lambda d: game.toggle_fullscreen(), hint="F11 also toggles fullscreen"),
            MenuItem("Difficulty", value=lambda: st.get("difficulty", "normal").title(), adjust=diff_adj,
                     hint="Rival pace, aggression and damage taken"),
            MenuItem("Rubber Banding", value=onoff("rubber_band"), adjust=toggle("rubber_band"),
                     hint="Keeps rivals near you. Turn off for a pure skill race."),
            MenuItem("Show FPS", value=onoff("show_fps"), adjust=toggle("show_fps")),
        ]
        if not overlay:
            items.append(MenuItem("Reset Progress", self.ask_reset, hint="Start a new career from scratch"))
        items.append(MenuItem("Back", self.back))
        self.menu = Menu(items, game, width=560, spacing=44, size=32)

    def ask_reset(self):
        def do_reset():
            from core.save import SaveData
            settings = dict(self.game.save.settings)
            fresh = SaveData(path=self.game.save.path)
            fresh.data["settings"] = settings
            self.game.save.data = fresh.data
            self.game.save.save()
        self.game.scenes.push(ConfirmScene(self.game, "Erase all career progress?", do_reset))

    def back(self):
        self.game.save.save()
        self.game.scenes.pop()

    def handle_event(self, e):
        if self.menu.handle_event(e) == "back":
            self.back()

    def update(self, dt):
        self.t += dt
        self.menu.update(dt)

    def render(self, surf):
        if self.overlay:
            dim(surf, 200)
        else:
            menu_background(surf, self.t)
        draw_title(surf, "OPTIONS", 70, 64)
        self.menu.draw(surf, surf.get_width() // 2, 150)


CONTROLS = [
    ("Accelerate", "Up / W", "A button / RT"),
    ("Brake", "Down / S", "B button / LT"),
    ("Steer", "Left Right / A D", "Stick / D-pad"),
    ("Punch (weapon swing)", "Z / J", "X button"),
    ("Kick", "X / K", "Y button"),
    ("Pause", "Esc / P", "Start"),
    ("Fullscreen", "F11", ""),
]
TIPS = [
    "Attacks aim at the nearest rival - hold left/right to pick a side.",
    "Kicks shove riders sideways: push them into traffic or off the road!",
    "Kick an armed rival to steal their weapon. Weapons hit harder.",
    "Left lanes carry oncoming traffic. Hitting a car head-on hurts.",
    "Finish in the top 3 to qualify and unlock the next track.",
    "Police ride some tracks: if you go down near a cop, you're busted.",
    "Crashes damage your bike. Repair it in the Garage between races.",
]


class ControlsScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.t = 0.0

    def handle_event(self, e):
        if menu_action(e) in ("back", "select"):
            self.game.audio.play("menu_back")
            self.game.scenes.pop()

    def update(self, dt):
        self.t += dt

    def render(self, surf):
        menu_background(surf, self.t)
        W = surf.get_width()
        draw_title(surf, "HOW TO PLAY", 56, 58)
        panel(surf, (60, 100, W - 120, 236), alpha=190)
        blit_text(surf, "ACTION", 24, (90, 112), UI_DIM)
        blit_text(surf, "KEYBOARD", 24, (420, 112), UI_DIM)
        blit_text(surf, "GAMEPAD", 24, (680, 112), UI_DIM)
        for i, (act, kb, pad) in enumerate(CONTROLS):
            y = 142 + i * 27
            blit_text(surf, act, 26, (90, y), WHITE)
            blit_text(surf, kb, 26, (420, y), UI_ACCENT)
            blit_text(surf, pad, 26, (680, y), WHITE)
        panel(surf, (60, 348, W - 120, 160), alpha=190)
        for i, tip in enumerate(TIPS):
            blit_text(surf, "- " + tip, 21, (84, 360 + i * 20), WHITE)
        blit_text(surf, "Press Enter or Esc to go back", 20, (W // 2, 524), UI_DIM, anchor="center")
