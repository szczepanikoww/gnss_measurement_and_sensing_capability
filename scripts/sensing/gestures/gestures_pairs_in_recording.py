import argparse
import math
import os
import sys
import time
import warnings
import paths

warnings.filterwarnings("ignore")
_K = 'gesty_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
sys.path.insert(0, paths.CODE)
import numpy as np
import pandas as pd

import gestures_new_day_3methods as M
N, GG, DG = M.N, M.GG, M.DG

WYN = os.path.join(TU, "wyniki_pary_w_nagraniu")
DNI = {"2410": ("ogrod", "ogrod 24.10"), "1311": ("pokoj", "pokoj 13.11"), "1411sw": ("pokoj", "pokoj 14.11"),
       "1411og": ("ogrod", "ogrod 14.11"), "1511sw": ("pokoj", "pokoj 15.11"), "1511og": ("ogrod", "ogrod 15.11")}
DZIEN_1710 = {"1710": ("pokoj", "pokoj 17.10 (bloki - tylko odniesienie)")}
PARY = {"g1": "machniecie L / P", "g2": "reka / kolano", "g3": "przysiad / wstawanie", "g4": "obrot / chodzenie"}
METODY = ["sygnal = podnosna", "GPSense (reimplementacja wg opisu)", "NAJLEPSZY"]
K_SZ, N_PERM = 10, 10000


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


def binom_p(k, n, p0):
    return float(sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(k, n + 1)))


def podzial_przeplatany(d):
    y = np.asarray(d["y"], dtype=object)
    t = np.asarray(d["t"], float)
    rnd = np.empty(len(y), dtype=object)
    for c in pd.unique(y):
        idx = np.flatnonzero(y == c)
        idx = idx[np.argsort(t[idx], kind="stable")]
        rnd[idx[0::2]] = "r1"
        rnd[idx[1::2]] = "r2"
    return rnd.astype(str)


def z_podzialem(d, rnd):
    dd = dict(d)
    dd["rnd"] = np.asarray(rnd)
    return dd


def jeden_wymiar(pred):
    pm = np.asarray(pred, dtype=object)
    if pm.ndim == 1:
        return pm
    return np.array([pd.Series(pm[:, i]).mode(dropna=False).iloc[0] for i in range(pm.shape[1])], dtype=object)


def prawda_kolejnosc(dd):
    y = np.asarray(dd["y"], dtype=object)
    r = np.asarray(dd["rnd"])
    return np.concatenate([y[r == "r2"], y[r == "r1"]]), np.concatenate([np.full((r == "r2").sum(), "B"),
                                                                        np.full((r == "r1").sum(), "A")])


def pred_z_ok(ok, prawda):
    kl = list(pd.unique(prawda))
    if len(kl) != 2:
        return None
    inna = {kl[0]: kl[1], kl[1]: kl[0]}
    return np.array([p if o else inna[p] for o, p in zip(ok, prawda)], dtype=object)


def podnosna(dd, pole):
    r = np.asarray(dd["rnd"])
    y = np.asarray(dd["y"], dtype=object)
    P, Y, Gr = [], [], []
    for tr, te, g in (("r1", "r2", "B"), ("r2", "r1", "A")):
        trm, tem = r == tr, r == te
        _, pred, _ = M.klasyfikuj_rozklad([dd], trm, tem, pole)
        P.append(jeden_wymiar(pred))
        Y.append(y[tem])
        Gr.append(np.full(tem.sum(), g))
    return np.concatenate(P), np.concatenate(Y), np.concatenate(Gr)


