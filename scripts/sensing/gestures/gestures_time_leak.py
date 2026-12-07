"""Time leak in the room session of 17.10 (classes recorded in blocks).

Each 17.10 gesture recording has four blocks of 50 repetitions: class A, class B (round 1), then class B, class A
(round 2, reverse order). Class A therefore forms the first and the last block, about 16 min apart. The same
all-signal pattern classifier as for the pairs (gestures_pairs_in_recording.py: interleaved split of the
repetitions, trained on one half and tested on the other, both ways) is asked to tell the FIRST block of class A
from the LAST block of class A. The movement is the same, so any accuracy above 50% comes from the time of the
recording (satellite geometry, C/N0 level), not from the movement. For comparison: the usual pair task (class A vs
class B) in the same recording, with the same classifier. Level control = the same classifier on the C/N0 level
before the cue.

Run: INZ_ROOT=<raw data> python scripts/run.py gestures_time_leak
Output: results/sensing/additional_analyses/time_leak_1710.csv, time_leak_1710.txt
"""
import os
import sys

sys.argv = sys.argv[:1]
import numpy as np
import pandas as pd
import paths
import gestures_pairs_in_recording as P

N = P.N
OUT = os.path.join(paths.REPO, "results", "sensing", "additional_analyses")
os.makedirs(OUT, exist_ok=True)
PARY = {"g1": "wave L / wave R", "g2": "arm up / knee up", "g3": "squat / stand up", "g4": "turn / walk"}
lines = []


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def podzbior(d, m):
    n = len(d["y"])
    out = {}
    for k, v in d.items():
        if isinstance(v, np.ndarray) and v.ndim >= 1 and v.shape[0] == n:
            out[k] = v[m]
        elif isinstance(v, (list, tuple)) and len(v) == n and k in ("y", "t", "rnd"):
            out[k] = np.asarray(v, dtype=object)[m]
        else:
            out[k] = v
    return out


def wynik(dd, pole):
    pred, prw, _ = P.podnosna(dd, pole)
    ok = pred == prw
    k, n = int(ok.sum()), len(ok)
    lo, hi = P.wilson(k, n)
    return k, n, lo, hi


log("Time leak, room 17.10 (classes in blocks): same movement, first vs last block (chance 50%)")
rows = []
for dev in ("LC29H", "Pixel"):
    for s in ("g1", "g2", "g3", "g4"):
        d = N.wczytaj("1710", s, dev, log)
        if d is None:
            continue
        y = np.asarray(d["y"], dtype=object)
        r = np.asarray(d["rnd"]).astype(str)
        t = np.asarray(d["t"], float)
        A = y[np.argmin(t)]
        mA = y == A
        dA = podzbior(d, mA)
        dA["y"] = np.where(r[mA] == "r1", "first block", "last block").astype(object)
        gap = (t[mA & (r == "r2")].min() - t[mA & (r == "r1")].max()) / 60
        dA = P.z_podzialem(dA, P.podzial_przeplatany(dA))
        dP = P.z_podzialem(d, P.podzial_przeplatany(d))
        res = {}
        for lab, dd, pole in (("same class, first vs last block", dA, "z"),
                              ("same class, level control", dA, "lev"),
                              ("pair A vs B (usual task)", dP, "z"),
                              ("pair A vs B, level control", dP, "lev")):
            try:
                k, n, lo, hi = wynik(dd, pole)
            except Exception as e:
                log(f"  {dev} {s} {lab}: ERROR {type(e).__name__}: {e}")
                continue
            res[lab] = (k, n, lo, hi)
            rows.append(dict(device=dev, recording=s, pair=PARY[s], class_tested=A, task=lab, correct=k, n=n,
                             accuracy=k / n, ci_lo=lo, ci_hi=hi, p_binomial=P.binom_p(k, n, 0.5),
                             gap_min=round(gap, 1), n_signals=len(d["syg"])))
        txt = "  ".join(f"{lab}: {k}/{n} {k / n:.0%} ({lo:.0%}-{hi:.0%})" for lab, (k, n, lo, hi) in res.items())
        log(f"  {dev:6s} {s} {PARY[s]:17s} class {A!s:14s} gap {gap:4.1f} min, {len(d['syg'])} signals | {txt}")

T = pd.DataFrame(rows)
T.to_csv(os.path.join(OUT, "time_leak_1710.csv"), index=False)
m = T[T.task == "same class, first vs last block"]
log(f"\n  same class, first vs last block: range {m.accuracy.min():.0%}-{m.accuracy.max():.0%}, "
    f"pooled {m.correct.sum() / m.n.sum():.0%} ({m.correct.sum()}/{m.n.sum()})")
m = T[T.task == "pair A vs B (usual task)"]
log(f"  pair A vs B (usual task):        range {m.accuracy.min():.0%}-{m.accuracy.max():.0%}, "
    f"pooled {m.correct.sum() / m.n.sum():.0%}")
with open(os.path.join(OUT, "time_leak_1710.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
