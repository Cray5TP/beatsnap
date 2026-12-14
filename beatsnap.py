"""beatsnap: audio -> onsets, BPM, beat grid -> the 3-5 hits worth cutting on -> cut frames snapped to them -> JSON (+ plot).

numpy + scipy only (no librosa). ffmpeg is needed only for non-WAV input and for `check`.

Rules of thumb it encodes:
  - Don't cut on every beat. Pick the 3-5 biggest hits and land them frame-exact.
  - The cut goes 1-3 frames *before* the sound onset (cut_frame = hit_frame - lead).
    A flash or hard clip goes on the onset frame itself (hit_frame).

  python beatsnap.py plan  AUDIO --fps 30 [--t0 S --dur S] [--n 4] [--lead 2] [--bpm 114.9] --json p.json --png p.png
  python beatsnap.py check VIDEO --plan p.json --png c.png   # re-measure screen changes + audio onsets in a render and compare to the plan
  python beatsnap.py selftest                                # synthetic click track: is BPM / offset right?
"""
import argparse, json, math, os, subprocess, sys, wave
import numpy as np
from scipy.signal import stft, correlate
from scipy.ndimage import maximum_filter1d, uniform_filter1d

SR, HOP, NFFT = 22050, 128, 1024


# -- audio ---------------------------------------------------------------------------
def load_audio(path, t0=0.0, dur=None, sr=SR):
    """Mono float32 at `sr`. 22.05 kHz 16-bit WAVs are read directly; anything else goes through ffmpeg."""
    if str(path).lower().endswith(".wav"):
        with wave.open(str(path), "rb") as w:
            if w.getframerate() == sr and w.getsampwidth() == 2:
                w.setpos(min(int(t0 * sr), w.getnframes()))
                raw = w.readframes(int(dur * sr) if dur else w.getnframes())
                x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
                return x.reshape(-1, w.getnchannels()).mean(1)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-i", str(path)]
    if dur:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    try:
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    except FileNotFoundError:
        raise RuntimeError("ffmpeg not found: needed for non-WAV input (or use a 22.05 kHz 16-bit WAV)") from None
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def onset_env(y, sr=SR, hop=HOP):
    """Spectral flux (sum of positive log-magnitude increases). full = all bands, low = below 150 Hz (kick).
    One step = hop/sr seconds. The third value is the time shift from an STFT frame start to where the flux peak sits."""
    _, _, Z = stft(y, sr, nperseg=NFFT, noverlap=NFFT - hop, boundary=None, padded=False)
    mag = np.log1p(100 * np.abs(Z))
    d = np.maximum(np.diff(mag, axis=1), 0)
    f = np.fft.rfftfreq(NFFT, 1 / sr)
    full = np.concatenate([[0], d.sum(0)])
    low = np.concatenate([[0], d[f < 150].sum(0)])
    # the flux peaks when the sound enters at 3/4 of the window, i.e. NFFT/4 later than the window centre
    return full, low, (0.75 * NFFT) / sr


def pick_peaks(env, sr=SR, hop=HOP, wait=0.07, delta=0.07, win=0.5):
    """Local maxima above a moving average by `delta` (normalised). Parabolic interpolation gives sub-step times."""
    e = env / (env.max() + 1e-9)
    w = max(int(wait * sr / hop), 1)
    mx = maximum_filter1d(e, 2 * w + 1)
    avg = uniform_filter1d(e, max(int(win * sr / hop), 1))
    idx = np.where((e == mx) & (e > avg + delta) & (e > 0.05))[0]
    out = []
    for k in idx:
        off = 0.0
        if 0 < k < len(e) - 1:
            a, b, c = e[k - 1], e[k], e[k + 1]
            den = a - 2 * b + c
            off = 0.5 * (a - c) / den if abs(den) > 1e-9 else 0.0
        out.append(((k + off) * hop / sr, float(e[k])))
    return out


def rms_jump(y, t, sr=SR, w=0.25):
    """Loudness in the w seconds after t minus the w seconds before (dB). Finds drops and big hits."""
    i, n = int(t * sr), int(w * sr)
    a, b = y[max(i - n, 0):i], y[i:i + n]
    db = lambda x: 20 * math.log10(float(np.sqrt(np.mean(x ** 2))) + 1e-6) if len(x) else -120.0
    return db(b) - db(a)


# -- tempo ---------------------------------------------------------------------------
def coherence(times, w, period):
    """How well onsets sit on a grid of `period` (0 = random, 1 = perfect) and the grid phase (offset in seconds)."""
    z = np.sum(w * np.exp(2j * np.pi * times / period)) / (np.sum(w) + 1e-9)
    return abs(z), (np.angle(z) / (2 * np.pi) * period) % period


