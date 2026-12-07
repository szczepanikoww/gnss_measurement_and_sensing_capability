import argparse
import datetime as dt
import os
import sys
from math import sqrt
import paths

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import presence_tables as TA
from event_analysis import czytaj_zdarzenia, czytaj_lc29h, czytaj_pixel

N_LOS = 2000
rng = np.random.default_rng(19)


def hanley_mcneil(a, n1, n2):
    if not np.isfinite(a) or n1 == 0 or n2 == 0:
        return np.nan, np.nan
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    se = sqrt(max((a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a)) / (n1 * n2), 0))
    return max(0.0, a - 1.96 * se), min(1.0, a + 1.96 * se)


def delty(U, klucze, t0, t1, sas, marg):
    return [TA.delta(U["syg"][k]["y"], U["idx"], t0, t1, sas, marg) for k in klucze]


def analiza(U, klucze, zd, etap, a, p, wiersze):
    ev = [e for e in U["zda"] if e[0] == etap]
    if not ev:
        return
    L = round(float(np.median([e[2] - e[1] for e in ev])))
    rest = 30 if L >= 30 else 20
    m = a.margines
    D_ev = [delty(U, klucze, e[1], e[2], e[3], m) for e in ev]
    tl_q = TA.pseudo(zd, L, rest, a.krok)
    D_tl = [delty(U, klucze, q[0], q[1], q[2], m) for q in tl_q]
    tl_q2 = TA.pseudo(zd, L, rest, float(L))

    def wynik(ds):
        ds = [d for d in ds if d is not None]
        return float(np.mean(ds)) if ds else None
    ze = [w for w in map(wynik, D_ev) if w is not None]
    tl = [w for w in map(wynik, D_tl) if w is not None]
    a0 = TA.auc(ze, tl)
    lo, hi = hanley_mcneil(a0, len(ze), len(tl))
    p(f"\n--- {U['nazwa']} | {etap} (L {L} s) | signals: {', '.join(TA.nazwa_k(k) for k in klucze)}")
    p(f"  AUC {a0:.2f} (as tabela_a_v3); events {len(ze)}, background windows {len(tl)} (step {a.krok:g} s, overlapping); "
      f"Hanley-McNeil 95% {lo:.2f}-{hi:.2f}")
    tl2 = [wynik(delty(U, klucze, q[0], q[1], q[2], m)) for q in tl_q2]
    tl2 = [w for w in tl2 if w is not None]
    nul = []
    if len(tl2) > len(ze) + 3:
        for _ in range(N_LOS):
            i = rng.choice(len(tl2), len(ze), replace=False)
            rest_ = np.delete(np.array(tl2), i)
            nul.append(TA.auc(list(np.array(tl2)[i]), list(rest_)))
        nul = np.array(nul)
        p_low = (1 + np.sum(nul <= a0)) / (1 + len(nul))
        p(f"  H1 AUC distribution for {len(ze)} random background windows (non-overlapping, background n {len(tl2)}): 2.5-97.5% "
          f"{np.percentile(nul, 2.5):.2f}-{np.percentile(nul, 97.5):.2f}; P(AUC <= {a0:.2f}) = {p_low:.3f}")
    else:
        p_low = np.nan
        p(f"  H1 too few non-overlapping background windows ({len(tl2)}) to sample")
    flat = np.array([d for ds in D_ev for d in ds if d is not None])
    flat_tl = np.array([d for ds in D_tl for d in ds if d is not None])
    a_syg = []
    for j, k in enumerate(klucze):
        zj = [ds[j] for ds in D_ev if ds[j] is not None]
        tj = [ds[j] for ds in D_tl if ds[j] is not None]
        a_syg.append((TA.nazwa_k(k), TA.auc(zj, tj), float(np.median(zj)) if zj else np.nan))
    p(f"  H2 event deltas (event x signal): {int((flat > 0).sum())}/{len(flat)} > 0; event median "
      f"{np.median(flat):+.1f} dB vs background {np.median(flat_tl):+.1f} dB; AUC per signal: "
      + "; ".join(f"{n} {a_:.2f} (med {md:+.1f})" for n, a_, md in a_syg))
    z_ev = np.mean([any(d is not None and d <= -TA.CLIP for d in ds) for ds in D_ev])
    z_tl = np.mean([any(d is not None and d <= -TA.CLIP for d in ds) for ds in D_tl])
    ze3 = [wynik(ds) for ds in D_ev if not any(d is not None and d <= -TA.CLIP for d in ds)]
    tl3 = [wynik(ds) for ds in D_tl if not any(d is not None and d <= -TA.CLIP for d in ds)]
    a3 = TA.auc([w for w in ze3 if w is not None], [w for w in tl3 if w is not None])
    p(f"  H3 windows with fading (-{TA.CLIP:g} dB): events {z_ev:.0%}, background {z_tl:.0%}; AUC without such windows {a3:.2f}")
    a4 = TA.auc(ze, tl2)
    lo4, hi4 = hanley_mcneil(a4, len(ze), len(tl2))
    p(f"  H4 non-overlapping background (step {L} s): AUC {a4:.2f}, 95% {lo4:.2f}-{hi4:.2f} (background n {len(tl2)})")
    kontr = [e for e in U["zda"] if e[0] == "kontrola"]
    if kontr:
        dt_min = (np.median([e[1] for e in ev]) - np.median([e[1] for e in kontr])) / 60
        dk = np.array([d for e in kontr for d in delty(U, klucze, e[1], e[2], e[3], m) if d is not None])
        p(f"  H5 gap control -> {etap}: {dt_min:.0f} min; median delta of the same signals: control "
          f"{np.median(dk):+.1f} dB, {etap} {np.median(flat):+.1f} dB")
    else:
        dt_min = np.nan
    wiersze.append(dict(urzadzenie=U["nazwa"], etap=etap, L=L, n_zdarzen=len(ze), n_tla=len(tl), auc=a0, hm_lo=lo,
                        hm_hi=hi, p_losowe_okna=p_low, delty_dodatnie=f"{int((flat > 0).sum())}/{len(flat)}",
                        mediana_delt_zdarzen=float(np.median(flat)), mediana_delt_tla=float(np.median(flat_tl)),
                        auc_per_sygnal="; ".join(f"{n} {a_:.2f}" for n, a_, _ in a_syg), zaniki_zdarzenia=z_ev,
                        zaniki_tlo=z_tl, auc_bez_zanikow=a3, auc_tlo_nienachodzace=a4, odstep_od_kontroli_min=dt_min))


