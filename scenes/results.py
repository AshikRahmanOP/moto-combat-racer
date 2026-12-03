"""Results screen: classification table, earnings, career progression (applied to the save)."""
import pygame

from core import data
from core.assets import blit_text
from core.scene import Scene
from settings import UI_ACCENT, UI_DIM, WHITE
from ui.hud import _ordinal
from ui.widgets import Menu, MenuItem, draw_title, panel
from world.race_world import fmt_time
from world.track_loader import list_tracks, load_track

MAX_LEVEL = 5
GOLD = (255, 215, 60)
RED = (240, 70, 60)
GREEN = (90, 220, 110)


def level_mult(level):
    return 1.0 + 0.5 * (level - 1)


class ResultsScene(Scene):
    def __init__(self, game, results, track, mode):
        super().__init__(game)
        self.results = results
        self.track = track
        self.mode = mode
        self.t = 0.0
        self.lines = []          # (label, value, color)
        self.notes = []          # (text, color)
        self.applied = False
        items = []
        if mode == "career":
            items.append(MenuItem("Continue", self.cont))
        items += [MenuItem("Race Again", self.retry),
                  MenuItem("Garage", self.garage),
                  MenuItem("Main Menu", self.main_menu)]
        self.menu = Menu(items, game, width=300, spacing=36, size=28)

    # ------------------------------------------------------------------
    @classmethod
    def demo(cls, game, track_id):
        """Results screen with synthetic data (for screenshots/tests)."""
        names = [r["name"] for r in data.riders()[:8]]
        names.insert(2, "YOU")
        rows = []
        for i, n in enumerate(names):
            rows.append({"name": n, "time": 95 + i * 2.7, "status": fmt_time(95 + i * 2.7),
                         "is_player": n == "YOU", "kos": 2 if n == "YOU" else 0, "rider": None})
        for i, row in enumerate(rows):
            row["place"] = i + 1
        res = {"rows": rows, "place": 3, "fail": None, "time": 100.4, "kos": 2, "condition": 71.0, "ko_bonus": 300}
        return cls(game, res, load_track(track_id), "quick")

    def enter(self):
        self.game.audio.music("menu")
        if not self.applied:
            self.applied = True
            if self.mode == "career":
                self._apply_career()
            else:
                self.notes.append(("Quick race - no prize money or bike damage.", UI_DIM))

    def _apply_career(self):
        save = self.game.save
        res = self.results
        place = res["place"]
        level = save["level"]
        mult = level_mult(level)
        prize = 0
        if place is not None:
            if place <= 3:
                prize = int(self.track["prize"][place - 1] * mult)
            elif place <= 5:
                prize = int((150 if place == 4 else 90) * mult)
        ko_bonus = int(res.get("ko_bonus", 0))
        fine = 0
        money = save["money"]
        if res["fail"] == "busted":
            fine = min(money + prize + ko_bonus, max(250, int(money * 0.12)))
        elif res["fail"] == "wrecked":
            fine = min(money + prize + ko_bonus, 300)
        total = prize + ko_bonus - fine
        save["money"] = max(0, money + total)
        bike_id = save["bike_selected"]
        save.set_condition(bike_id, res["condition"])

        st = save["stats"]
        st["races"] = st.get("races", 0) + 1
        st["knockouts"] = st.get("knockouts", 0) + res.get("kos", 0)
        st["earned"] = st.get("earned", 0) + max(0, prize + ko_bonus)
        if place == 1:
            st["wins"] = st.get("wins", 0) + 1
        if res["fail"] == "busted":
            st["busted"] = st.get("busted", 0) + 1
        tid = self.track["id"]
        if res.get("time") is not None and place is not None:
            best = save["best_times"].get(tid)
            if best is None or res["time"] < best:
                save["best_times"][tid] = round(res["time"], 2)
                self.notes.append(("NEW BEST TIME!", GOLD))

        self.lines.append(("Prize", f"${prize}", WHITE))
        if ko_bonus:
            self.lines.append(("Knockout bonus", f"+${ko_bonus}", GREEN))
        if fine:
            self.lines.append(("Fine" if res["fail"] == "busted" else "Tow fee", f"-${fine}", RED))
        self.lines.append(("Total", f"{'+' if total >= 0 else '-'}${abs(total)}", UI_ACCENT))
        self.lines.append(("Balance", f"${save['money']}", WHITE))
        self.lines.append(("Bike condition", f"{int(res['condition'])}%", WHITE))
        if res["condition"] < 100:
            from scenes.garage import repair_cost
            self.lines.append(("Full repair", f"${repair_cost(data.bike(bike_id), res['condition'])}", UI_DIM))

        tracks = list_tracks()
        ids = [t["id"] for t in tracks]
        idx = ids.index(tid) if tid in ids else 0
        if place is not None and place <= 3:
            if tid not in save["qualified"]:
                save["qualified"].append(tid)
            if save["tracks_unlocked"] <= idx + 1 < len(tracks):
                save["tracks_unlocked"] = idx + 2
                self.notes.append((f"QUALIFIED! Unlocked: {tracks[idx + 1]['name']}", GREEN))
            else:
                self.notes.append(("QUALIFIED!", GREEN))
            if all(i in save["qualified"] for i in ids):
                if level < MAX_LEVEL:
                    save["level"] = level + 1
                    save["qualified"] = []
                    self.notes.append((f"LEVEL {level + 1}! Tougher rivals, bigger prizes.", GOLD))
                else:
                    save["champion"] = True
                    save["qualified"] = []
                    self.notes.append(("YOU ARE THE CHAMPION OF THE ROAD!", GOLD))
        elif res["fail"] == "busted":
            self.notes.append(("Busted by the police - you paid a fine.", RED))
        elif res["fail"] == "wrecked":
            self.notes.append(("Your bike was wrecked. Repair it in the Garage.", RED))
        else:
            self.notes.append(("Finish in the top 3 to qualify.", UI_DIM))
        if res["condition"] < 30 and res["fail"] != "wrecked":
            self.notes.append(("Your bike is badly damaged - visit the Garage.", (255, 170, 60)))
        if prize + ko_bonus > 0:
            self.game.audio.play("cash")
        save.save()

    # ------------------------------------------------------------------
    def cont(self):
        from scenes.track_select import TrackSelectScene
        self.game.scenes.replace(TrackSelectScene(self.game, "career"))

    def retry(self):
        from scenes.race import RaceScene
        self.game.scenes.replace(RaceScene(self.game, self.track["id"], self.mode))

    def garage(self):
        from scenes.garage import GarageScene
        from scenes.track_select import TrackSelectScene
        self.game.scenes.replace(TrackSelectScene(self.game, self.mode if self.mode == "career" else "quick"))
        self.game.scenes.push(GarageScene(self.game))

    def main_menu(self):
        from scenes.title import TitleScene
        self.game.scenes.reset(TitleScene(self.game))

    def handle_event(self, e):
        act = self.menu.handle_event(e)
        if act == "back":
            self.main_menu()

    def update(self, dt):
        self.t += dt
        self.menu.update(dt)

    def render(self, surf):
        from scenes.menus import menu_background
        menu_background(surf, self.t)
        W, H = surf.get_size()
        res = self.results
        if res["fail"] == "busted":
            title, color = "BUSTED!", (90, 150, 255)
        elif res["fail"] == "wrecked":
            title, color = "WRECKED!", RED
        else:
            place = res["place"]
            title = f"{_ordinal(place).upper()} PLACE"
            color = GOLD if place == 1 else (UI_ACCENT if place <= 3 else WHITE)
        draw_title(surf, title, 48, 60, color)
        blit_text(surf, self.track["name"], 26, (W // 2, 86), UI_DIM, anchor="center")

        # classification table
        panel(surf, (24, 106, 520, 420), alpha=200)
        blit_text(surf, "POS", 20, (40, 116), UI_DIM)
        blit_text(surf, "RIDER", 20, (100, 116), UI_DIM)
        blit_text(surf, "TIME", 20, (340, 116), UI_DIM)
        blit_text(surf, "KO", 20, (480, 116), UI_DIM)
        for i, row in enumerate(res["rows"]):
            y = 142 + i * 41
            if row["is_player"]:
                pygame.draw.rect(surf, (70, 44, 10), (30, y - 4, 508, 34), border_radius=6)
            c = UI_ACCENT if row["is_player"] else WHITE
            blit_text(surf, f"{row['place']}", 30, (44, y), c)
            blit_text(surf, row["name"], 30, (100, y), c)
            blit_text(surf, row["status"], 28, (340, y + 2), c)
            blit_text(surf, str(row.get("kos", 0)), 28, (486, y + 2), c)

        # earnings panel, notes underneath, then the menu
        panel(surf, (560, 106, 376, 196), alpha=200)
        y = 116
        for label, value, c in self.lines:
            blit_text(surf, label, 24, (578, y), UI_DIM)
            blit_text(surf, value, 26, (918, y), c, anchor="topright")
            y += 26
        y = 310
        for text_, c in self.notes[:3]:
            blit_text(surf, text_, 20, (748, y), c, anchor="midtop")
            y += 21
        self.menu.draw(surf, 748, 400)
