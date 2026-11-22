"""Gestures, pairs within one recording: the two centroid classifiers of results/sensing/gestures_wifi_csi and
results/sensing/gestures_gpsense, with the C/N0 changes upsampled 1 Hz -> 25 Hz by 13 methods.

  --metoda subcarrier    "signal = subcarrier" (methods.md 4.1): per time sample the distribution of the z-scored
                         C/N0 changes over ALL signals (quantiles 10/25/50/75/90 %, mean |z|, share |z| > 1.5),
                         standardised, weighted nearest class centroid
                         (gestures_pairs_in_recording.podnosna -> gestures_new_day_3methods.klasyfikuj_rozklad)
  --metoda best_sectors  "best sectors (own variant)" (methods.md 4.2): sky sectors 30 deg x 20 deg, mean z of the
                         signals of each sector per time sample, weighted nearest class centroid
                         (gpsense_gestures.najlepszy_zadanie)

Only the input matrix d["z"] (z-scored C/N0 change, window +1..+6 s after the cue, baseline = seconds -1, 0,
z = change / std of the quiet periods, clipped to +-6) is replaced: each signal is upsampled to 25 Hz from a +-4 s
context, then divided by the same std and clipped. Everything else (features, weights, split) is the original code.
Split as gestures_pairs_in_recording.py: odd / even repetitions of each class (A / B), both directions; chance 50%.
"raw 1 Hz" must reproduce results/ exactly (regression).

Usage:  py -3.14 pairs_upsampling.py --metoda subcarrier|best_sectors [--sesje ...] [--metody ...]
"""
import argparse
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
import gestures_pairs_in_recording as PR

L, FS, P = U.L, U.FS, U.P
NAZWA = {"subcarrier": ("signal = subcarrier", "sygnał = podnośna", "gestures_wifi_csi"),
         "best_sectors": ("best sectors (own variant)", "best sectors (wariant własny)", "gestures_gpsense")}

DG.ustaw_dzien = U.ustaw
W.lc29h = U._lc29h_repo
_dekoduj = DG.msm7.dekoduj


def _dekoduj_repo(path, dzien):
    if not os.path.exists(path):
        path = os.path.join(os.path.dirname(path), "lc29h", "raw.bin")
    return _dekoduj(path, dzien)


DG.msm7.dekoduj = _dekoduj_repo


def okna(A, t0, t, metoda):
    out = []
    off = np.arange(-1 - P, 1 + L + P)
    xq = 1 + np.arange((L - 1) * FS + 1) / FS
    near = np.rint(xq + 1e-9).astype(int) - off[0]
    for ti in t:
        i = int(np.floor(ti)) - t0
        base = np.nanmean(A[i - 1:i + 1], axis=0)
        if metoda == "raw":
            out.append(A[i + 1:i + 1 + L] - base); continue
        ctx = A[i + off]
        o = np.full((len(xq), A.shape[1]), np.nan)
        M = ~np.isnan(ctx)
        pat, inv = np.unique(M.T, axis=0, return_inverse=True); inv = np.asarray(inv).ravel()
        for pi, m in enumerate(pat):
            if m.sum() < 2:
                continue
            cols = np.flatnonzero(inv == pi)
            xv = off[m].astype(float)
            v = U.interpoluj(metoda, xv, ctx[m][:, cols], xq)
            v[~m[near] | (xq < xv.min()) | (xq > xv.max())] = np.nan
            o[:, cols] = v
        out.append(o - base)
    return np.stack(out)


def klasyfikuj(dd, metoda_kl):
    if metoda_kl == "subcarrier":
        pred, prw, _ = PR.podnosna(dd, "z")
        return pred == prw
    return GG.najlepszy_zadanie([dd], pola=("z",))



