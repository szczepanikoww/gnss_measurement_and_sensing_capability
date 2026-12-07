"""All-signal pattern with the features computed in geometric groups
of signals, and with GPS signals only.

The all-signal pattern (gestures_new_day_3methods.cechy_rozklad) takes, for each second of the gesture window, seven
features of the distribution of the z-scores over ALL signals (5 percentiles, mean |z|, share of |z| > 1.5). Here
the same seven features are computed separately in groups of signals defined by the position of the satellite
relative to the person (az / el at the cue, person axis: room 225 deg, garden 240 deg, both measured):
  all        one group = all signals (the method of the thesis; reproduces its numbers)
  sides x el four groups: left / right of the person's axis x elevation below / above 40 deg
  cone       two groups: the person's cone (|az - axis| <= 30 deg and el < 35 deg) and the rest
  GPS only   one group of the GPS signals only (GPS repeats its geometry after one sidereal day)
A group with fewer than 3 signals at a second gives missing features, which the classifier skips (as before).
The identity of the satellite is still not used.

Tests (same classifier, splits and chance levels as in the thesis):
  pairs  within a recording, interleaved split, both directions, 6 sessions with random order (chance 50%)
  S3     8 classes on another day: trained on all other sessions without 17.10, frozen (chance 12.5%)
  sid    room 14.11 tested with a model trained on room 13.11 (same sidereal time, ~20 min apart) or on
         room 15.11 (about 6.5 h apart in sidereal time), and 13.11 with 14.11 / 15.11

Run: INZ_ROOT=<raw data> python scripts/run.py gestures_geometric_groups
Output: results/sensing/additional_analyses/geometric_groups.csv, geometric_groups.txt
"""
import os
import sys
import time

sys.argv = sys.argv[:1]
import numpy as np
import pandas as pd
from scipy import stats
import paths
import gestures_pairs_in_recording as P

N, GG, M, DG = P.N, P.GG, P.M, P.DG
OUT = os.path.join(paths.REPO, "results", "sensing", "additional_analyses")
os.makedirs(OUT, exist_ok=True)
DNI = {"2410": "ogrod", "1311": "pokoj", "1411sw": "pokoj", "1411og": "ogrod", "1511sw": "pokoj", "1511og": "ogrod"}
OPIS = {"2410": "Outdoor 24.10", "1311": "Indoor 13.11", "1411sw": "Indoor 14.11", "1411og": "Outdoor 14.11",
        "1511sw": "Indoor 15.11", "1511og": "Outdoor 15.11"}
QS, MIN_SYG = M.QS, M.MIN_SYG
lines = []


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def grupy(d, os_, tryb):
    """list of boolean masks (repetitions x signals), one per group."""
    az, el = np.asarray(d["az0"], float), np.asarray(d["el0"], float)
    ok = np.isfinite(az) & np.isfinite(el)
    dl = GG._strona(az, os_)
    if tryb == "all":
        return [np.ones_like(ok)]
    if tryb == "GPS only":
        gps = np.array([s.split()[0] == "GPS" for s in d["syg"]])
        return [np.broadcast_to(gps, ok.shape)]
    if tryb == "sides x el":
        return [ok & (dl > 0) & (el < 40), ok & (dl > 0) & (el >= 40),
                ok & (dl <= 0) & (el < 40), ok & (dl <= 0) & (el >= 40)]
    if tryb == "cone":
        st = ok & (np.abs(dl) <= 30) & (el < 35)
        return [st, ok & ~st]
    raise ValueError(tryb)


def cechy(d, os_, tryb, pole="z"):
    Z = np.asarray(d[pole], float)
    n_, lw, _ = Z.shape
    G = grupy(d, os_, tryb)
    k = len(QS) + 2
    out = np.full((n_, len(G) * lw * k), np.nan)
    for gi, g in enumerate(G):
        for n in range(n_):
            for t in range(lw):
                v = Z[n, t][g[n]]
                v = v[np.isfinite(v)]
                if len(v) < MIN_SYG:
                    continue
                j = (gi * lw + t) * k
                out[n, j:j + k] = [*np.quantile(v, QS), np.mean(np.abs(v)), np.mean(np.abs(v) > 1.5)]
    return out


def klasyfikuj(dane, osie, trm, tem, tryb, pole="z"):
    F = np.concatenate([cechy(d, o, tryb, pole) for d, o in zip(dane, osie)])
    mu = np.nanmean(F[trm], 0)
    sd = np.nanstd(F[trm], 0) + 1e-6
    X = ((F - mu) / sd)[:, None, :]
    y = np.concatenate([np.asarray(d["y"], dtype=object) for d in dane])
    ok, pred, _ = N.klasyfikuj(X, y, trm, tem)
    return np.asarray(ok, bool)


def n_grupa(d, os_, tryb):
    return float(np.mean([g.sum(1).mean() for g in grupy(d, os_, tryb)][0]))