def beat_phase(t, w, kt, kw, p):
    """Find the phase on the eighth-note grid first (off-beat hi-hats would otherwise wipe out the beat phase),
    then decide between that phase and half a beat later by the summed strength of low (kick) onsets.
    With no kick, use all-band onsets."""
    c2, ph8 = coherence(t, w, p / 2)
    tt, ww = (kt, kw) if len(kt) >= 4 else (t, w)

    def on_grid(ph):
        d = (tt - ph) % p
        return float(np.sum(ww[np.minimum(d, p - d) < 0.04]))
    a, b = ph8 % p, (ph8 + p / 2) % p
    return (a if on_grid(a) >= on_grid(b) else b), c2


def estimate_tempo(onsets, env, kicks=(), sr=SR, hop=HOP, bpm_min=70, bpm_max=180, bpm=None):
    """Candidates = autocorrelation peaks of the onset envelope; each is refined over +-3% in 0.05 BPM steps by
    how well kicks (beat) and all onsets (eighths) sit on the grid. A mild prior toward 120 BPM
    (log-normal, sd = 1 octave) reduces double/half-tempo confusion."""
    t = np.array([o[0] for o in onsets]); w = np.array([o[1] for o in onsets])
    kt = np.array([o[0] for o in kicks]); kw = np.array([o[1] for o in kicks])
    if len(t) < 4:
        return dict(bpm=bpm or 120.0, offset=0.0, conf=0.0, beat_coh=0.0, eighth_coh=0.0, candidates=[])

    def score(b):
        p = 60 / b
        c1, _ = coherence(kt, kw, p) if len(kt) >= 4 else coherence(t, w, p)
        ph, c2 = beat_phase(t, w, kt, kw, p)
        prior = math.exp(-0.5 * (math.log2(b / 120)) ** 2)
        return 0.6 * c1 + 0.4 * c2, ph, c1, c2, prior
    if bpm:
        s, ph, c1, c2, _ = score(bpm)
        return dict(bpm=bpm, offset=float(ph), conf=float(s), beat_coh=float(c1), eighth_coh=float(c2),
                    candidates=[(bpm, round(float(s), 3))])
    e = np.maximum(env - uniform_filter1d(env, int(sr / hop)), 0)
    ac = correlate(e, e, "full", method="fft")[len(e) - 1:]   # FFT: direct np.correlate is O(n^2), slow on long audio
    lag = lambda b: 60 / b * sr / hop
    lo, hi = int(lag(bpm_max)), int(math.ceil(lag(bpm_min)))
    seg = ac[lo:hi + 1]
    pk = [lo + i for i in range(1, len(seg) - 1) if seg[i] >= seg[i - 1] and seg[i] >= seg[i + 1]]
    pk = sorted(pk, key=lambda L: -ac[L])[:6] or [int(lag(120))]
    cands = []
    for L in pk:
        b0 = 60 / (L * hop / sr)
        for b in np.arange(b0 * 0.97, b0 * 1.03, 0.05):
            if bpm_min <= b <= bpm_max:
                s, ph, c1, c2, prior = score(b)
                cands.append((float(b), s * (0.85 + 0.15 * prior), ph, c1, c2))
    cands.sort(key=lambda c: -c[1])
    best = cands[0]
    alt = []  # up to 3 distinct tempo candidates (more than 4% apart): if tempo is ambiguous, pick one with --bpm
    for c in cands:
        if all(abs(c[0] - a[0]) / a[0] > 0.04 for a in alt):
            alt.append(c)
        if len(alt) == 3:
            break
    return dict(bpm=round(best[0], 2), offset=float(best[2]), conf=float(best[1]),
                beat_coh=float(best[3]), eighth_coh=float(best[4]),
                candidates=[(round(a[0], 2), round(float(a[1]), 3)) for a in alt])


def grid(bpm, offset, dur, onsets):
    p = 60 / bpm
    beats = np.arange(offset - p * math.floor(offset / p), dur + 1e-6, p)
    t = np.array([o[0] for o in onsets]); w = np.array([o[1] for o in onsets])

    def near(b):
        if not len(t):
            return 0.0
        j = int(np.argmin(abs(t - b)))
        return w[j] if abs(t[j] - b) < 0.05 else 0.0
    # downbeat = the one of 4 phases with the largest summed onset strength
    ph = int(np.argmax([sum(near(b) for b in beats[q::4]) for q in range(4)])) if len(beats) >= 4 else 0
    return beats, beats[ph::4], np.arange(beats[0], dur + 1e-6, p / 2)


