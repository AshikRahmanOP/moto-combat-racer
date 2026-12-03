"""Build the offline Windows release: regenerate data/audio/icon, run tests, PyInstaller (onedir),
smoke-test the frozen exe headlessly, then zip it.

Usage: python tools/build_exe.py [--skip-tests]
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from settings import TITLE, VERSION  # noqa: E402

NAME = TITLE.replace(" ", "")


def run(cmd, **kw):
    print(">", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT, **kw)


def main():
    py = sys.executable
    run([py, "tools/make_tracks.py"])
    run([py, "tools/make_audio.py"])
    run([py, "tools/make_icon.py"])
    if "--skip-tests" not in sys.argv:
        run([py, "-m", "pytest", "-q"])
    sep = ";" if os.name == "nt" else ":"
    run([py, "-m", "PyInstaller", "main.py", "--name", NAME, "--noconsole", "--onedir",
         "--icon", os.path.join("assets", "icon.ico"),
         "--add-data", f"assets{sep}assets", "--add-data", f"data{sep}data",
         "--exclude-module", "tkinter", "--exclude-module", "pytest",
         "--clean", "-y", "--log-level", "WARN"])
    dist = os.path.join(ROOT, "dist", NAME)
    for doc in ("README.md", "CREDITS.md"):
        shutil.copy(os.path.join(ROOT, doc), dist)

    # smoke test the frozen build from a clean temp copy with an isolated save folder
    tmp = tempfile.mkdtemp(prefix="tb_exe_")
    copy = os.path.join(tmp, NAME)
    shutil.copytree(dist, copy)
    env = dict(os.environ, THROTTLE_BRAWL_HOME=os.path.join(tmp, "home"))
    exe = os.path.join(copy, NAME + (".exe" if os.name == "nt" else ""))
    for args in (["--headless", "--frames", "120"],
                 ["--headless", "--scene", "race", "--autopilot", "--frames", "600", "--seed", "1"]):
        subprocess.run([exe] + args, check=True, env=env, cwd=copy)
    print("frozen exe smoke test OK")

    zip_base = os.path.join(ROOT, "dist", f"{NAME}-{VERSION}-win64")
    shutil.make_archive(zip_base, "zip", os.path.join(ROOT, "dist"), NAME)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"release: {zip_base}.zip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
