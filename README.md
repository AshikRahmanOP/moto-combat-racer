# Throttle Brawl

An offline 2D **motorbike combat racing** game. Race eight rivals down open roads in a
pseudo-3D, behind-the-bike view. Punch and kick them off their bikes, steal their weapons,
dodge oncoming traffic, outrun the police, and earn money to buy faster bikes.

Runs fully offline on Windows (Python + pygame-ce). Everything (art, sound, music) is generated
by the game itself.

## Play

- **Release build:** unzip `ThrottleBrawl-1.0.0-win64.zip` and run `ThrottleBrawl.exe`.
- **From source:**
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\python -m pip install -r requirements.txt
  .\.venv\Scripts\python main.py
  ```

### Controls

| Action | Keyboard | Gamepad |
|---|---|---|
| Accelerate | Up / W | A / Right trigger |
| Brake | Down / S | B / Left trigger |
| Steer | Left Right / A D | Left stick / D-pad |
| Punch (swings a weapon if you have one) | Z / J | X |
| Kick | X / K | Y |
| Pause | Esc / P | Start |
| Fullscreen | F11 | |

Attacks aim at the nearest rival. Hold left or right while attacking to choose a side.

### How to win

- **Career:** five tracks, from Sunset Coast to Summit Pass. Finish in the **top 3** to
  qualify and unlock the next track. Qualify on all five to reach the next **level**, where
  rivals get faster and tougher and prizes grow by 50%. Clear level 5 to become champion.
- **Money:** prizes for 1st to 5th place, plus a **$150 bonus for every rival you knock out**.
- **Garage:** buy five bikes (Sparrow 250 up to Phantom 1200) and repair crash damage. If
  your bike is wrecked and you're broke, there's a free patch-up.
- **Kicks** shove riders sideways. Push rivals into traffic or roadside posts.
  **Kicking an armed rival** can steal their pipe, chain or bat.
- The two **left lanes are oncoming traffic**. Head-on crashes hurt your bike.
- **Police** patrol the later tracks. Going down near a cop means you're **busted** and pay
  a fine.
- **Options:** difficulty, rubber-banding on/off (keeps the pack close to you; turn it off
  for a pure skill race), volumes, fullscreen, FPS counter.

Saves are written to `%APPDATA%\ThrottleBrawl\save.json`.

## Development

```
main.py            entry point + dev flags
settings.py        all tunable constants
core/              game loop, scenes, input, save, audio, synth, data loading
gfx/               procedural sprites + parallax backgrounds
world/             road model, track loader, renderer, camera, RaceWorld (simulation)
entities/          Rider, Car
systems/           physics, collision, combat, ai, traffic
scenes/            title, track select, garage, race, results, menus (pause/options/controls)
ui/                HUD, widgets, particles
data/              tracks/*.json, themes, bikes, riders, attacks (all tunable)
tools/             make_tracks, make_audio, make_icon, preview_road, sim_race, build_exe
tests/             pytest suite (headless)
```

Useful commands:

```powershell
.\.venv\Scripts\python -m pytest -q                         # 90+ headless tests
.\.venv\Scripts\python tools\sim_race.py --batch 3 --par    # balance table (AI vs AI, ~90x realtime)
.\.venv\Scripts\python main.py --headless --scene race --autopilot --frames 2400 --shots 300,900 --screenshot shots\race.png
.\.venv\Scripts\python tools\build_exe.py                   # tests + PyInstaller + exe smoke test + zip
```

Dev flags: `--headless --frames N --scene {title,race,garage,tracks,quick,options,controls,results}
--track ID --autopilot --seed N --screenshot PATH --shots 100,300 --script "30:return,60:down"
--fps-log --mute --save PATH`. Set `THROTTLE_BRAWL_HOME` to use a separate save folder.

Key bindings can be changed in the `settings.keys` section of the save file.
