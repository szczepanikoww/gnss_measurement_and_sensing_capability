"""Ablation of the reconstructed GPSense on the pairs within a recording.

One step of the reconstruction is changed at a time (the rest as in gpsense_gestures.py):
  base  GPS + BeiDou, side (left/right of the person's axis) and elevation half (40 deg) with the larger variance,
        one signal (largest variance) per sector 30 x 20 deg, one template per class (averaged over K choices)
  (a)   all systems instead of GPS + BeiDou
  (b)   no selection of the side and of the elevation half (whole sky)
  (c)   no selection of one signal per sector (every signal is used)
  (d)   several templates per class (K_D training repetitions, DTW distance averaged) instead of one
  all   (a) + (b) + (c) + (d) together: DTW over every signal with several templates
Same sessions, interleaved split and two directions as gestures_pairs_in_recording.py (chance 50%).

Run: INZ_ROOT=<raw data> python scripts/run.py gpsense_ablation [--k 10]
Output: results/sensing/additional_analyses/gpsense_ablation.csv, .txt
"""
import argparse
import os
import sys
import time

_a = argparse.ArgumentParser()
_a.add_argument("--k", type=int, default=10, help="template choices averaged for the one-template variants")
_a.add_argument("--kd", type=int, default=5, help="templates per class in variant (d)")
_args = _a.parse_args()
sys.argv = sys.argv[:1]

import numpy as np
import pandas as pd
import paths
import gestures_pairs_in_recording as P

