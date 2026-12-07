"""Plain DTW on the 1 Hz data, pairs within a recording.

The reconstructed GPSense compares spline-interpolated (25 Hz) complex waveforms of a few selected signals. This
variant removes all of its steps at once except the template matching itself: the input is the z-score of the C/N0
change of EVERY signal in the six 1 Hz samples of the gesture window (the input of the all-signal pattern), the
distance between two repetitions is the sum over the signals present in both of the DTW distance of their six-sample
sequences, and a test repetition is assigned to the class with the smaller mean distance to the training
repetitions of that class (all training repetitions are templates), or to the class of its nearest training
repetition (1-NN). Same sessions, interleaved split and two directions as gestures_pairs_in_recording.py.

Run: INZ_ROOT=<raw data> GG_DANE=<gesture data of all days> python scripts/run.py gestures_dtw_1hz
Output: results/sensing/additional_analyses/dtw_1hz.csv, .txt
"""
import os
import sys

sys.argv = sys.argv[:1]
import numpy as np
import pandas as pd
import paths
import gestures_pairs_in_recording as P

N, GG, M, DG = P.N, P.GG, P.M, P.DG
OUT = os.path.join(paths.REPO, "results", "sensing", "additional_analyses")
lines = []


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def dtw_all(A, B):
    """A: (n, L, S), B: (m, L, S) -> (n, m) sum over common finite signals of the DTW of the L-sample sequences."""
    n, L, S = A.shape
    m = B.shape[0]
    C = np.abs(A[:, None, :, None, :] - B[None, :, None, :, :])  # n, m, L, L, S
    D = np.full((n, m, L + 1, L + 1, S), np.inf)
    D[:, :, 0, 0, :] = 0
    for i in range(1, L + 1):
        for j in range(1, L + 1):
            D[:, :, i, j, :] = C[:, :, i - 1, j - 1, :] + np.minimum(
                np.minimum(D[:, :, i - 1, j, :], D[:, :, i, j - 1, :]), D[:, :, i - 1, j - 1, :])
    d = D[:, :, L, L, :]
    ok = np.isfinite(d)
    return np.where(ok, d, 0).sum(-1) / np.maximum(ok.sum(-1), 1)


DG.DNI.update({d: v[1] for d, v in P.DNI.items()})
rows = []
log("Plain DTW on the 1 Hz z-scores of all signals, pairs within a recording (chance 50%)")
for dz, (teren, opis) in P.DNI.items():
    for dev in ("LC29H", "Pixel"):
        for s in DG.SESJE:
            d = N.wczytaj(dz, s, dev, log)
            if d is None:
                continue
            dd = P.z_podzialem(d, P.podzial_przeplatany(d))
            Z = np.asarray(dd["z"], float)
            y = np.asarray(dd["y"], dtype=object)
            r = np.asarray(dd["rnd"])
            ok_mean, ok_nn = [], []
            for tr, te in (("r1", "r2"), ("r2", "r1")):
                trm, tem = r == tr, r == te
                Dm = dtw_all(Z[tem], Z[trm])
                ytr = y[trm]
                kl = sorted(set(ytr))
                srd = np.stack([Dm[:, ytr == c].mean(1) for c in kl], 1)
                ok_mean += list(np.array(kl, dtype=object)[srd.argmin(1)] == y[tem])
                ok_nn += list(ytr[Dm.argmin(1)] == y[tem])
            for lab, ok in (("DTW 1 Hz, mean distance to all templates", ok_mean), ("DTW 1 Hz, 1-NN", ok_nn)):
                ok = np.asarray(ok)
                rows.append(dict(day=opis, device=dev, recording=s, pair=P.PARY[s], variant=lab, n=len(ok),
                                 accuracy=ok.mean()))
            log(f"  {opis:12s} {dev:6s} {s} {P.PARY[s]:22s} mean-dist {np.mean(ok_mean):.0%}  1-NN {np.mean(ok_nn):.0%}")
T = pd.DataFrame(rows)
T.to_csv(os.path.join(OUT, "dtw_1hz.csv"), index=False)
log("\nMean over the 24 pairs:")
for (dev, v), g in T.groupby(["device", "variant"]):
    log(f"  {dev:6s} {v:42s} {g.accuracy.mean():.1%} | " +
        ", ".join(f"{p} {a:.0%}" for p, a in g.groupby("pair").accuracy.mean().items()))

# ---- 8 classes on another day (S3: all other sessions without 17.10), signals matched by name
DNI8 = {"2410": "ogrod", "1311": "pokoj", "1411sw": "pokoj", "1411og": "ogrod", "1511sw": "pokoj", "1511og": "ogrod"}
OPIS8 = {"2410": "Outdoor 24.10", "1311": "Indoor 13.11", "1411sw": "Indoor 14.11", "1411og": "Outdoor 14.11",
         "1511sw": "Indoor 15.11", "1511og": "Outdoor 15.11"}
DG.DNI.update(OPIS8)
D = {}
for dz in DNI8:
    for dev in ("LC29H", "Pixel"):
        for s in DG.SESJE:
            d = N.wczytaj(dz, s, dev, lambda *_: None)
            if d is not None:
                D[(dz, dev, s)] = d


def dist_named(dte, dtr, chunk=20):
    """mean over common signals (by name) of the DTW distance, (n_test, n_train)."""
    a, b = list(dte["syg"]), list(dtr["syg"])
    wsp = [x for x in a if x in set(b)]
    if not wsp:
        return np.full((len(dte["y"]), len(dtr["y"])), np.nan)
    ia, ib = [a.index(x) for x in wsp], [b.index(x) for x in wsp]
    A = np.asarray(dte["z"], float)[:, :, ia]
    B = np.asarray(dtr["z"], float)[:, :, ib]
    return np.concatenate([dtw_all(A[i:i + chunk], B) for i in range(0, len(A), chunk)])


log("\n8 classes on another day (S3), plain DTW 1 Hz, signals matched by name, mean distance to the class (chance 12.5%):")
for dev in ("LC29H", "Pixel"):
    accs = []
    for dz in DNI8:
        te = [D[(dz, dev, s)] for s in DG.SESJE if (dz, dev, s) in D]
        tr = [D[(z, dev, s)] for z in DNI8 if z != dz for s in DG.SESJE if (z, dev, s) in D]
        ok = []
        for dte in te:
            sumy, liczby = {}, {}
            for dtr in tr:
                Dm = dist_named(dte, dtr)
                ytr = np.asarray(dtr["y"], dtype=object)
                for c in set(ytr):
                    v = Dm[:, ytr == c]
                    sumy[c] = sumy.get(c, 0) + np.nansum(v, 1)
                    liczby[c] = liczby.get(c, 0) + np.isfinite(v).sum(1)
            kl = sorted(sumy)
            srd = np.stack([sumy[c] / np.maximum(liczby[c], 1) for c in kl], 1)
            ok += list(np.array(kl, dtype=object)[srd.argmin(1)] == np.asarray(dte["y"], dtype=object))
        acc = float(np.mean(ok))
        accs.append(acc)
        rows.append(dict(day=OPIS8[dz], device=dev, recording="8 classes", pair="S3", variant="DTW 1 Hz, 8 classes S3",
                         n=len(ok), accuracy=acc))
        log(f"  {dev:6s} {OPIS8[dz]:14s} {acc:.1%} (n {len(ok)})")
    log(f"  {dev:6s} mean over {len(accs)} days {np.mean(accs):.1%}")
T = pd.DataFrame(rows)
T.to_csv(os.path.join(OUT, "dtw_1hz.csv"), index=False)
with open(os.path.join(OUT, "dtw_1hz.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
