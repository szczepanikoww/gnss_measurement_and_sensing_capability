"""GPSense (reimplementation, methods.md 4.2) - pairs within one recording - with different upsampling methods.

The GPSense pipeline is the one of gpsense_gestures.py, unchanged:
  amplitude A/A0 and carrier phase -> z = A/A0 * exp(j*phase) - 1 (context +/-4 s, baseline = seconds -1, 0),
  upsampling of z to 25 Hz  <-- ONLY THIS STEP IS REPLACED (originally: not-a-knot cubic spline, _spline_c),
  GPS + BDS only, sky half (left / right of the person) and upper / lower part chosen by variance,
  in each sector (30 deg azimuth x 20 deg elevation, direct / reflected) the signal with the largest variance,
  DTW of each sector against ONE template per class (k-th repetition of that class in the training half),
  weighted sum of DTW distances, smallest wins.
The split is the one of gestures_pairs_in_recording.py: interleaved A/B in each class (odd / even repetitions),
both directions; main result = template k = 0 (as in results/sensing/gestures_gpsense), plus the mean over
K = 10 template choices.

Upsampling is applied to the real and the imaginary part of z separately (the original spline is linear, so it
did the same). For "raw 1 Hz" GPSense works on the 6 original samples of the window.

Usage:  py -3.14 gpsense_upsampling.py [--sesje ...] [--metody ...] [--k 10]
"""
import argparse
import datetime as dt
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import pandas as pd

import upsampling_methods as U

W = U.W
import data_gpsense_gestures as DG
import gpsense_gestures as GG

OUT = os.environ.get("UPS_OUT", os.path.join(U.REPO, "results", "sensing", "upsampling_methods", "upsampling_gestures"))
OS_TEREN = {"indoor": GG.OS_OSOBY["1710"], "outdoor": GG.OS_OSOBY["2410"]}
L, FS, P = GG.L, GG.FS, GG.P

DG.ustaw_dzien = U.ustaw
W.lc29h = U._lc29h_repo
_dekoduj = DG.msm7.dekoduj


def _dekoduj_repo(path, dzien):
    if not os.path.exists(path):
        path = os.path.join(os.path.dirname(path), "lc29h", "raw.bin")
    return _dekoduj(path, dzien)


DG.msm7.dekoduj = _dekoduj_repo

METODA = {"m": "cubic"}
_orig_spline_c = GG._spline_c


def _interp_c(z, S):
    m_ = METODA["m"]
    if m_ == "raw":
        return z[P + 2:P + 2 + L]
    if m_ == "orig":
        return _orig_spline_c(z, S)
    off = np.arange(-1 - P, L + P + 1)
    xq = 1 + np.arange((L - 1) * FS + 1) / FS
    near = np.rint(xq + 1e-9).astype(int) - off[0]
    out = np.full((len(xq), S), np.nan + 0j)
    M = np.isfinite(z.real)
    pat, inv = np.unique(M.T, axis=0, return_inverse=True); inv = np.asarray(inv).ravel()
    for pi, m in enumerate(pat):
        if m.sum() < 2:
            continue
        cols = np.flatnonzero(inv == pi)
        xv = off[m].astype(float)
        zz = z[m][:, cols]
        v = U.interpoluj(m_, xv, zz.real, xq) + 1j * U.interpoluj(m_, xv, zz.imag, xq)
        v[~m[near] | (xq < xv.min()) | (xq > xv.max())] = np.nan
        out[:, cols] = v
    return out


GG._spline_c = _interp_c


def podzial_r1r2(d):
    y = np.asarray(d["y"], dtype=object); t = np.asarray(d["t"], float)
    rnd = np.empty(len(y), dtype=object)
    for c in pd.unique(y):
        idx = np.flatnonzero(y == c)
        idx = idx[np.argsort(t[idx], kind="stable")]
        rnd[idx[0::2]] = "r1"; rnd[idx[1::2]] = "r2"
    return rnd.astype(str)



