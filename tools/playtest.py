#!/usr/bin/env python3
"""Play L in MAME from a command script (see playtest.lua). Needs a TEST=1 build.

usage: playtest.py IMAGE SCRIPT OUTDIR [--boot "BASICSG2 LGAME"] [--seconds N] [--snap] [--marks LO-HI]
Writes OUTDIR/transcript.txt.
"""
import argparse, os, shutil, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
# RM480Z_MAME: a MAME with the rm480z driver; RM480Z_ROMS: its rompath (with rm480z.zip).
# Either may be set in the environment or in local.env (KEY=value lines) at the top of the project.
_local = {}
_lf = HERE.parent / "local.env"
if _lf.exists():
    for _l in _lf.read_text().splitlines():
        if "=" in _l and not _l.lstrip().startswith("#"):
            _k, _v = _l.split("=", 1)
            _local[_k.strip()] = _v.strip()
MAME = os.environ.get("RM480Z_MAME", _local.get("RM480Z_MAME", "mame"))
ROMS = os.environ.get("RM480Z_ROMS", _local.get("RM480Z_ROMS", "roms"))

ap = argparse.ArgumentParser()
ap.add_argument("image"); ap.add_argument("script"); ap.add_argument("outdir")
ap.add_argument("--boot", default="BASICSG2 LGAME")
ap.add_argument("--seconds", type=float, default=3600)
ap.add_argument("--snap", action="store_true")
ap.add_argument("--marks", help="hex address range lo-hi holding the program's idle markers")
a = ap.parse_args()
out = Path(a.outdir)
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)
img = out / "a.imd"
shutil.copyfile(a.image, img); img.chmod(0o644)
env = dict(os.environ, L_BOOT=a.boot, L_SCRIPT=str(Path(a.script).resolve()), L_LOG=str((out / "transcript.txt").resolve()),
           SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
if a.marks:
    env["L_MARKS"] = a.marks
if a.snap:
    env["L_SNAP"] = "1"
r = subprocess.run([MAME, "rm480z", "-rompath", ROMS, "-flop1", str(img.resolve()), "-autoboot_script",
                    str(HERE / "playtest.lua"), "-skip_gameinfo", "-video", "none", "-sound", "none", "-nothrottle",
                    "-seconds_to_run", f"{a.seconds:g}"], cwd=out, env=env, capture_output=True, text=True)
(out / "mame.log").write_text(r.stdout + r.stderr)
print("\n".join(l for l in r.stdout.splitlines() if "playtest" in l))