def main():
    ap = argparse.ArgumentParser(description="Explanation of AUC < 0.5 in tabela_a (presence)")
    ap.add_argument("katalog")
    ap.add_argument("--pixel")
    ap.add_argument("--m", type=int, default=3)
    ap.add_argument("--obecnosc", type=float, default=0.9)
    ap.add_argument("--margines", type=float, default=3.0)
    ap.add_argument("--krok", type=float, default=5.0)
    a = ap.parse_args()
    k = a.katalog
    zd = czytaj_zdarzenia(os.path.join(k, "zdarzenia.csv"))
    data = dt.datetime.fromtimestamp(zd[0]["t0"], dt.timezone.utc)
    print("LC29H: reading raw.bin ...")
    U = {TA.LC: TA.przygotuj(TA.LC, czytaj_lc29h(os.path.join(k, "raw.bin"), data), zd, a)}
    if a.pixel:
        print("Pixel: reading log ...")
        U[TA.PX] = TA.przygotuj(TA.PX, czytaj_pixel(a.pixel), zd, a)
    wyb, _ = TA.wybory(U, a)
    buf, wiersze = [], []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)
    p(f"auc_presence.py v1 - session {os.path.basename(os.path.normpath(k))}; own variant, M = {a.m}, presence "
      f"{a.obecnosc:.0%}, margin {a.margines:g} s, background step {a.krok:g} s (as tabela_a v3.1)")
    for n, u in U.items():
        klucze = wyb["wlasny"][n][:a.m]
        res = TA.ocen(u, klucze, zd, a)
        etapy = [e for e, mm in res.items() if mm and (mm["auc"] < 0.5 or e == "odl15")]
        p(f"\n{n}: AUC of all stages: " + ", ".join(f"{e} {mm['auc']:.2f}" for e, mm in res.items() if mm)
          + f" -> analizowane: {', '.join(etapy)}")
        for e in etapy:
            analiza(u, klucze, zd, e, a, p, wiersze)
    p("\nHow to read: H1 - if P(AUC <= obs) > 0.025, AUC < 0.5 is within chance for this number of events. "
      "H2 - most deltas > 0 = the person raises C/N0 (reflection). H3 - AUC without fades close to 0.5 = artefact of the "
      "-15 dB rule. H4 - AUC on non-overlapping background = honest interval. H5 - long gap and vanishing delta = the "
      "signal selection has gone stale.")
    open(os.path.join(paths.sesja(k), "auc_ponizej_05.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")
    import csv
    if wiersze:
        with open(os.path.join(paths.sesja(k), "auc_ponizej_05.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(wiersze[0]))
            w.writeheader()
            w.writerows(wiersze)
    print("\nzapisano: " + os.path.join(paths.sesja(k), "auc_ponizej_05.txt"))


if __name__ == "__main__":
    main()