# -- choosing hits -------------------------------------------------------------------
def analyze(y, fps=30, n=4, lead=2, min_gap=1.0, edge=0.25, bpm=None, bpm_min=70, bpm_max=180,
            prefer=None, t0=0.0, source=""):
    """Plan for a mono float signal `y` at SR. prefer = rough times (s) you want to hit: for each, the
    highest-scoring onset within +-0.35 s is taken."""
    dur = len(y) / SR
    env, low, tc = onset_env(y)
    ons = [(t + tc, s) for t, s in pick_peaks(env)]
    lows = [(t + tc, s) for t, s in pick_peaks(low)]
    tempo = estimate_tempo(ons, env, lows, bpm=bpm, bpm_min=bpm_min, bpm_max=bpm_max)
    beats, downs, eighths = grid(tempo["bpm"], tempo["offset"], dur, ons)
    lowt = np.array([a for a, _ in lows])

    def info(t, s):
        g = float(np.min(abs(eighths - t))) if len(eighths) else 9.0
        kick = bool(len(lowt) and np.min(abs(lowt - t)) < 0.03)
        down = bool(len(downs) and np.min(abs(downs - t)) < 0.05)
        jump = rms_jump(y, t)
        score = s * (1 + 0.6 * kick + 0.4 * down + 0.5 * (g < 0.04)) + 0.03 * max(jump, 0)
        return dict(t=round(t, 4), strength=round(s, 3), kick=kick, downbeat=down,
                    grid_err_ms=round(g * 1000, 1), rms_jump_db=round(jump, 1), score=round(score, 3))
    cand = [info(t, s) for t, s in ons if edge <= t <= dur - edge]
    picks = []
    if prefer:
        for want in prefer:
            near = [c for c in cand if abs(c["t"] - want) <= 0.35]
            if near:   # penalise distance from the wanted time (sigma 0.12 s): prefer an on-time beat to a stronger off-beat hit
                picks.append(max(near, key=lambda c: c["score"] * math.exp(-((c["t"] - want) / 0.12) ** 2)))
    else:
        for c in sorted(cand, key=lambda c: -c["score"]):
            if all(abs(c["t"] - q["t"]) >= min_gap for q in picks):
                picks.append(c)
            if len(picks) == n:
                break
    picks.sort(key=lambda c: c["t"])
    drop = max(cand, key=lambda c: c["rms_jump_db"])["t"] if cand else None
    for c in picks:
        c["hit_frame"] = int(math.floor(c["t"] * fps + 0.5))   # flash / hard clip = same frame as the sound
        c["cut_frame"] = c["hit_frame"] - lead                 # cut = `lead` frames earlier
        c["cut_t"] = round(c["cut_frame"] / fps, 4)
        c["kind"] = ("drop" if drop is not None and abs(c["t"] - drop) < 1e-3
                     else "down" if c["downbeat"] else "kick" if c["kick"] else "onset")
    return dict(audio=str(source), t0=t0, dur=round(dur, 4), fps=fps, lead=lead,
                tempo=tempo, period=round(60 / tempo["bpm"], 5), eighth=round(30 / tempo["bpm"], 5),
                beats=[round(float(b), 4) for b in beats], downbeats=[round(float(b), 4) for b in downs],
                beat_frames=[int(math.floor(b * fps + 0.5)) for b in beats],
                onsets=[(round(t, 4), round(s, 3)) for t, s in ons],
                kicks=[round(t, 4) for t, _ in lows], drop=drop, picks=picks)


def plan(audio, fps=30, t0=0.0, dur=None, n=4, lead=2, min_gap=1.0, edge=0.25, bpm=None,
         bpm_min=70, bpm_max=180, prefer=None):
    y = load_audio(audio, t0, dur)
    return analyze(y, fps, n, lead, min_gap, edge, bpm, bpm_min, bpm_max, prefer, t0, os.path.basename(str(audio)))


def onset_grid_stats(pl, min_strength=0.15):
    """How closely onsets sit on the eighth grid: mean distance (ms) vs. the random expectation (eighth length / 4)."""
    e = np.array(pl["beats"][0] + np.arange(-2, 2000) * pl["eighth"]) if pl["beats"] else np.array([0.0])
    d = [float(np.min(abs(e - t))) for t, s in pl["onsets"] if s > min_strength]
    return dict(mean_ms=round(1000 * float(np.mean(d)), 1) if d else None, random_ms=round(1000 * pl["eighth"] / 4, 1))


# -- render check --------------------------------------------------------------------
def frame_diff(video, w=108, h=192):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    return np.concatenate([[0], np.abs(np.diff(fr, axis=0)).mean((1, 2))])