def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--metody", nargs="+", default=U.KLUCZE, choices=U.KLUCZE)
    ap.add_argument("--sesje", nargs="+", default=list(U.SESJE), choices=list(U.SESJE))
    ap.add_argument("--k", type=int, default=10, help="number of template choices (main = k 0)")
    a = ap.parse_args()
    metody = ["raw"] + [m for m in a.metody if m != "raw"]
    for dv in U.DEV_DIR.values():
        os.makedirs(os.path.join(OUT, dv), exist_ok=True)
    lines = []

    def log(x=""):
        print(x, flush=True); lines.append(x)

    t_start = time.time()
    log(f"gpsense_upsampling.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; GPSense as gpsense_gestures.py, only the "
        f"upsampling step replaced; interleaved A/B split; main = template 0, plus mean over {a.k} templates; "
        f"person axis room {OS_TEREN['indoor']:.0f}, garden {OS_TEREN['outdoor']:.0f} deg")
    ref = pd.concat([pd.read_csv(os.path.join(U.REPO, "results", "sensing", "gestures_gpsense", dv,
                                              "pairs_within_recording.csv")) for dv in ("lc29h", "pixel")])
    ref = ref[ref.method == "GPSense (reimplementation)"].set_index(["day", "device", "recording"]).accuracy
    wiersze, decyzje, regr = [], [], []
    for sd in a.sesje:
        opis, teren = U.SESJE[sd]
        for dev in ("LC29H", "Pixel"):
            for g in U.NAGRANIA:
                t1 = time.time()
                d = DG.sesja(sd, g, dev)
                d["rnd"] = podzial_r1r2(d)
                res = {}
                for m in (["orig"] if "cubic" in metody else []) + metody:
                    METODA["m"] = m
                    GG.przygotuj(d)
                    oks = [GG.gpsense_zadanie([d], OS_TEREN[teren], k)[0] for k in range(a.k)]
                    res[m] = oks
                n = len(res["raw"][0])
                if "orig" in res:
                    r0 = ref.get((opis, dev, g), np.nan)
                    same = np.array_equal(res["orig"][0], res["cubic"][0])
                    regr.append(dict(day=opis, device=dev, recording=g, results_csv=r0, orig_spline=res["orig"][0].mean(),
                                     cubic_here=res["cubic"][0].mean(), identical_decisions=same))
                for m in metody:
                    ok = res[m][0]; k = int(ok.sum()); lo, hi = U.wilson(k, n)
                    b01, b10, pm = U.mcnemar(res["raw"][0], ok) if m != "raw" else (0, 0, np.nan)
                    wiersze.append(dict(day=opis, terrain=teren, device=dev, recording=g, pair=U.PARA_EN[g], method=m,
                                        method_label=U.ETYK[m], k=k, n=n, accuracy=k / n, ci_lo=lo, ci_hi=hi,
                                        mean_k=float(np.mean([o.mean() for o in res[m]])),
                                        p_vs_chance=U.binom_p(k, n), only_raw_correct=b01, only_method_correct=b10,
                                        p_mcnemar_vs_raw=pm))
                    for kk, o in enumerate(res[m]):
                        for nr, v in enumerate(o):
                            decyzje.append(dict(day=opis, device=dev, recording=g, method=m, template=kk, nr=nr, ok=int(v)))
                rr = regr[-1] if regr and regr[-1]["recording"] == g and regr[-1]["device"] == dev else None
                log(f"  {opis:<14}{dev:<6}{g} {U.PARA_EN[g]:<17} n={n:<3} ({time.time() - t1:.0f} s) "
                    + (f"[regression: results/ {rr['results_csv']:.0%}, original spline {rr['orig_spline']:.0%}, "
                       f"cubic here {rr['cubic_here']:.0%}, identical {rr['identical_decisions']}]" if rr else ""))
                log("      " + " ".join(f"{m}={res[m][0].mean():.0%}" for m in metody))
    T = pd.DataFrame(wiersze)
    T.to_csv(os.path.join(OUT, "pairs_by_method_all.csv"), index=False, encoding="utf-8")
    Dz = pd.DataFrame(decyzje); Dz.to_csv(os.path.join(OUT, "decisions.csv"), index=False, encoding="utf-8")
    R = pd.DataFrame(regr); R.to_csv(os.path.join(OUT, "regression_vs_results.csv"), index=False, encoding="utf-8")

    pool = []
    for (dev, m), g in T.groupby(["device", "method"], sort=False):
        k, n = int(g.k.sum()), int(g.n.sum()); lo, hi = U.wilson(k, n)
        D0 = Dz[(Dz.device == dev) & (Dz.template == 0)]
        b01, b10, pm = (U.mcnemar(D0[D0.method == "raw"].ok.values, D0[D0.method == m].ok.values)
                        if m != "raw" else (0, 0, np.nan))
        Dk = Dz[(Dz.device == dev) & (Dz.method == m)]
        gr = T[(T.device == dev) & (T.method == "raw")].set_index(["day", "recording"]).accuracy
        dl = (g.set_index(["day", "recording"]).accuracy - gr) * 100
        pool.append(dict(device=dev, method=m, method_label=U.ETYK[m], k=k, n=n, accuracy=k / n, ci_lo=lo, ci_hi=hi,
                         mean_of_pairs=g.accuracy.mean(), mean_k=Dk.ok.mean(),
                         outdoor=g[g.terrain == "outdoor"].k.sum() / max(g[g.terrain == "outdoor"].n.sum(), 1),
                         indoor=g[g.terrain == "indoor"].k.sum() / max(g[g.terrain == "indoor"].n.sum(), 1),
                         pairs_better=int((dl > 0).sum()), pairs_worse=int((dl < 0).sum()),
                         only_raw_correct=b01, only_method_correct=b10, p_mcnemar_vs_raw=pm,
                         pairs_significant_bonf=int((g.p_vs_chance <= 0.05 / len(g)).sum())))
    POOL = pd.DataFrame(pool)
    n_mc = int(POOL.p_mcnemar_vs_raw.notna().sum())
    POOL["significant_vs_raw_bonf"] = POOL.p_mcnemar_vs_raw <= 0.05 / max(n_mc, 1)
    POOL.to_csv(os.path.join(OUT, "accuracy_by_method_pooled.csv"), index=False, encoding="utf-8")
    for dev in ("LC29H", "Pixel"):
        T[T.device == dev].to_csv(os.path.join(OUT, U.DEV_DIR[dev], "pairs_by_method.csv"), index=False, encoding="utf-8")
        POOL[POOL.device == dev].to_csv(os.path.join(OUT, U.DEV_DIR[dev], "accuracy_by_method.csv"), index=False,
                                        encoding="utf-8")

    pc = lambda x: f"{x * 100:.1f}%".replace(".", ",")
    npar = len(T.groupby(["day", "recording"]))
    md = ["| GPSense, odbiornik | " + " | ".join(U.ETYK[m] for m in metody) + " |", "|---|" + "---|" * len(metody)]
    for kol, opis_k in (("accuracy", "wzorzec k=0"), ("mean_k", f"średnio {a.k} wzorców")):
        for dev in ("LC29H", "Pixel"):
            P_ = POOL[POOL.device == dev].set_index("method")
            md.append(f"| {dev}, {opis_k} | " + " | ".join(
                pc(P_.loc[m, kol]) + ("*" if kol == "accuracy" and m != "raw" and P_.loc[m, "significant_vs_raw_bonf"] else "")
                for m in metody) + " |")
    md += ["", f"Trafność łączna {npar} par ({T.day.nunique()} sesji: {', '.join(T.day.unique())}); GPSense jak w "
               f"gpsense_gestures.py, zmieniony tylko krok nadpróbkowania. * = różnica vs surowe 1 Hz istotna "
               f"(McNemar, Bonferroni {n_mc} testów)."]
    open(os.path.join(OUT, "table_supervisor_layout.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    log("\n== Regression (cubic spline here vs original _spline_c vs results/sensing/gestures_gpsense)")
    if len(R):
        log(f"  identical decisions cubic vs original spline: {int(R.identical_decisions.sum())}/{len(R)}; "
            f"mean results/ {R.results_csv.mean():.1%}, original {R.orig_spline.mean():.1%}, cubic {R.cubic_here.mean():.1%}")
    log("\n== Table")
    for x in md:
        log(x)
    log("\n== Detail")
    for r in POOL.itertuples():
        log(f"  {r.device:<6}{r.method_label:<22} {r.k}/{r.n} = {r.accuracy:.1%} ({r.ci_lo:.1%}-{r.ci_hi:.1%}); "
            f"mean of pairs {r.mean_of_pairs:.1%}; mean over templates {r.mean_k:.1%}; outdoor {r.outdoor:.1%}, "
            f"indoor {r.indoor:.1%}; pairs better/worse {r.pairs_better}/{r.pairs_worse}; McNemar {r.only_raw_correct}/"
            f"{r.only_method_correct} p {r.p_mcnemar_vs_raw:.3g}; pairs > chance (Bonf.) {r.pairs_significant_bonf}/{npar}")
    log(f"\nTime: {time.time() - t_start:.0f} s")
    open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
