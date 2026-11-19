import argparse
import os
import sys
import time
import warnings
import paths

warnings.filterwarnings("ignore")
_K = 'oddech_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact

import breathing_periodicity as OO

OUT = os.path.join(TU, "wyniki_okresowosc_kontrola_etap")
OKNA_STARE = os.path.join(TU, "wyniki_okresowosc", "okna.csv")
ZAPAS = 10.0
MIN_K2 = 60.0
METODY_RAPORT = OO.METODY[:3] + [OO.METODY[7]]


def okna_k2(W, ses, rytmy):
    out = []
    for r in W.zdarzenia(ses).itertuples():
        if r.etap in rytmy:
            continue
        a, b = float(r.t0) + ZAPAS, float(r.t1) - ZAPAS
        if b - a >= MIN_K2:
            out.append((f"{r.etap}#{getattr(r, 'powt', '')}", a, b))
    return out


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--sesje", nargs="+", default=OO.SESJE)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    buf = []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)

    t_start = time.time()
    if not os.path.exists(OKNA_STARE):
        sys.exit(f"Missing {OKNA_STARE} - run breathing_periodicity.py first; aborted.")
    stare = pd.read_csv(OKNA_STARE, encoding="utf-8-sig")
    import same_satellite as TS
    import breathing_rate_per_satellite as CS
    GO, W = TS.GO, TS.W
    OO.PASMO_A = tuple(getattr(GO, "PASMO", OO.PASMO_A))
    f0_rytm = {r: 60.0 / T for r, T in TS.RYTM.items()}
    p(f"breathing_periodicity_stage_control.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; band {OO.PASMO_A} Hz; "
      f"hit |error| <= {OO.TOL} /min; K1 = chunks of the rhythm-stage length, K2 = stages without rhythm >= {MIN_K2:.0f} s")

    wiersze, regresja = [], None
    for ses in a.sesje:
        teren = "ogrod" if ses.startswith("ogrod") else "pokoj"
        opis = TS.OPIS.get(ses, ses)
        try:
            et = TS.etapy(ses)
        except Exception as e:
            p(f"{opis}: no stages ({type(e).__name__}: {e}) - skipping")
            continue
        dl = float(np.median([t1 - t0 for _, _, t0, t1, _ in et])) if et else np.nan
        k1 = CS.kontrole_okna(W, ses, TS.RYTM, dl) if et else []
        k2 = okna_k2(W, ses, TS.RYTM)
        p(f"{opis}: rhythm stage {dl:.0f} s; K1 windows {len(k1)}, K2 {len(k2)} "
          f"({', '.join(f'{n} {b - a0:.0f} s' for n, a0, b in k2)})")
        for dev in OO.URZ:
            try:
                S = TS.Sesja(ses, dev)
            except Exception as e:
                p(f"  {dev}: not loaded ({type(e).__name__}: {e}) - skipping")
                continue
            if regresja is None:
                roz = []
                for _, a0, b0 in CS.kontrole_okna(W, ses, TS.RYTM, OO.OKNO)[:3]:
                    res, _ = OO.jedno_okno(TS, CS, GO, S, a0, b0)
                    s0 = stare[(stare.sesja == opis) & (stare.urz == dev) & (stare.rodzaj == "kontrola")
                               & (stare.okno == "60 s") & (stare.metoda == OO.METODY[1])
                               & (np.abs(stare.t0 - round(a0, 1)) < 0.05)]
                    if len(s0) and np.isfinite(res.get(OO.METODY[1], np.nan)):
                        roz.append(abs(float(s0.f_est.iloc[0]) - res[OO.METODY[1]]))
                regresja = (opis, dev, len(roz), max(roz) if roz else np.nan)
                p(f"  REGRESSION (control 60 s, M1, {opis} {dev}): windows {len(roz)}, max difference f_est "
                  f"{regresja[3]:.4f} /min -> {'CONSISTENT' if roz and regresja[3] < 0.01 else 'INCONSISTENT - check'}")
            for rodz, lista in (("K1", k1), ("K2", k2)):
                for nazwa, a0, b0 in lista:
                    res, _ = OO.jedno_okno(TS, CS, GO, S, a0, b0)
                    for met, fe in res.items():
                        for f0 in f0_rytm.values():
                            wiersze.append(dict(sesja=opis, teren=teren, urz=dev, kontrola=rodz, etap=nazwa,
                                                t0=round(a0, 1), dl_okna=round(b0 - a0, 1), dl_etapu_rytmu=round(dl, 1),
                                                metoda=met, f0=round(f0, 3), f_est=fe,
                                                blad=abs(fe - f0) if np.isfinite(fe) else np.nan))
            p(f"  {dev}: done ({time.time() - t_start:.0f} s)")
            pd.DataFrame(wiersze).to_csv(os.path.join(OUT, "okna_kontrola.csv"), index=False, encoding="utf-8-sig")

    K = pd.DataFrame(wiersze)
    if not len(K):
        p("No control windows.")
        return
    K["trafia"] = K.blad <= OO.TOL
    K.to_csv(os.path.join(OUT, "okna_kontrola.csv"), index=False, encoding="utf-8-sig")
    Kw = (K.groupby(["sesja", "teren", "urz", "kontrola", "etap", "t0", "metoda"], sort=False)
          .trafia.any().rename("trafia_ktorykolwiek").reset_index())
    B = stare[(stare.okno == "caly etap") & (stare.rodzaj == "oddech") & stare.sesja.isin(K.sesja.unique())].copy()
    B["trafia"] = B.blad <= OO.TOL

    podsum = []
    for teren in ("ogrod", "pokoj"):
        p(f"\n=== {teren.upper()} | window = whole stage | breathing vs control (a: mean over 2 rhythms; "
          f"b: either rhythm hits)")
        p(f"  {'method':<44}{'dev':<7}{'breathing':>12}   {'K1 a / b (n windows)':<24}{'p K1':>8}   "
          f"{'K2 a / b (n windows)':<24}{'p K2':>8}")
        for met in METODY_RAPORT:
            for dev in OO.URZ:
                b = B[(B.teren == teren) & (B.urz == dev) & (B.metoda == met)]
                if not len(b):
                    continue
                hb, nb = int(b.trafia.sum()), len(b)
                w = dict(teren=teren, metoda=met, urz=dev, n_oddech=nb, trafien_oddech=hb / nb)
                kol = []
                for rodz in ("K1", "K2"):
                    k = K[(K.teren == teren) & (K.urz == dev) & (K.metoda == met) & (K.kontrola == rodz)]
                    kw = Kw[(Kw.teren == teren) & (Kw.urz == dev) & (Kw.metoda == met) & (Kw.kontrola == rodz)]
                    if not len(kw):
                        kol.append((f"{'-':<24}", f"{'-':>8}"))
                        w.update({f"n_{rodz}": 0})
                        continue
                    hk, nk = int(kw.trafia_ktorykolwiek.sum()), len(kw)
                    pv = fisher_exact([[hb, nb - hb], [hk, nk - hk]], alternative="greater")[1]
                    w.update({f"n_{rodz}": nk, f"trafien_{rodz}_a": k.trafia.mean(),
                              f"trafien_{rodz}_b": hk / nk, f"p_{rodz}": pv})
                    kol.append((f"{k.trafia.mean():>4.0%} / {hk / nk:>4.0%} ({nk:>3})".ljust(24), f"{pv:>8.3g}"))
                podsum.append(w)
                p(f"  {met:<44}{dev:<7}{f'{hb}/{nb} {hb / nb:.0%}':>12}   {kol[0][0]}{kol[0][1]}   {kol[1][0]}{kol[1][1]}")
    pd.DataFrame(podsum).to_csv(os.path.join(OUT, "podsumowanie.csv"), index=False, encoding="utf-8-sig",
                                float_format="%.4f")
    p("\nHow to read: K1 = control of the same length as the rhythm stage (only sessions with 90 s stages); K2 = whole stages "
      "without rhythm (in the 400 s sessions shorter than the rhythm stage). Version (b) is stricter for the result (a random peak "
      "has 2 chances). Fisher on windows, windows are not independent - p is indicative.")
    p(f"\nTime: {time.time() - t_start:.0f} s; results: {OUT}")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")


if __name__ == "__main__":
    main()