def check(video, plan_path, png=None, tol=1, events=None):
    """For each planned cut, find the frame with the biggest picture change within +-4 frames and the audio onset
    within +-60 ms. events = frame key to compare instead (e.g. 'hit_frame'). Also exposes AAC delay after muxing."""
    pl = json.load(open(plan_path, encoding="utf-8"))
    fps, key = pl["fps"], events or "cut_frame"
    d = frame_diff(video)
    y = load_audio(video)
    env, _, tc = onset_env(y)
    ons = [(t + tc, s) for t, s in pick_peaks(env)]
    rows = []
    for c in pl["picks"]:
        want = c.get("visual_frame", c[key])  # optional: the frame where the render really changes
        lo, hi = max(want - 4, 0), min(want + 5, len(d))
        vf = lo + int(np.argmax(d[lo:hi])) if hi > lo else -1
        near = [t for t, s in ons if abs(t - c["t"]) < 0.06]
        at = min(near, key=lambda t: abs(t - c["t"])) if near else None
        rows.append(dict(t=c["t"], event=c.get("event", ""), want_frame=want, video_frame=vf, video_err=vf - want,
                         audio_t=None if at is None else round(at, 4),
                         audio_err_ms=None if at is None else round(1000 * (at - c["t"]), 1),
                         video_lead_frames=None if at is None else round(at * fps - vf, 2)))
    ok = all(abs(r["video_err"]) <= tol for r in rows) and \
        all(r["audio_err_ms"] is not None and abs(r["audio_err_ms"]) < 25 for r in rows)
    if png:
        draw(y, pl, png, diff=d, measured_onsets=ons, title=os.path.basename(str(video)) + ("  OK" if ok else "  NG"))
    return dict(video=os.path.basename(str(video)), ok=ok, rows=rows)