def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--metoda", required=True, choices=list(NAZWA))
    ap.add_argument("--metody", nargs="+", default=U.KLUCZE, choices=U.KLUCZE)
    ap.add_argument("--sesje", nargs="+", default=list(U.SESJE), choices=list(U.SESJE))
    a = ap.parse_args()
    nazwa_en, nazwa_pl, folder_ref = NAZWA[a.metoda]
    OUT = os.environ.get("UPS_OUT", os.path.join(U.REPO, "results", "sensing", "upsampling_methods",
                                                 f"upsampling_gestures_{a.metoda}"))
    for dv in U.DEV_DIR.values():
        os.makedirs(os.path.join(OUT, dv), exist_ok=True)
    metody = ["raw"] + [m for m in a.metody if m != "raw"]
    lines = []

    def log(x=""):
        print(x, flush=True); lines.append(x)

    t_start = time.time()
    log(f"pairs_upsampling.py v1 --metoda {a.metoda} ({nazwa_en}) - {time.strftime('%Y-%m-%d %H:%M')}; pairs within "
        f"one recording, interleaved A/B split; only d['z'] replaced by its upsampled version")
    ref = pd.concat([pd.read_csv(os.path.join(U.REPO, "results", "sensing", folder_ref, dv, "pairs_within_recording.csv"))
                     for dv in ("lc29h", "pixel")])
    ref = ref[ref.method == nazwa_en].set_index(["day", "device", "recording"])
    wiersze, decyzje, regr = [], [], []
    for sd in a.sesje:
        opis, teren = U.SESJE[sd]
        for dev in ("LC29H", "Pixel"):
            for g in U.NAGRANIA:
                t1 = time.time()
                d = DG.sesja(sd, g, dev)
                GG.przygotuj(d)
                dd = PR.z_podzialem(d, PR.podzial_przeplatany(d))
                S = d["mat"].shape[1]
                sdq = np.nanstd(d["Xs"].reshape(-1, S), 0); sdq[~(sdq > 0.1)] = np.nan
                mat = d["mat"]; t0 = int(mat.index.min()) - 20
                A = mat.reindex(np.arange(t0, int(mat.index.max()) + 21)).values.astype(float)
                ok_orig = klasyfikuj(dd, a.metoda)
                res = {}
                for m in metody:
                    dm = dict(dd)
                    dm["z"] = np.clip(okna(A, t0, d["t"], m) / sdq, -6, 6)
                    res[m] = klasyfikuj(dm, a.metoda)
                n = len(ok_orig)
                r0 = ref.loc[(opis, dev, g)] if (opis, dev, g) in ref.index else None
                regr.append(dict(day=opis, device=dev, recording=g,
                                 results_csv=None if r0 is None else float(r0.accuracy),
                                 original_code=float(ok_orig.mean()), raw_here=float(res["raw"].mean()),
                                 identical_decisions=bool(np.array_equal(ok_orig, res["raw"]))))
                for m in metody:
                    ok = res[m]; k = int(ok.sum()); lo, hi = U.wilson(k, n)
                    b01, b10, pm = U.mcnemar(res["raw"], ok) if m != "raw" else (0, 0, np.nan)
                    wiersze.append(dict(day=opis, terrain=teren, device=dev, recording=g, pair=U.PARA_EN[g], method=m,
                                        method_label=U.ETYK[m], k=k, n=n, accuracy=k / n, ci_lo=lo, ci_hi=hi,
                                        p_vs_chance=U.binom_p(k, n), only_raw_correct=b01, only_method_correct=b10,
                                        p_mcnemar_vs_raw=pm))
                    for nr, v in enumerate(ok):
                        decyzje.append(dict(day=opis, device=dev, recording=g, method=m, nr=nr, ok=int(v)))
                rr = regr[-1]
                log(f"  {opis:<14}{dev:<6}{g} {U.PARA_EN[g]:<17} n={n:<3} ({time.time() - t1:.0f} s) [regression: "
                    f"results/ {rr['results_csv']:.0%}, original code {rr['original_code']:.0%}, raw here "
                    f"{rr['raw_here']:.0%}, identical {rr['identical_decisions']}]")
                log("      " + " ".join(f"{m}={res[m].mean():.0%}" for m in metody))
    T = pd.DataFrame(wiersze); T.to_csv(os.path.join(OUT, "pairs_by_method_all.csv"), index=False, encoding="utf-8")
    Dz = pd.DataFrame(decyzje); Dz.to_csv(os.path.join(OUT, "decisions.csv"), index=False, encoding="utf-8")
    R = pd.DataFrame(regr); R.to_csv(os.path.join(OUT, "regression_vs_results.csv"), index=False, encoding="utf-8")

    pool = []
    npar = len(T.groupby(["day", "recording"]))
    for (dev, m), g in T.groupby(["device", "method"], sort=False):
        k, n = int(g.k.sum()), int(g.n.sum()); lo, hi = U.wilson(k, n)
        D = Dz[Dz.device == dev]
        b01, b10, pm = (U.mcnemar(D[D.method == "raw"].ok.values, D[D.method == m].ok.values)
                        if m != "raw" else (0, 0, np.nan))
        gr = T[(T.device == dev) & (T.method == "raw")].set_index(["day", "recording"]).accuracy
        dl = (g.set_index(["day", "recording"]).accuracy - gr) * 100
        o, i_ = g[g.terrain == "outdoor"], g[g.terrain == "indoor"]
        pool.append(dict(device=dev, method=m, method_label=U.ETYK[m], k=k, n=n, accuracy=k / n, ci_lo=lo, ci_hi=hi,
                         mean_of_pairs=g.accuracy.mean(),
                         outdoor=o.k.sum() / max(o.n.sum(), 1), indoor=i_.k.sum() / max(i_.n.sum(), 1),
                         garden_1411_1511=(lambda x: x.k.sum() / max(x.n.sum(), 1))(
                             g[g.day.isin(["Outdoor 14.11", "Outdoor 15.11"])]),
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
    md = [f"| {nazwa_pl}, odbiornik | " + " | ".join(U.ETYK[m] for m in metody) + " |", "|---|" + "---|" * len(metody)]
    for kol, opis_k in (("accuracy", "trafność łączna"), ("mean_of_pairs", "średnia par")):
        for dev in ("LC29H", "Pixel"):
            P_ = POOL[POOL.device == dev].set_index("method")
            md.append(f"| {dev}, {opis_k} | " + " | ".join(
                pc(P_.loc[m, kol]) + ("*" if kol == "accuracy" and m != "raw" and P_.loc[m, "significant_vs_raw_bonf"] else "")
                for m in metody) + " |")
    md += ["", f"Pary w obrębie nagrania, {npar} par ({T.day.nunique()} sesji: {', '.join(T.day.unique())}). "
               f"* = różnica vs surowe 1 Hz istotna (McNemar, Bonferroni {n_mc} testów)."]
    open(os.path.join(OUT, "table_supervisor_layout.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    log("\n== Regression (raw 1 Hz here vs original code vs results/)")
    log(f"  identical decisions raw vs original code: {int(R.identical_decisions.sum())}/{len(R)}; mean results/ "
        f"{R.results_csv.mean():.1%}, original {R.original_code.mean():.1%}, raw here {R.raw_here.mean():.1%}")
    log("\n== Table")
    for x in md:
        log(x)
    log("\n== Detail")
    for r in POOL.itertuples():
        log(f"  {r.device:<6}{r.method_label:<22} {r.k}/{r.n} = {r.accuracy:.1%} ({r.ci_lo:.1%}-{r.ci_hi:.1%}); "
            f"mean of pairs {r.mean_of_pairs:.1%}; outdoor {r.outdoor:.1%}, indoor {r.indoor:.1%}; pairs better/worse "
            f"{r.pairs_better}/{r.pairs_worse}; McNemar {r.only_raw_correct}/{r.only_method_correct} p "
            f"{r.p_mcnemar_vs_raw:.3g}; pairs > chance (Bonf.) {r.pairs_significant_bonf}/{npar}")
    log(f"\nTime: {time.time() - t_start:.0f} s")
    open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    for dev in ("LC29H", "Pixel"):
        with open(os.path.join(OUT, U.DEV_DIR[dev], "results.txt"), "w", encoding="utf-8") as f:
            f.write(f"Gestures - {nazwa_en} with different upsampling methods - {dev}\n{'=' * 72}\n\n"
                    f"Pairs within one recording (interleaved A/B split, both ways, chance 50%), 6 sessions. Original "
                    f"classifier code; only the input matrix z is upsampled 1 Hz -> 25 Hz. raw 1 Hz = results/sensing/"
                    f"{folder_ref} (regression).\n\nKEY NUMBERS (pooled accuracy, 95% Wilson CI; McNemar vs raw 1 Hz)\n"
                    + "\n".join(x for x in lines if x.startswith(f"  {dev} ")) + "\n")


if __name__ == "__main__":
    main()
