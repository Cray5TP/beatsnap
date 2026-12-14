import json, os, subprocess, sys, time
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "analysis"))
import beatsnap as bs
from synth import make_track, write_wav
from metrics import bpm_class, onset_f1


def run(bpm, **kw):
    y, tr = make_track(bpm, seed=kw.pop("seed", 1), **kw)
    return y, tr, bs.analyze(y)


def test_synth_is_deterministic_and_has_truth():
    a, ta = make_track(120, seed=5)
    b, tb = make_track(120, seed=5)
    assert np.array_equal(a, b) and ta["onsets"] == tb["onsets"]
    assert len(a) == int(24 * bs.SR) and len(ta["beats"]) > 40


def test_metrics():
    assert bpm_class(120, 120.5) == "exact" and bpm_class(240, 120) == "octave"
    assert bpm_class(60, 120) == "octave" and bpm_class(90, 120) == "other"
    p, r, f1, e = onset_f1([1.0, 2.04, 5.0], [1.0, 2.0, 3.0])
    assert (p, r) == (2 / 3, 2 / 3) and abs(f1 - 2 / 3) < 1e-9 and len(e) == 2


@pytest.mark.parametrize("bpm", [94.3, 100, 128, 144, 170])
def test_bpm_exact_clean(bpm):
    _, _, pl = run(bpm)
    assert bpm_class(pl["tempo"]["bpm"], bpm) == "exact", pl["tempo"]


@pytest.mark.parametrize("bpm", [100, 128, 152.6])
def test_halftime_pattern_is_not_halved(bpm):
    _, _, pl = run(bpm, pattern="halftime")
    assert bpm_class(pl["tempo"]["bpm"], bpm) == "exact"


@pytest.mark.parametrize("kw", [dict(snr_db=10), dict(swing=1 / 3), dict(jitter_ms=10), dict(pattern="hats_only")])
def test_bpm_robust_to_noise_swing_jitter(kw):
    _, _, pl = run(117, **kw)
    assert bpm_class(pl["tempo"]["bpm"], 117) == "exact"


def test_slow_tempo_is_doubled_known_limit():
    # documented limit: 72.5 BPM with eighth-note hats is reported as ~145
    _, tr, pl = run(72.5)
    assert bpm_class(pl["tempo"]["bpm"], 72.5) == "octave"
    # ...and --bpm fixes it, with a sane grid offset
    y, _ = make_track(72.5, seed=1)
    fixed = bs.analyze(y, bpm=72.5)["tempo"]
    p = 60 / 72.5
    e = abs(fixed["offset"] - tr["offset"]) % p
    assert fixed["bpm"] == 72.5 and min(e, p - e) < 0.02


@pytest.mark.parametrize("kw", [dict(), dict(snr_db=10), dict(snr_db=0)])
def test_onset_f1_within_50ms(kw):
    y, tr, pl = run(128, **kw)
    _, _, f1, errs = onset_f1([o[0] for o in pl["onsets"]], tr["onsets"])
    assert f1 > 0.97
    assert abs(np.median(errs)) < 0.012   # onset times are within 12 ms of truth


def test_picks_snap_to_true_onsets():
    y, tr = make_track(128, seed=2)
    pl = bs.analyze(y, fps=30, n=4, lead=2, min_gap=1.0)
    assert len(pl["picks"]) == 4
    on = np.array(tr["onsets"])
    ts = [c["t"] for c in pl["picks"]]
    assert all(b - a >= 1.0 for a, b in zip(ts, ts[1:]))
    for c in pl["picks"]:
        assert c["cut_frame"] == c["hit_frame"] - 2
        assert abs(c["cut_t"] - c["cut_frame"] / 30) < 1e-3
        true_frame = int(np.floor(on[np.argmin(abs(on - c["t"]))] * 30 + 0.5))
        assert abs(c["hit_frame"] - true_frame) <= 1
        assert np.min(abs(on - c["t"])) < 0.025


def test_prefer_picks_near_requested_times():
    y, tr = make_track(120, seed=3)
    pl = bs.analyze(y, prefer=[5.0, 12.0])
    assert [round(c["t"]) for c in pl["picks"]] in ([5, 12], [5, 13], [4, 12], [4, 13])
    assert all(abs(c["t"] - w) <= 0.35 for c, w in zip(pl["picks"], [5.0, 12.0]))


def test_silence_does_not_crash():
    pl = bs.analyze(np.zeros(bs.SR * 3, np.float32))
    assert pl["picks"] == [] and pl["tempo"]["conf"] == 0.0


def test_load_audio_wav_slice(tmp_path):
    y, _ = make_track(120, dur=6)
    path = tmp_path / "a.wav"; write_wav(path, y)
    x = bs.load_audio(path, t0=1.0, dur=2.0)
    assert len(x) == 2 * bs.SR and np.abs(x - y[bs.SR:3 * bs.SR]).max() < 1e-3


def test_non_wav_without_ffmpeg_says_so(tmp_path, monkeypatch):
    def boom(*a, **k): raise FileNotFoundError
    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(RuntimeError, match="ffmpeg"):
        bs.load_audio(tmp_path / "x.mp3")


def test_cli_plan_writes_json_and_png(tmp_path, capsys):
    y, tr = make_track(128, dur=12)
    wav = tmp_path / "a.wav"; write_wav(wav, y)
    js, png = tmp_path / "p.json", tmp_path / "p.png"
    bs.main(["plan", str(wav), "--fps", "24", "--n", "3", "--lead", "1", "--json", str(js), "--png", str(png)])
    pl = json.load(open(js))
    assert pl["fps"] == 24 and len(pl["picks"]) == 3 and pl["audio"] == "a.wav"
    assert all(c["cut_frame"] == c["hit_frame"] - 1 for c in pl["picks"])
    assert png.stat().st_size > 5000 and "BPM" in capsys.readouterr().out


def test_selftest(capsys):
    bs.selftest()
    assert "OK" in capsys.readouterr().out


def test_runtime_budget():
    y, _ = make_track(120, dur=30)
    t = time.perf_counter(); bs.analyze(y); dt = time.perf_counter() - t
    assert dt / 0.5 < 10, f"{dt / 0.5:.1f} s per audio minute"   # measured ~0.5 s/min; generous for slow CI
