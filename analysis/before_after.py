"""Regenerate assets/before-after.png by running the tool on its own synthetic input.

    python analysis/before_after.py
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

BG, PANEL, FG, DIM = (22, 24, 29), (13, 17, 23), (201, 209, 217), (125, 133, 144)
RED, GREEN, AMBER = (255, 123, 114), (126, 231, 135), (240, 190, 90)
KO = "--ko" in sys.argv  # Korean twin: python analysis/before_after.py --ko -> before-after.ko.png
W, M, PW = 1600, 20, 770  # image width, margin, panel width


def font(size, mono=True, extra=None):
    if KO and not mono:
        extra = ["C:/Windows/Fonts/NotoSansKR-VF.ttf", "malgun.ttf", "NanumGothic.ttf", "NotoSansCJK-Regular.ttc"]
    names = extra or (["consola.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf", "Menlo.ttc"] if mono
             else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Helvetica.ttc"])
    for n in names:
        try:
            f = ImageFont.truetype(n, size)
            if "NotoSansKR" in n:
                f.set_variation_by_name("Medium" if size >= 24 else "Regular")  # 가변 글꼴 기본은 Thin
            return f
        except OSError:
            pass
    return ImageFont.load_default()


def _fit(t, f, w):
    """Hard-wrap one line to pixel width w; continuation lines are indented."""
    out = []
    while f.getlength(t) > w and len(t) > 4:
        k = len(t)
        while k > 1 and f.getlength(t[:k]) > w:
            k -= 1
        cut = t.rfind(" ", 0, k)
        k = cut if cut > k // 2 else k
        out.append(t[:k])
        t = "  " + t[k:].lstrip()
    return out + [t]


def term(lines, size=14, title="terminal", width=PW, min_h=0):
    """Render text lines (str or (str, color)) as a terminal-style panel image."""
    f, lh = font(size), int(size * 1.45)
    kf = font(size, False, ["malgun.ttf", "NanumGothic.ttf", "NotoSansCJK-Regular.ttc"])  # Hangul fallback
    rows = []
    for ln in lines:
        t, c = (ln, FG) if isinstance(ln, str) else ln
        ff = kf if any(ord(ch) > 127 for ch in t) else f
        rows += [(x, c, ff) for x in _fit(t, ff, width - 24)]
    h = max(34 + len(rows) * lh + 18, min_h)
    im = Image.new("RGB", (width, h), PANEL)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, width, 26], fill=(33, 38, 45))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([10 + i * 18, 8, 20 + i * 18, 18], fill=c)
    d.text((80, 5), title, font=font(13, False), fill=DIM)
    y = 34
    for t, c, ff in rows:
        d.text((12, y), t, font=ff, fill=c)
        y += lh
    return im


def _wrap(text, f, w):
    out, cur = [], ""
    for word in text.split():
        if f.getlength((cur + " " + word).strip()) > w:
            out.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    return out + [cur]


def compose(before, after, cap_b, cap_a, out):
    """Two labelled panels on a dark background, one caption under each, 1600 px wide."""
    panels = []
    for im in (before, after):
        if im.width != PW:
            im = im.resize((PW, round(im.height * PW / im.width)), Image.LANCZOS)
        panels.append(im)
    ph = max(p.height for p in panels)
    cf, lf = font(17, False), font(26, False)
    caps = [_wrap(c, cf, PW) for c in (cap_b, cap_a)]
    H = M + 44 + ph + 14 + 24 * max(len(c) for c in caps) + M
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for i, (p, label, col, cap) in enumerate(zip(panels, (("이전", "이후") if KO else ("Before", "After")), (RED, GREEN), caps)):
        x = M + i * (PW + M)
        d.text((x, M), label, font=lf, fill=col)
        img.paste(p, (x, M + 44))
        for j, ln in enumerate(cap):
            d.text((x, M + 44 + ph + 14 + j * 24), ln, font=cf, fill=(170, 177, 187))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    img.save(out)
    print("wrote", out, img.size)


import os, pathlib, subprocess, sys, tempfile, wave

import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from synth import make_track, write_wav  # noqa: E402  synthetic drum loop with known truth

tmp = pathlib.Path(tempfile.mkdtemp())
wav, png = tmp / "demo.wav", tmp / "plan.png"
y, truth = make_track(126.0, dur=16.0, snr_db=25, jitter_ms=4, seed=7)  # 126 BPM, light noise, 4 ms human jitter
write_wav(str(wav), y)
env = {**os.environ, "PYTHONUTF8": "1"}
r = subprocess.run([sys.executable, str(ROOT / "beatsnap.py"), "plan", str(wav), "--png", str(png)], capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT)
lines = r.stdout.strip().splitlines()

# before: the same audio the way an editor shows it, a plain waveform
with wave.open(str(wav)) as w:
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
    sr = w.getframerate()
x = x[::2] if w.getnchannels() == 2 else x
x /= np.abs(x).max()
WH = 150


def wave_strip(t0, t1):
    im = Image.new("RGB", (PW, WH), (250, 247, 242))
    d = ImageDraw.Draw(im)
    seg = x[int(t0 * sr):int(t1 * sr)]
    cols = np.array_split(seg, PW)
    for i, c in enumerate(cols):
        h = int(np.abs(c).max() * (WH / 2 - 14))
        d.line([(i, WH // 2 - h), (i, WH // 2 + h)], fill=(70, 70, 95))
    for s in range(int(t0), int(t1) + 1, 2):
        px = int((s - t0) / (t1 - t0) * PW)
        d.text((px + 3, 2), f"{s}s", font=font(12, False), fill=(110, 100, 90))
    return im


before = Image.new("RGB", (PW, WH * 2 + 8), BG)
before.paste(wave_strip(0, 8), (0, 0)); before.paste(wave_strip(8, 16), (0, WH + 8))

# after: the real plan picture, cut into the same two halves, with the tool's text under them
plan = Image.open(png).convert("RGB")
half = plan.width // 2
strips = [plan.crop((0, 30, half, plan.height)), plan.crop((half, 30, plan.width, plan.height))]  # row 0-30 is the title
strips = [s.resize((PW, round(s.height * PW / s.width))) for s in strips]
txt = term([("$ beatsnap plan demo.wav --png plan.png", DIM)] + [(l, GREEN) for l in lines], 12, "beatsnap")
after = Image.new("RGB", (PW, sum(s.height for s in strips) + 16 + txt.height), BG)
y0 = 0
for s in strips:
    after.paste(s, (0, y0)); y0 += s.height + 8
after.paste(txt, (0, y0))
compose(before, after,
        "합성 16초 드럼 루프(126 BPM, 잡음, 4 ms 지터)를 평범한 파형으로 두 줄로 나눠 보여 줘요. 어느 봉우리가 박자이고 마디선은 어디일까요?" if KO else "A synthetic 16 s drum loop (126 BPM, noise, 4 ms jitter) as a plain waveform, split in two halves. Which peaks are the beat, and where is the bar line?",
        "그 오디오에 beatsnap plan을 돌린 실제 결과예요(같은 두 줄): 찾은 BPM, 모든 온셋, 프레임 번호가 붙은 컷 지점이에요(빨강 = 타격, 주황 = 컷, 보라 = 마디 첫 박)." if KO else "Real output of beatsnap plan on that audio, same halves: BPM found, every onset, and the chosen cut points with their frame numbers (red = hit, orange = cut, purple = downbeat).",
        str(ROOT / "assets" / ("before-after.ko.png" if KO else "before-after.png")))