# -- plot ----------------------------------------------------------------------------
def draw(y, pl, png, diff=None, measured_onsets=None, title="", W=2200):
    from PIL import Image, ImageDraw, ImageFont
    fps, dur = pl["fps"], len(y) / SR
    rows = 3 if diff is not None else 2
    top = 64
    H = top + 160 * rows + 10
    im = Image.new("RGB", (W, H), (250, 247, 242)); g = ImageDraw.Draw(im)
    f = ImageFont.load_default(size=22); fs = ImageFont.load_default(size=15)
    L, R = 70, W - 20
    X = lambda t: L + (R - L) * t / max(dur, 1e-9)
    lab = int(round(fps)) * max(1, math.ceil(dur / 20))       # label every ~20th tick
    tick = 1 if dur <= 20 else int(round(fps))                # long audio: one tick per second
    for k in range(0, int(dur * fps) + 1, tick):              # frame ticks: short per frame, long per 10
        x = X(k / fps)
        g.line([(x, top - 18), (x, top - 12 if k % (10 * tick) else top - 4)], fill=(160, 150, 140))
        if k % lab == 0:
            g.text((x + 2, top - 36), f"{k}f" if dur <= 20 else f"{k / fps:.0f}s", font=fs, fill=(120, 110, 100))
    bottom = top + 160 * rows - 10
    for b in pl["beats"]:
        g.line([(X(b), top), (X(b), bottom)], fill=(205, 205, 220), width=1)
    for b in pl["downbeats"]:
        g.line([(X(b), top), (X(b), bottom)], fill=(130, 120, 200), width=2)
    n = R - L; seg = max(len(y) // n, 1); mid = top + 75   # row 1: waveform
    for i in range(n):
        s = y[i * seg:(i + 1) * seg]
        if len(s):
            g.line([(L + i, mid - 70 * float(s.max())), (L + i, mid - 70 * float(s.min()))], fill=(70, 70, 90))
    t2 = top + 160                                              # row 2: planned onsets (bars), onsets re-measured in a render (dots)
    for t, s in pl["onsets"]:
        g.line([(X(t), t2 + 150), (X(t), t2 + 150 - 140 * s)], fill=(90, 160, 110), width=2)
    for t, s in measured_onsets or []:
        g.ellipse([X(t) - 3, t2 + 4, X(t) + 3, t2 + 10], fill=(30, 110, 60))
    if diff is not None:                                        # row 3: picture change (frame difference)
        t3 = top + 320; m = float(diff.max()) + 1e-9
        g.line([(X(i / fps), t3 + 150 - 140 * float(v) / m) for i, v in enumerate(diff)], fill=(200, 110, 40), width=2)
    for c in pl["picks"]:
        xh, xc = X(c["hit_frame"] / fps), X(c["cut_frame"] / fps)
        g.line([(xc, top), (xc, bottom)], fill=(240, 150, 30), width=3)
        g.line([(xh, top), (xh, bottom)], fill=(220, 40, 50), width=3)
        g.text((xh + 4, top + 2), f"{c['t']:.3f}s {c['kind']}", font=fs, fill=(200, 30, 40))
    tp = pl["tempo"]
    g.text((L, 2), f"{title}   BPM {tp['bpm']}  offset {tp['offset']:.3f}s  conf {tp['conf']:.2f}   "
                   f"red = hit (onset frame)  orange = cut (-{pl['lead']}f)  purple = downbeat", font=f, fill=(40, 30, 50))
    for i, lab in enumerate(["waveform", "onsets", "picture change"][:rows]):
        g.text((6, top + 160 * i + 64), lab, font=fs, fill=(90, 80, 70))
    os.makedirs(os.path.dirname(os.path.abspath(png)), exist_ok=True)
    im.save(png)


# -- self test -----------------------------------------------------------------------
def selftest():
    import tempfile
    bpm, off, dur = 114.9, 0.37, 12.0
    p = 60 / bpm
    y = 0.01 * np.random.default_rng(0).standard_normal(int(dur * SR))
    for k in range(40):
        for sub, amp, fq in ((0, 0.9, 60), (0.5, 0.35, 3000)):    # beat = low kick, off-eighth = high hi-hat
            st = off + (k + sub) * p
            if st < dur - 0.2:
                i, n = int(st * SR), int(0.08 * SR)
                y[i:i + n] += amp * np.exp(-np.arange(n) / (0.015 * SR)) * np.sin(2 * np.pi * fq * np.arange(n) / SR)
    path = os.path.join(tempfile.gettempdir(), "beatsnap_selftest.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    pl = plan(path, fps=30, n=4)
    got = pl["tempo"]
    e = abs(got["offset"] - off) % p
    err_off = min(e, p - e)
    print("selftest bpm", got["bpm"], "(want 114.9)", "offset err ms", round(err_off * 1000, 1),
          "picks", [c["t"] for c in pl["picks"]], "grid", onset_grid_stats(pl))
    assert abs(got["bpm"] - bpm) < 0.5 and err_off < 0.015, got
    print("OK")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Find the hits worth cutting on and snap cut frames to them.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan"); a.add_argument("audio"); a.add_argument("--fps", type=float, default=30)
    a.add_argument("--t0", type=float, default=0); a.add_argument("--dur", type=float)
    a.add_argument("--n", type=int, default=4); a.add_argument("--lead", type=int, default=2)
    a.add_argument("--min-gap", type=float, default=1.0); a.add_argument("--bpm", type=float)
    a.add_argument("--bpm-min", type=float, default=70); a.add_argument("--bpm-max", type=float, default=180)
    a.add_argument("--prefer", type=float, nargs="*"); a.add_argument("--json"); a.add_argument("--png")
    c = sub.add_parser("check"); c.add_argument("video"); c.add_argument("--plan", required=True)
    c.add_argument("--png"); c.add_argument("--json"); c.add_argument("--events")
    sub.add_parser("selftest")
    o = ap.parse_args(argv)
    if o.cmd == "selftest":
        return selftest()
    if o.cmd == "plan":
        pl = plan(o.audio, o.fps, o.t0, o.dur, o.n, o.lead, o.min_gap, bpm=o.bpm,
                  bpm_min=o.bpm_min, bpm_max=o.bpm_max, prefer=o.prefer)
        pl["grid_stats"] = onset_grid_stats(pl)
        if o.json:
            json.dump(pl, open(o.json, "w", encoding="utf-8"), indent=1)
        if o.png:
            draw(load_audio(o.audio, o.t0, o.dur), pl, o.png, title=os.path.basename(o.audio))
        tp = pl["tempo"]
        print(f"BPM {tp['bpm']} offset {tp['offset']:.3f} conf {tp['conf']:.2f} candidates {tp['candidates']} grid {pl['grid_stats']}")
        for p in pl["picks"]:
            print(f"  {p['t']:7.3f}s  hit {p['hit_frame']:4d}f  cut {p['cut_frame']:4d}f  {p['kind']:5s} "
                  f"strength {p['strength']:.2f} grid {p['grid_err_ms']}ms loudness {p['rms_jump_db']:+.1f}dB")
        return
    res = check(o.video, o.plan, o.png, events=o.events)
    if o.json:
        json.dump(res, open(o.json, "w", encoding="utf-8"), indent=1)
    print("OK" if res["ok"] else "NG", res["video"])
    for r in res["rows"]:
        print("  ", r)


if __name__ == "__main__":
    main()
