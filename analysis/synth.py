"""Synthetic drum tracks with known ground truth (beat times, hit times, BPM). Pure numpy."""
import numpy as np

SR = 22050
PATTERNS = ("four", "halftime", "hats_only")


def _env(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def _voice(kind, rng):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    if kind == "kick":      # 150 -> 50 Hz sweep
        f = 50 + 100 * np.exp(-t / 0.03)
        return 0.9 * _env(n, 0.07) * np.sin(2 * np.pi * np.cumsum(f) / SR)
    if kind == "snare":     # noise burst + 180 Hz body
        return 0.6 * _env(n, 0.05) * (0.7 * rng.standard_normal(n) + 0.5 * np.sin(2 * np.pi * 180 * t))
    h = np.diff(rng.standard_normal(n + 1))   # hat: high-passed noise
    return 0.25 * _env(n, 0.02) * h


def make_track(bpm, dur=24.0, pattern="four", swing=0.0, snr_db=None, jitter_ms=0.0, seed=0, offset=None):
    """Returns (y, truth). swing = delay of the off-eighth as a fraction of the eighth (1/3 = triplet feel).
    snr_db = white-noise level relative to the RMS of the drums (None = a tiny noise floor only).
    truth = dict(bpm, offset, beats=[s], hits=[(s, kind)], onsets=[s] with simultaneous voices merged)."""
    rng = np.random.default_rng(seed)
    p = 60.0 / bpm
    off = float(rng.uniform(0.1, 0.6) if offset is None else offset)
    n_beats = int((dur - off) / p)
    hits = []
    for k in range(n_beats):
        beat = off + k * p
        pos = k % 4                       # beat in the bar
        if pattern == "four":
            hits.append((beat, "kick"))
            if pos in (1, 3):
                hits.append((beat, "snare"))
        elif pattern == "halftime":       # kick on 1, snare on 3: the tempo-octave trap
            if pos == 0:
                hits.append((beat, "kick"))
            if pos == 2:
                hits.append((beat, "snare"))
        hits.append((beat, "hat"))
        hits.append((beat + p * (0.5 + swing * 0.5), "hat"))   # swing 1/3 -> off-eighth at 2/3 of the beat
    if jitter_ms:
        shift = {}                    # one shift per time slot, so voices that hit together stay together
        hits = [(t + shift.setdefault(round(t, 4), rng.normal(0, jitter_ms / 1000)), kd) for t, kd in hits]
    hits = sorted((t, kd) for t, kd in hits if 0 < t < dur - 0.3)
    y = np.zeros(int(dur * SR) + SR)
    for t, kd in hits:
        v = _voice(kd, rng) * rng.uniform(0.85, 1.15)
        i = int(round(t * SR))
        y[i:i + len(v)] += v[:len(y) - i]
    y = y[:int(dur * SR)]
    sigma = 0.003
    if snr_db is not None:
        sigma = float(np.sqrt(np.mean(y ** 2))) * 10 ** (-snr_db / 20)
    y = y + sigma * rng.standard_normal(len(y))
    y = y / max(1.0, float(np.abs(y).max()) / 0.95)
    onsets = []                       # simultaneous voices are one onset
    for t, _ in hits:
        if not onsets or t - onsets[-1] > 0.01:
            onsets.append(t)
    return y.astype(np.float32), dict(bpm=bpm, offset=off, beats=[off + k * p for k in range(n_beats)],
                                      hits=hits, onsets=onsets)


def write_wav(path, y):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
