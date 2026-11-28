#!/usr/bin/env python3
"""Run a disc image in MAME's rm480z headless, typing commands; copy back the written image.

usage: mame480z.py IMAGE OUTDIR [--type "TEXT" --at SECONDS]... [--snap t,t] [--seconds N] [--window]
Text may contain \\n for Return. The image is copied to OUTDIR/a.imd; MAME writes to that copy.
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

FIELDS = [": *", "[ {", "] }", "/ ?", "@ `", "^ ~", "; +", ", <", "- =", ". >", "0 _", "1 !", '2 "', "3 #",
          "4 $", "5 %", "6 &", "7 '", "8 (", "9 )"]
KEY = {}
for f in FIELDS:
    KEY[f[0]] = f
    KEY[f[2]] = "Shift+" + f
for c in "abcdefghijklmnopqrstuvwxyz":
    KEY[c] = KEY[c.upper()] = f"{c} {c.upper()}"   # Caps Lock is on at boot on the 480Z? typed as-is
KEY[" "] = "Space"
KEY["\n"] = "Carriage Return"


def keys_for(text, t0, step):
    out, t = [], t0
    for ch in text:
        out.append(f"{t:.2f}:{KEY[ch]}")
        t += step
    return out, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("outdir")
    ap.add_argument("--type", action="append", default=[])
    ap.add_argument("--at", action="append", type=float, default=[])
    ap.add_argument("--step", type=float, default=0.25)
    ap.add_argument("--snap", default="")
    ap.add_argument("--seconds", type=float, default=40)
    ap.add_argument("--window", action="store_true")
    ap.add_argument("--wav")
    a = ap.parse_args()
    out = Path(a.outdir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    img = out / "a.imd"
    shutil.copyfile(a.image, img); img.chmod(0o644)
    keys, t = ["2.0:b B"], 11.0
    for i, txt in enumerate(a.type):
        t = a.at[i] if i < len(a.at) else t + 1.0
        k, t = keys_for(txt.replace("\\n", "\n"), t, a.step)
        keys += k
    env = dict(os.environ, DEMO_KEYS=";".join(keys), DEMO_SNAP=a.snap)
    args = [MAME, "rm480z", "-rompath", ROMS, "-flop1", str(img.resolve()),
            "-autoboot_script", str(HERE / "harness.lua"), "-skip_gameinfo"]
    if a.window:
        args += ["-window", "-nomax"]
    else:
        env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        args += ["-video", "none", "-sound", "none", "-nothrottle", "-seconds_to_run", f"{a.seconds:g}"]
    if a.wav:
        args += ["-wavwrite", str(Path(a.wav).resolve())]
    r = subprocess.run(args, cwd=out, env=env, capture_output=not a.window, text=True)
    if not a.window:
        (out / "mame.log").write_text(r.stdout + r.stderr)
        for l in r.stdout.splitlines():
            if "harness" in l or "DBG" in l:
                print(l)
    for s in sorted((out / "snap" / "rm480z").glob("*.png")) if (out / "snap").exists() else []:
        print(s)


if __name__ == "__main__":
    main()
