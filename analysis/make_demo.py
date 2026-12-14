"""Writes out/demo.wav: a 16 s synthetic drum loop (126 BPM, light noise, 4 ms human jitter) with known truth."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from synth import make_track, write_wav

y, tr = make_track(126.0, dur=16.0, snr_db=25, jitter_ms=4, seed=7)
out = os.path.join(os.path.dirname(HERE), "out"); os.makedirs(out, exist_ok=True)
write_wav(os.path.join(out, "demo.wav"), y)
print(f"wrote out/demo.wav: 16 s, truth {tr['bpm']} BPM, {len(tr['onsets'])} onsets")