TRYBY = ["all", "sides x el", "cone", "GPS only"]
t0 = time.time()
DG.DNI.update({d: OPIS[d] for d in DNI})
D = {}
for dz in DNI:
    for dev in ("LC29H", "Pixel"):
        for s in DG.SESJE:
            d = N.wczytaj(dz, s, dev, log)
            if d is not None:
                D[(dz, dev, s)] = d
log(f"Loaded {len(D)} recordings ({time.time() - t0:.0f} s)")
rows = []

# ---- pairs within a recording
log("\nPairs within a recording (chance 50%), accuracy per mode:")
for (dz, dev, s), d in D.items():
    os_ = M.OS_TEREN[DNI[dz]]
    dd = P.z_podzialem(d, P.podzial_przeplatany(d))
    r = np.asarray(dd["rnd"])
    res = {}
    for tryb in TRYBY:
        ok = np.concatenate([klasyfikuj([dd], [os_], r == tr, r == te, tryb)
                             for tr, te in (("r1", "r2"), ("r2", "r1"))])
        res[tryb] = ok.mean()
        rows.append(dict(test="pairs", day=OPIS[dz], device=dev, recording=s, pair=P.PARY[s], mode=tryb,
                         correct=int(ok.sum()), n=len(ok), accuracy=ok.mean()))
    cone_n = np.mean(grupy(d, os_, "cone")[0].sum(1))
    log(f"  {OPIS[dz]:13s} {dev:6s} {s} {P.PARY[s]:22s} " + "  ".join(f"{t} {v:.0%}" for t, v in res.items())
        + f"   (cone: {cone_n:.1f} signals)")


# ---- 8 classes on another day, S3 (all other sessions without 17.10)
def osiem(test_dz, train_dz, dev, tryb, pole="z"):
    tr = [D[(z, dev, s)] for z in train_dz for s in DG.SESJE if (z, dev, s) in D]
    te = [D[(test_dz, dev, s)] for s in DG.SESJE if (test_dz, dev, s) in D]
    if len(te) < 4 or not tr:
        return None
    osie = [M.OS_TEREN[DNI[z]] for z in train_dz for s in DG.SESJE if (z, dev, s) in D] + \
           [M.OS_TEREN[DNI[test_dz]]] * len(te)
    n_tr = sum(len(d["y"]) for d in tr)
    n = n_tr + sum(len(d["y"]) for d in te)
    trm = np.arange(n) < n_tr
    return klasyfikuj(tr + te, osie, trm, ~trm, tryb, pole)


log("\n8 classes on another day, S3 = all other sessions without 17.10 (chance 12.5%):")
for dev in ("LC29H", "Pixel"):
    for tryb in TRYBY:
        accs = []
        for dz in DNI:
            ok = osiem(dz, [z for z in DNI if z != dz], dev, tryb)
            if ok is None:
                continue
            accs.append(ok.mean())
            rows.append(dict(test="8 classes S3", day=OPIS[dz], device=dev, mode=tryb, correct=int(ok.sum()),
                             n=len(ok), accuracy=ok.mean()))
        a = np.array(accs)
        h = stats.t.ppf(0.975, len(a) - 1) * a.std(ddof=1) / np.sqrt(len(a))
        log(f"  {dev:6s} {tryb:11s} mean over {len(a)} days {a.mean():.1%} (t-CI {a.mean() - h:.1%}-{a.mean() + h:.1%}); "
            + ", ".join(f"{v:.0%}" for v in a))

# ---- sidereal time
log("\nSidereal time (room; 13.11 and 14.11 recorded at nearly the same sidereal time, 15.11 about 6.5 h apart):")
for dev in ("LC29H", "Pixel"):
    for tryb in ("all", "GPS only"):
        for test, train, lab in (("1411sw", "1311", "same sidereal time"), ("1411sw", "1511sw", "6.5 h apart"),
                                 ("1311", "1411sw", "same sidereal time"), ("1311", "1511sw", "6.5 h apart")):
            ok = osiem(test, [train], dev, tryb)
            if ok is None:
                continue
            lo, hi = P.wilson(int(ok.sum()), len(ok))
            rows.append(dict(test="sidereal", day=OPIS[test], train=OPIS[train], relation=lab, device=dev, mode=tryb,
                             correct=int(ok.sum()), n=len(ok), accuracy=ok.mean(), ci_lo=lo, ci_hi=hi))
            log(f"  {dev:6s} {tryb:9s} test {OPIS[test]} <- train {OPIS[train]} ({lab:18s}): "
                f"{ok.mean():.1%} ({lo:.0%}-{hi:.0%}, n {len(ok)})")

T = pd.DataFrame(rows)
T.to_csv(os.path.join(OUT, "geometric_groups.csv"), index=False)
log("\nSummary, pairs within a recording (mean over the pairs; per pair type):")
pp = T[T.test == "pairs"]
for (dev, tryb), g in pp.groupby(["device", "mode"], sort=False):
    log(f"  {dev:6s} {tryb:11s} mean {g.accuracy.mean():.1%} | " +
        ", ".join(f"{p} {v:.0%}" for p, v in g.groupby("pair").accuracy.mean().items()))
with open(os.path.join(OUT, "geometric_groups.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