def ocen(nazwa, ok, prawda, grupy, n_perm, szansa, pred=None):
    ok = np.asarray(ok, bool)
    if pred is None:
        pred = pred_z_ok(ok, prawda)
    k, n = int(ok.sum()), len(ok)
    lo, hi = wilson(k, n)
    pp = p95 = np.nan
    if n_perm and pred is not None:
        pp, p95 = N.permutacja(np.asarray(pred, dtype=object), np.asarray(prawda, dtype=object), grupy, n_perm)
    return dict(metoda=nazwa, k=k, n=n, trafnosc=k / n if n else np.nan, ci_lo=lo, ci_hi=hi, szansa=szansa,
                p_dwumian=binom_p(k, n, szansa), p_perm=pp, perm95=p95), ok, pred


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--dni", nargs="+", default=list(DNI), choices=list(DNI) + list(DZIEN_1710))
    ap.add_argument("--z-1710", action="store_true", help="add room 17.10 as a reference (outside the main table)")
    ap.add_argument("--szybko", action="store_true", help="no permutations, 3 GPSense templates")
    a = ap.parse_args()
    dni = {d: DNI.get(d) or DZIEN_1710[d] for d in a.dni}
    if a.z_1710:
        dni.update(DZIEN_1710)
    n_perm = 0 if a.szybko else N_PERM
    k_sz = 3 if a.szybko else K_SZ
    os.makedirs(WYN, exist_ok=True)
    lines = []

    def log(x=""):
        print(x, flush=True)
        lines.append(x)

    t0 = time.time()
    DG.DNI.update({d: v[1] for d, v in dni.items()})
    log(f"gestures_pairs_in_recording.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; days: {', '.join(v[1] for v in dni.values())}; "
        f"interleaved A/B split in each class; permutations {n_perm}; GPSense templates {k_sz}; person axis "
        f"pokoj {M.OS_TEREN['pokoj']:.0f} (ASSUMED), garden {M.OS_TEREN['ogrod']:.0f}")
    wiersze, decyzje = [], []
    for dz, (teren, opis) in dni.items():
        glowny = dz in DNI
        for dev in ("LC29H", "Pixel"):
            for s in DG.SESJE:
                d = N.wczytaj(dz, s, dev, log)
                if d is None:
                    continue
                kl = pd.Series(d["y"]).value_counts().to_dict()
                szansa = 1.0 / len(kl)
                rnd_oryg = np.asarray(d["rnd"]).astype(str)
                dd = z_podzialem(d, podzial_przeplatany(d))
                log(f"\n=== {opis} | {dev} | {s} {PARY.get(s, '')} | {len(d['y'])} reps {kl} | signals {len(d['syg'])}")
                R = []
                for nazwa, pole in ((METODY[0], "z"), ("kontrola: poziom C/N0 (sygnal = podnosna)", "lev")):
                    try:
                        pred, prw, gr1 = podnosna(dd, pole)
                        w, ok, pred = ocen(nazwa, pred == prw, prw, gr1, n_perm, szansa, pred=pred)
                        R.append((w, ok, pred, prw))
                    except Exception as e:
                        log(f"  {nazwa}: ERROR {type(e).__name__}: {e}")
                prawda, gr = prawda_kolejnosc(dd)
                try:
                    oks = [GG.gpsense_zadanie([dd], M.OS_TEREN[teren], k)[0] for k in range(k_sz)]
                    w, ok, pred = ocen(METODY[1], oks[0], prawda, gr, n_perm, szansa)
                    acc = [float(o.mean()) for o in oks]
                    w.update(gpsense_srednia_szablonow=float(np.mean(acc)), gpsense_min=min(acc), gpsense_max=max(acc))
                    R.append((w, ok, pred, prawda))
                except Exception as e:
                    log(f"  {METODY[1]}: ERROR {type(e).__name__}: {e}")
                for nazwa, pola in ((METODY[2], ("z",)), ("kontrola: poziom C/N0 (NAJLEPSZY)", ("lev",))):
                    try:
                        w, ok, pred = ocen(nazwa, GG.najlepszy_zadanie([dd], pola=pola), prawda, gr, n_perm, szansa)
                        R.append((w, ok, pred, prawda))
                    except Exception as e:
                        log(f"  {nazwa}: ERROR {type(e).__name__}: {e}")
                if {"r1", "r2"} <= set(rnd_oryg):
                    try:
                        ok = GG.najlepszy_zadanie([d])
                        R.append((dict(metoda="odniesienie: NAJLEPSZY na rundach r1 <-> r2 (jak 03.11)", k=int(ok.sum()),
                                       n=len(ok), trafnosc=float(ok.mean()), szansa=szansa,
                                       p_dwumian=binom_p(int(ok.sum()), len(ok), szansa)), ok, None, None))
                    except Exception as e:
                        log(f"  round reference: ERROR {type(e).__name__}: {e}")
                for w, ok, pred, prw in R:
                    gl = glowny and w["metoda"] in METODY
                    wiersze.append(dict(dzien=opis, teren=teren, urz=dev, nagranie=s, para=PARY.get(s, ""), glowne=gl,
                                        **w))
                    if prw is not None:
                        for j, (o, pw) in enumerate(zip(ok, prw)):
                            decyzje.append(dict(dzien=opis, urz=dev, nagranie=s, metoda=w["metoda"], nr=j, prawda=pw,
                                                pred=None if pred is None else pred[j], ok=int(o)))
                    extra = f"  [perm p {w['p_perm']:.2g}]" if np.isfinite(w.get("p_perm", np.nan)) else ""
                    if "gpsense_srednia_szablonow" in w:
                        extra += (f"  [{k_sz} szablonow: srednio {w['gpsense_srednia_szablonow']:.0%}, "
                                  f"{w['gpsense_min']:.0%}-{w['gpsense_max']:.0%}]")
                    ci = f" (95% CI {w['ci_lo']:.0%}-{w['ci_hi']:.0%})" if np.isfinite(w.get("ci_lo", np.nan)) else ""
                    log(f"  {w['metoda']:<58} {w['k']:>3}/{w['n']:<3} {w['trafnosc']:6.1%}{ci}  "
                        f"(binomial p {w['p_dwumian']:.2g}){extra}")
                pd.DataFrame(wiersze).to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8-sig")

    T = pd.DataFrame(wiersze)
    T.to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(decyzje).to_csv(os.path.join(WYN, "decyzje.csv"), index=False, encoding="utf-8-sig")
    if not len(T):
        log("No results.")
        return
    G_ = T[T.glowne == True]
    n_test = len(DNI) * len(DG.SESJE) * 2 * len(METODY)
    prog = 0.05 / n_test
    log(f"\n== Main tests: {len(G_)} (planned {n_test}); Bonferroni threshold {prog:.1e}; p = permutation when computed")
    md = ["| Day | Device | Pair (recording) | " + " | ".join(METODY) + " | Level control (subcarrier / BEST) |",
          "|---|---|---|" + "---|" * len(METODY) + "---|"]
    for (dzien, dev, nagr), g in G_.groupby(["dzien", "urz", "nagranie"], sort=False):
        kom = []
        for met in METODY:
            r = g[g.metoda == met]
            if not len(r):
                kom.append("-")
                continue
            r = r.iloc[0]
            pt = r.p_perm if np.isfinite(r.p_perm) else r.p_dwumian
            kom.append(f"{r.trafnosc:.0%} ({r.ci_lo:.0%}-{r.ci_hi:.0%}){' *' if pt <= prog else ''}")
        kp = T[(T.dzien == dzien) & (T.urz == dev) & (T.nagranie == nagr) & T.metoda.str.startswith("kontrola")]
        kk = " / ".join(f"{x:.0%}" for x in kp.trafnosc) or "-"
        md.append(f"| {dzien} | {dev} | {PARY.get(nagr, '')} ({nagr}) | " + " | ".join(kom) + f" | {kk} |")
        log(f"  {dzien} | {dev} | {nagr}: " + "; ".join(f"{m.split(' ')[0]} {k_}" for m, k_ in zip(METODY, kom))
            + f"; level control {kk}")
    md.append("")
    md.append(f"Pair accuracy within a single recording (2 classes, chance 50%), interleaved A/B split, 95% Wilson CI; "
              f"* = significant after Bonferroni ({n_test} tests, permutation p). Level control close to 50% = the result "
              f"does not come from drift. Room 17.10 excluded (classes in blocks).")
    open(os.path.join(WYN, "tabela_pary.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    log("\nPooled (mean pair accuracy over days and recordings):")
    for (teren, dev, met), g in G_.groupby(["teren", "urz", "metoda"], sort=False):
        log(f"  {teren:<6}{dev:<6}{met:<40} {g.trafnosc.mean():6.1%}  (recordings {len(g)}, significant "
            f"{int(((g.p_perm.fillna(g.p_dwumian)) <= prog).sum())})")
    log(f"\nTime: {time.time() - t0:.0f} s; results: {WYN}")
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
