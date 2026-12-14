"""Benchmark beatsnap on synthetic drum tracks with known ground truth.
   python analysis/bench.py            -> analysis/results.json (+ prints a summary)
Everything is generated in code (analysis/synth.py): no audio files, no downloads."""
import json, os, platform, statistics as st, sys, tempfile, time, datetime
import numpy as np
import scipy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import beatsnap as bs
from synth import make_track, write_wav
from metrics import bpm_class, onset_f1

BPMS = [72.5, 83, 94.3, 100, 108.7, 117, 123.4, 128, 135.2, 144, 152.6, 161, 169.8, 176]
SEEDS = (1, 2)
FPS, LEAD = 30, 2
CONDITIONS = {   # name: make_track kwargs
    "clean":          dict(pattern="four"),
    "clean_halftime": dict(pattern="halftime"),
    "hats_only":      dict(pattern="hats_only"),
    "noise_20dB":     dict(pattern="four", snr_db=20),
    "noise_10dB":     dict(pattern="four", snr_db=10),
    "noise_0dB":      dict(pattern="four", snr_db=0),
    "noise_10dB_halftime": dict(pattern="halftime", snr_db=10),
    "swing_triplet":  dict(pattern="four", swing=1 / 3),
    "jitter_10ms":    dict(pattern="four", jitter_ms=10),
}


def run_condition(kw):
    rows = []
    for bpm in BPMS:
        for seed in SEEDS:
            y, tr = make_track(bpm, seed=seed, **kw)
            pl = bs.analyze(y, fps=FPS, lead=LEAD)
            est = pl["tempo"]["bpm"]
            p, r, f1, errs = onset_f1([o[0] for o in pl["onsets"]], tr["onsets"])
            on = np.array(tr["onsets"])
            pick_err = [float(np.min(abs(on - c["t"]))) for c in pl["picks"]]
            # the snapped frame vs the frame of the nearest true onset
            fr_off = [c["hit_frame"] - int(np.floor(on[np.argmin(abs(on - c["t"]))] * FPS + 0.5)) for c in pl["picks"]]
            rows.append(dict(bpm=bpm, seed=seed, est=est, cls=bpm_class(est, bpm), f1=f1, precision=p, recall=r,
                             med_err_ms=1000 * float(np.median(errs)) if len(errs) else None,
                             picks=len(pl["picks"]), pick_on_onset=sum(e < 0.025 for e in pick_err),
                             pick_frame_off=fr_off,
                             cut_ok=all(c["cut_frame"] == c["hit_frame"] - LEAD for c in pl["picks"])))
    n = len(rows)
    allerr = [r["med_err_ms"] for r in rows if r["med_err_ms"] is not None]
    allfr = [d for r in rows for d in r["pick_frame_off"]]
    return dict(
        n=n, exact=sum(r["cls"] == "exact" for r in rows), octave=sum(r["cls"] == "octave" for r in rows),
        other=sum(r["cls"] == "other" for r in rows),
        f1_mean=float(np.mean([r["f1"] for r in rows])), precision_mean=float(np.mean([r["precision"] for r in rows])),
        recall_mean=float(np.mean([r["recall"] for r in rows])),
        onset_bias_ms_median=float(np.median(allerr)) if allerr else None,
        picks=sum(r["picks"] for r in rows), picks_within_25ms=sum(r["pick_on_onset"] for r in rows),
        pick_frame_exact=sum(d == 0 for d in allfr), pick_frame_within1=sum(abs(d) <= 1 for d in allfr),
        cut_is_hit_minus_lead=all(r["cut_ok"] for r in rows),
        octave_cases=[(r["bpm"], r["est"]) for r in rows if r["cls"] != "exact"],
        pick_frame_off_hist={str(k): allfr.count(k) for k in sorted(set(allfr))},
    )


def runtime(minutes=1.0, reps=5):
    y, _ = make_track(120.0, dur=60 * minutes, seed=3)
    path = os.path.join(tempfile.mkdtemp(), "t.wav"); write_wav(path, y)
    ana, full = [], []
    for _ in range(reps):
        t = time.perf_counter(); bs.analyze(y); ana.append(time.perf_counter() - t)
        t = time.perf_counter(); bs.plan(path); full.append(time.perf_counter() - t)
    return dict(audio_seconds=60 * minutes, reps=reps, analyze_s_median=st.median(ana), plan_from_wav_s_median=st.median(full),
                analyze_s_per_audio_minute=st.median(ana) / minutes, plan_from_wav_s_per_audio_minute=st.median(full) / minutes)


if __name__ == "__main__":
    res = dict(date=datetime.date.today().isoformat(), python=platform.python_version(), numpy=np.__version__,
               scipy=scipy.__version__, machine=platform.processor() or platform.machine(), os=platform.platform(),
               track_seconds=24.0, bpms=BPMS, seeds=list(SEEDS), tolerance_ms=50, conditions={})
    for name, kw in CONDITIONS.items():
        res["conditions"][name] = run_condition(kw)
        c = res["conditions"][name]
        print(f"{name:22s} exact {c['exact']:2d}/{c['n']}  octave {c['octave']:2d}  other {c['other']:2d}  F1 {c['f1_mean']:.3f}  "
              f"bias {c['onset_bias_ms_median']:.1f} ms  picks<25ms {c['picks_within_25ms']}/{c['picks']}")
    res["runtime"] = {str(m): runtime(m, reps=3 if m > 1 else 5) for m in (1, 2, 5)}
    cs = res["conditions"].values()
    tot = lambda k: sum(c[k] for c in cs)
    res["summary"] = dict(tracks=tot("n"), exact=tot("exact"), octave=tot("octave"), other=tot("other"),
                          picks=tot("picks"), picks_within_25ms=tot("picks_within_25ms"),
                          pick_frame_exact=tot("pick_frame_exact"), pick_frame_within1=tot("pick_frame_within1"),
                          f1_min=min(c["f1_mean"] for c in cs), f1_max=max(c["f1_mean"] for c in cs),
                          audio_minutes=tot("n") * 24 / 60)
    print(res["summary"]); print({k: round(v["analyze_s_per_audio_minute"], 3) for k, v in res["runtime"].items()})
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1)
