"""Scoring helpers: BPM class and onset F1 (greedy one-to-one matching)."""
import numpy as np


def bpm_class(est, true, tol=0.02):
    """exact = within 2% | octave = 2x or 0.5x | other."""
    if abs(est / true - 1) <= tol:
        return "exact"
    if abs(est / true - 2) <= 2 * tol or abs(est / true - 0.5) <= tol:
        return "octave"
    return "other"


def onset_f1(det, truth, tol=0.05):
    """Each truth onset matches at most one detection within +-tol seconds (nearest first).
    Returns precision, recall, F1 and the signed errors (s) of the matched pairs."""
    det, truth = np.sort(np.asarray(det, float)), np.sort(np.asarray(truth, float))
    used = np.zeros(len(det), bool)
    errs = []
    for t in truth:
        if not len(det):
            break
        d = np.where(used, np.inf, abs(det - t))
        j = int(np.argmin(d))
        if d[j] <= tol:
            used[j] = True
            errs.append(det[j] - t)
    tp = len(errs)
    p = tp / max(len(det), 1)
    r = tp / max(len(truth), 1)
    return p, r, (2 * p * r / (p + r) if p + r else 0.0), np.array(errs)
