"""Garage: browse bikes, buy, select and repair."""
import math

import pygame

from core import data
from core.assets import blit_text
from core.input import menu_action
from core.scene import Scene
from gfx.sprites import player_scheme
from settings import UI_ACCENT, UI_DIM, WHITE
from ui.widgets import bar, draw_title, health_color, panel

GREEN = (90, 220, 110)
RED = (240, 70, 60)
PATCH_LEVEL = 35


def repair_rate(bike):
    return 6 + bike["price"] / 600.0


def repair_cost(bike, condition):
    return int(math.ceil((100 - condition) * repair_rate(bike)))


class GarageScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.t = 0.0
        self.bikes = data.bikes()
        self.index = data.bike_index(game.save["bike_selected"])
        self.action = 0
        self.msg = None
        self.msg_t = 0.0
        self.lib = game.library(False)

    # ------------------------------------------------------------------
    @property
    def bike(self):
        return self.bikes[self.index]

    def actions(self):
        save = self.game.save
        b = self.bike
        acts = []
        owned = b["id"] in save["bikes_owned"]
        if not owned:
            acts.append(("buy", f"Buy  ${b['price']}"))
        else:
            if save["bike_selected"] != b["id"]:
                acts.append(("select", "Ride this bike"))
            cond = save.condition(b["id"])
            if cond < 100:
                cost = repair_cost(b, cond)
                if save["money"] >= cost:
                    acts.append(("repair", f"Repair  ${cost}"))
                else:
                    partial = int(save["money"] / repair_rate(b))
                    if partial >= 1:
                        acts.append(("repair_part", f"Repair +{partial}%  ${save['money']}"))
                    if cond < PATCH_LEVEL:
                        acts.append(("patch", f"Free patch-up to {PATCH_LEVEL}%"))
        acts.append(("back", "Back"))
        return acts

    def flash(self, msg, color=WHITE):
        self.msg = (msg, color)
        self.msg_t = 2.5

    def do(self, act):
        save = self.game.save
        b = self.bike
        audio = self.game.audio
        if act == "buy":
            if save["money"] < b["price"]:
                self.flash("Not enough money - win more races!", RED)
                audio.play("menu_back")
                return
            save["money"] -= b["price"]
            save["bikes_owned"].append(b["id"])
            save.set_condition(b["id"], 100)
            save["bike_selected"] = b["id"]
            audio.play("cash")
            self.flash(f"You bought the {b['name']}!", GREEN)
        elif act == "select":
            save["bike_selected"] = b["id"]
            audio.play("menu_select")
            self.flash(f"Now riding the {b['name']}", GREEN)
        elif act == "repair":
            cost = repair_cost(b, save.condition(b["id"]))
            save["money"] -= cost
            save.set_condition(b["id"], 100)
            audio.play("cash")
            self.flash("Good as new!", GREEN)
        elif act == "repair_part":
            pts = int(save["money"] / repair_rate(b))
            save["money"] -= int(math.ceil(pts * repair_rate(b)))
            save["money"] = max(0, save["money"])
            save.set_condition(b["id"], min(100, save.condition(b["id"]) + pts))
            audio.play("cash")
            self.flash(f"Repaired +{pts}%", GREEN)
        elif act == "patch":
            save.set_condition(b["id"], PATCH_LEVEL)
            audio.play("menu_select")
            self.flash("Patched up with tape and hope.", UI_ACCENT)
        elif act == "back":
            audio.play("menu_back")
            save.save()
            self.game.scenes.pop()
            return
        save.save()
        self.action = 0

    def handle_event(self, e):
        act = menu_action(e)
        acts = self.actions()
        if act == "left":
            self.index = (self.index - 1) % len(self.bikes)
            self.action = 0
            self.game.audio.play("menu_move")
        elif act == "right":
            self.index = (self.index + 1) % len(self.bikes)
            self.action = 0
            self.game.audio.play("menu_move")
        elif act == "up":
            self.action = (self.action - 1) % len(acts)
            self.game.audio.play("menu_move")
        elif act == "down":
            self.action = (self.action + 1) % len(acts)
            self.game.audio.play("menu_move")
        elif act == "select":
            self.do(acts[min(self.action, len(acts) - 1)][0])
        elif act == "back":
            self.do("back")

    def update(self, dt):
        self.t += dt
        if self.msg_t > 0:
            self.msg_t -= dt

    def render(self, surf):
        from scenes.menus import menu_background
        menu_background(surf, self.t)
        W, H = surf.get_size()
        save = self.game.save
        b = self.bike
        draw_title(surf, "GARAGE", 40, 56)
        blit_text(surf, f"${save['money']}", 32, (W - 24, 20), WHITE, anchor="topright")

        # showroom
        panel(surf, (24, 80, 420, 400), alpha=200)
        pygame.draw.ellipse(surf, (60, 50, 30), (84, 380, 300, 50))
        pygame.draw.ellipse(surf, (90, 70, 36), (104, 388, 260, 34))
        pose = "lean_l" if math.sin(self.t * 1.3) > 0.6 else ("lean_r" if math.sin(self.t * 1.3) < -0.6 else "straight")
        spr = self.lib.rider(player_scheme(b["color"]), pose, number=1)
        img = pygame.transform.smoothscale(spr.surf, (int(spr.w * 1.45), int(spr.h * 1.45)))
        surf.blit(img, img.get_rect(midbottom=(234, 410)))
        blit_text(surf, "<", 60, (46, 250), UI_ACCENT, anchor="center")
        blit_text(surf, ">", 60, (422, 250), UI_ACCENT, anchor="center")
        blit_text(surf, f"{self.index + 1}/{len(self.bikes)}", 22, (234, 96), UI_DIM, anchor="center")
        owned = b["id"] in save["bikes_owned"]
        if save["bike_selected"] == b["id"]:
            tag, tc = "RIDING", GREEN
        elif owned:
            tag, tc = "OWNED", WHITE
        else:
            tag, tc = f"${b['price']}", UI_ACCENT
        blit_text(surf, tag, 30, (234, 448), tc, anchor="center")

        # stats
        px = 464
        panel(surf, (px, 80, W - px - 24, 252), alpha=200)
        blit_text(surf, b["name"].upper(), 38, (px + 18, 92), UI_ACCENT)
        blit_text(surf, b["blurb"], 19, (px + 18, 128), WHITE)
        top = max(x["max_speed"] for x in self.bikes)
        stats = [("Top speed", b["max_speed"] / top, f"{int(b['max_speed'] * 260)} km/h"),
                 ("Acceleration", b["accel"] / 1.4, ""),
                 ("Handling", (b["handling"] - 0.85) / 0.3, ""),
                 ("Durability", b["durability"] / 170, ""),
                 ("Punch power", (b["power"] - 0.8) / 0.5, "")]
        for k, (label, frac, extra) in enumerate(stats):
            y = 156 + k * 28
            blit_text(surf, label, 23, (px + 18, y), UI_DIM)
            bar(surf, (px + 170, y + 2, 190, 16), frac, UI_ACCENT)
            if extra:
                blit_text(surf, extra, 20, (px + 370, y + 1), WHITE)
        if owned:
            cond = save.condition(b["id"]) / 100.0
            blit_text(surf, "Condition", 23, (px + 18, 304), UI_DIM)
            bar(surf, (px + 170, 306, 190, 16), cond, health_color(cond))
            blit_text(surf, f"{int(cond * 100)}%", 20, (px + 370, 305), WHITE)

        # actions
        acts = self.actions()
        self.action = min(self.action, len(acts) - 1)
        for k, (_, label) in enumerate(acts):
            y = 352 + k * 40
            sel = k == self.action
            r = pygame.Rect(px, y, W - px - 24, 34)
            panel(surf, r, alpha=220 if sel else 140, color=(40, 26, 8) if sel else (10, 12, 20),
                  border=UI_ACCENT if sel else None, radius=8)
            blit_text(surf, label, 28, r.center, UI_ACCENT if sel else WHITE, anchor="center")
        if self.msg_t > 0 and self.msg:
            blit_text(surf, self.msg[0], 24, (W // 2, H - 30), self.msg[1], anchor="center")
        else:
            blit_text(surf, "Left/Right browse   Up/Down choose   Enter confirm   Esc back", 20,
                      (W // 2, H - 30), UI_DIM, anchor="center")
