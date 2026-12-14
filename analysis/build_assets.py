"""Runs the demo commands for real and writes assets/src/data.js (figures + GIFs read it).
   python analysis/bench.py && python analysis/build_assets.py && python assets/src/render.py && python assets/src/gif.py"""
import json, os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import beatsnap as bs

def sh(cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, shell=True)
    return (r.stdout + r.stderr).strip()

cmds = ["python analysis/make_demo.py",
        "python beatsnap.py plan out/demo.wav --fps 30 --n 4 --lead 2 --json out/plan.json --png assets/plan.png",
        "python -m pytest -q"]
term = [(c.replace("python ", "python ", 1), sh(c)) for c in cmds]

pl = json.load(open(os.path.join(ROOT, "out", "plan.json")))
y = bs.load_audio(os.path.join(ROOT, "out", "demo.wav"))
n = 900
seg = len(y) // n
wave = [round(float(np.abs(y[i * seg:(i + 1) * seg]).max()), 3) for i in range(n)]
demo = dict(dur=pl["dur"], fps=pl["fps"], bpm=pl["tempo"]["bpm"], beats=pl["beats"], downbeats=pl["downbeats"],
            onsets=pl["onsets"], picks=[{k: c[k] for k in ("t", "hit_frame", "cut_frame", "cut_t", "kind")} for c in pl["picks"]],
            wave=wave)
res = json.load(open(os.path.join(ROOT, "analysis", "results.json")))
with open(os.path.join(ROOT, "assets", "src", "data.js"), "w") as f:
    f.write("const R=" + json.dumps(res) + ";\nconst D=" + json.dumps(demo) + ";\nconst T=" + json.dumps(term) + ";\n")
print("\n\n".join(f"$ {c}\n{o}" for c, o in term))