N, GG, M = P.N, P.GG, P.M
OUT = os.path.join(paths.REPO, "results", "sensing", "additional_analyses")
os.makedirs(OUT, exist_ok=True)
ALL_SYS = ("GPS", "BDS", "GAL", "GLO", "QZSS", "SBAS")
OPT = dict(all_sys=False, whole_sky=False, every_signal=False)
lines = []


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def sektory(d, nr, os_, grupa=None, w=""):
    syst = np.array([s.split()[0] in (ALL_SYS if OPT["all_sys"] else GG.SYS_GPSENSE) for s in d["syg"]])
    az, el, v = d["az0"][nr], d["el0"][nr], d["var" + w][nr]
    ok = syst & d["kompletny"][nr] & np.isfinite(az) & np.isfinite(el)
    dl = GG._strona(az, os_)
    lewa = dl > 0
    gora = el >= 40
    if OPT["whole_sky"]:
        grupa = ("all", "all")
        m = ok
    else:
        if grupa is None:
            sL, sP = v[ok & lewa], v[ok & ~lewa]
            st = bool(np.mean(sL) >= np.mean(sP)) if len(sL) and len(sP) else bool(len(sL))
            m1 = ok & (lewa == st)
            sG, sD = v[m1 & gora], v[m1 & ~gora]
            g = bool(np.mean(sG) >= np.mean(sD)) if len(sG) and len(sD) else bool(len(sG))
            grupa = (st, g)
        m = ok & (lewa == grupa[0]) & (gora == grupa[1])
    sek = {}
    for k in np.flatnonzero(m):
        if OPT["every_signal"]:
            sek[("S", d["syg"][k])] = (k, v[k])
            continue
        model = "D" if abs(dl[k]) < 90 else "R"
        key = (model, int(az[k] // 30), int(min(el[k], 89.9) // 20))
        if key not in sek or v[k] > sek[key][1]:
            sek[key] = (k, v[k])
    return grupa, sek


def odleglosci(test, nr, szablony, os_):
    """szablony: {class: [(d, n), ...]}; returns {class: mean weighted DTW over the templates}."""
    grupa, st = sektory(test, nr, os_)
    wynik = {}
    for c, lista in szablony.items():
        ds = []
        for dd, n in lista:
            s = sektory(dd, n, os_, grupa)[1]
            uz = sorted(set(st) & set(s))
            if not uz:
                continue
            tot = sum(s[j][1] for j in uz)
            X = np.array([test["Zc"][nr][:, st[j][0]] for j in uz])
            T = np.array([dd["Zc"][n][:, s[j][0]] for j in uz])
            wt = np.array([st[j][1] * s[j][1] / tot if tot > 0 else 0.0 for j in uz])
            ds.append(float(np.sum(GG.dtw_pary(X, T) * wt)))
        if ds:
            wynik[c] = float(np.mean(ds))
    return wynik


def zadanie(dd, os_, wybory):
    """wybory: list of lists of template positions; each inner list = templates used together."""
    ok = []
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        idx = {c: np.flatnonzero((dd["rnd"] == tr) & (dd["y"] == c)) for c in np.unique(dd["y"])}
        for nr in np.flatnonzero(dd["rnd"] == te):
            row = []
            for poz in wybory:
                sz = {c: [(dd, ix[min(p, len(ix) - 1)]) for p in poz] for c, ix in idx.items()}
                w = odleglosci(dd, nr, sz, os_)
                row.append(min(w, key=w.get) == dd["y"][nr] if w else False)
            ok.append(row)
    return np.array(ok, float)  # repetitions x choices


WARIANTY = [("base", {}, False), ("(a) all systems", dict(all_sys=True), False),
            ("(b) whole sky", dict(whole_sky=True), False), ("(c) every signal", dict(every_signal=True), False),
            ("(d) several templates", {}, True),
            ("all: (a)+(b)+(c)+(d)", dict(all_sys=True, whole_sky=True, every_signal=True), True)]

log(f"Reconstructed GPSense ablation, pairs within a recording (chance 50%); one-template variants averaged over "
    f"{_args.k} template choices, variant (d) = {_args.kd} templates per class (averaged DTW distance)")
rows = []
t0 = time.time()
P.DG.DNI.update({d: v[1] for d, v in P.DNI.items()})
for dz, (teren, opis) in P.DNI.items():
    os_ = M.OS_TEREN[teren]
    for dev in ("LC29H", "Pixel"):
        for s in P.DG.SESJE:
            d = N.wczytaj(dz, s, dev, log)
            if d is None:
                continue
            dd = P.z_podzialem(d, P.podzial_przeplatany(d))
            txt = []
            for nazwa, opt, wiele in WARIANTY:
                OPT.update(dict(all_sys=False, whole_sky=False, every_signal=False) | opt)
                wybory = [list(range(_args.kd))] if wiele else [[k] for k in range(_args.k)]
                acc = zadanie(dd, os_, wybory)
                k_mean = acc.mean()
                n = acc.shape[0]
                rows.append(dict(day=opis, place=teren, device=dev, recording=s, pair=P.PARY[s], variant=nazwa,
                                 n=n, accuracy=k_mean, acc_min_choice=acc.mean(0).min(),
                                 acc_max_choice=acc.mean(0).max()))
                txt.append(f"{nazwa.split()[0]} {k_mean:.0%}")
            log(f"  {opis:12s} {dev:6s} {s} {P.PARY[s]:22s} n {n:3d} | " + "  ".join(txt) +
                f"   [{time.time() - t0:.0f} s]")
            pd.DataFrame(rows).to_csv(os.path.join(OUT, "gpsense_ablation.csv"), index=False)

T = pd.DataFrame(rows)
T.to_csv(os.path.join(OUT, "gpsense_ablation.csv"), index=False)
log("\nMean over the 24 pairs (6 sessions x 4 pairs) per device, pooled accuracy with Wilson interval:")
for (dev, var), g in T.groupby(["device", "variant"], sort=False):
    k = float((g.accuracy * g.n).sum())
    n = int(g.n.sum())
    lo, hi = P.wilson(int(round(k)), n)
    pairs = g.groupby("pair").accuracy.mean()
    log(f"  {dev:6s} {var:24s} mean over pairs {g.accuracy.mean():.1%}, pooled {k / n:.1%} ({lo:.1%}-{hi:.1%}); "
        + ", ".join(f"{p} {v:.0%}" for p, v in pairs.items()))
with open(os.path.join(OUT, "gpsense_ablation.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
