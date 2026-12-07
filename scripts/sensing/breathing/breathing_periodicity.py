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
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(TU, "wyniki_okresowosc")
SESJE = ["ogrod", "pokoj", "pokoj_1311", "pokoj_1411", "ogrod_1411", "ogrod_1511a", "ogrod_1511b",
         "pokoj_1511a", "pokoj_1511b"]
URZ = ("LC29H", "Pixel")
OKNO, KROK = 60.0, 30.0
TOL = 1.0
SZER_WASKI = 0.03
PASMO_B = (0.08, 0.25)
PASMO_A = (0.08, 0.45)
GPSENSE_BLAD = {"ogrod": 0.57, "pokoj": 0.6}
METODY = ["M0 GPSense (reimplementacja wg opisu)", "M1 okresowosc + widmo", "M2 okresowosc + filtr waski + szczyty",
          "M3 okresowosc + pasmo B + szczyty", "ablacja M1: wszystkie systemy", "ablacja M1: 1 sygnal",
          "ablacja M1: 4 sygnaly", "odniesienie: breathing_rate.py (widmo laczne)"]
GLOWNE = METODY[:3]


def widmo(x, fs, pasmo):
    n = len(x)
    nf = 8 * n
    P = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(n), nf)) ** 2
    f = np.fft.rfftfreq(nf, 1 / fs)
    return f, P, (f >= pasmo[0]) & (f <= pasmo[1])


def okresowosc(x, fs, pasmo):
    f, P, m = widmo(x, fs, pasmo)
    med = np.median(P[m])
    i = int(np.argmax(np.where(m, P, -np.inf)))
    return (float(P[i] / med) if med > 0 else np.nan), float(f[i])


def filtr(x, fs, lo, hi):
    n = len(x)
    X = np.fft.rfft(x - x.mean())
    f = np.fft.rfftfreq(n, 1 / fs)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, n)


def przebieg_okresowy(GO, S, ta, tb, n_sat=2, wszystkie=False):
    G = GO.G
    O = G.okno(S, ta, tb, baza=None)
    if O is None:
        return None
    Zf = GO.pasmowy(O["Za"])
    X = Zf.real
    fs = float(G.FS)
    ok = np.isfinite(X).all(0) & (np.nanstd(X, 0) > 0)
    if not wszystkie:
        ok &= np.asarray(S["gps"], bool)
    kand = []
    for k in np.flatnonzero(ok):
        h, fp = okresowosc(X[:, k], fs, PASMO_A)
        if np.isfinite(h):
            kand.append((h, k, fp))
    if not kand:
        return None
    kand.sort(key=lambda v: -v[0])
    naj = kand[:n_sat]
    xs = [X[:, k] for _, k, _ in naj]
    x = xs[0] / np.std(xs[0])
    for x2 in xs[1:]:
        s = np.sign(np.corrcoef(xs[0], x2)[0, 1]) or 1.0
        x = x + s * x2 / np.std(x2)
    return dict(t=O["t"] - ta, x=x, fs=fs, wyb=[(S["sig"][k], h, 60 * fp) for h, k, fp in naj])


def czestosci(GO, r):
    x, t, fs = r["x"], r["t"], r["fs"]
    f, P, m = widmo(x, fs, PASMO_A)
    fp = float(f[int(np.argmax(np.where(m, P, -np.inf)))])
    out = {METODY[1]: 60 * fp}
    xw = filtr(x, fs, max(fp - SZER_WASKI, 0.01), fp + SZER_WASKI)
    out[METODY[2]] = GO.czestosc_szczyty(xw, t)[0]
    xb = filtr(x, fs, *PASMO_B)
    out[METODY[3]] = GO.czestosc_szczyty(xb, t)[0]
    return out, fp


def okna_etapu(t0, t1):
    out = [("caly etap", t0, t1)]
    c = t0
    while c + OKNO <= t1 + 1e-6:
        out.append(("60 s", c, c + OKNO))
        c += KROK
    return out


def f0_okna(wd, a, b, f0_etapu):
    w = wd[(wd >= a - 1) & (wd <= b + 1)]
    return 60.0 / float(np.median(np.diff(w))) if len(w) >= 3 else f0_etapu


def jedno_okno(TS, CS, GO, S, a, b):
    res, info = {}, {}
    try:
        r0 = GO.przebieg(S.S, a, b, "_a", 2, False)
    except Exception:
        r0 = None
    if r0 is not None:
        t, x, _ = r0
        res[METODY[0]] = GO.czestosc_szczyty(x, t)[0]
    try:
        r = przebieg_okresowy(GO, S.S, a, b, 2, False)
    except Exception:
        r = None
    if r is not None:
        cz, fp = czestosci(GO, r)
        res.update(cz)
        info = dict(wybrane="; ".join(f"{k} ({h:.1f}x, {f:.2f}/min)" for k, h, f in r["wyb"]), r=r)
    for met, kw in ((METODY[4], dict(n_sat=2, wszystkie=True)), (METODY[5], dict(n_sat=1)),
                    (METODY[6], dict(n_sat=4))):
        try:
            rr = przebieg_okresowy(GO, S.S, a, b, **kw)
        except Exception:
            rr = None
        if rr is not None:
            res[met] = czestosci(GO, rr)[0][METODY[1]]
    try:
        res[METODY[7]] = CS.szczyty(S, TS.CZ, TS.M, a, b)[0]
    except Exception:
        pass
    return res, info


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--sesje", nargs="+", default=SESJE)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    buf = []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)

    t_start = time.time()
    import same_satellite as TS
    import breathing_rate_per_satellite as CS
    GO, W = TS.GO, TS.W
    global PASMO_A
    PASMO_A = tuple(getattr(GO, "PASMO", PASMO_A))
    for nazwa in ("G", "przebieg", "pasmowy", "czestosc_szczyty"):
        if not hasattr(GO, nazwa):
            sys.exit(f"GPSense module ({GO.__name__}) has no '{nazwa}' - this is not gpsense_breathing.py v1; aborted.")
    p(f"breathing_periodicity.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; band {PASMO_A} Hz, windows: whole stage + "
      f"{OKNO:.0f} s every {KROK:.0f} s; hit |error| <= {TOL} /min; narrow filter +-{SZER_WASKI} Hz; band B {PASMO_B}")
    f0_rytm = {r: 60.0 / T for r, T in TS.RYTM.items()}
    wiersze, przyklady = [], {}
    for ses in a.sesje:
        teren = "ogrod" if ses.startswith("ogrod") else "pokoj"
        opis = TS.OPIS.get(ses, ses)
        try:
            et = TS.etapy(ses)
        except Exception as e:
            p(f"{opis}: no stages ({type(e).__name__}: {e}) - skipping")
            continue
        for dev in URZ:
            try:
                S = TS.Sesja(ses, dev)
            except Exception as e:
                p(f"{opis} {dev}: not loaded ({type(e).__name__}: {e}) - skipping")
                continue
            for eid, rytm, t0, t1, wd in et:
                for rodz_okna, a0, b0 in okna_etapu(t0, t1):
                    f0 = f0_okna(np.asarray(wd), a0, b0, f0_rytm[rytm])
                    res, info = jedno_okno(TS, CS, GO, S, a0, b0)
                    for met, fe in res.items():
                        wiersze.append(dict(sesja=opis, teren=teren, urz=dev, etap=eid, rodzaj="oddech", okno=rodz_okna,
                                            t0=round(a0, 1), f0=round(f0, 3), metoda=met, f_est=fe,
                                            blad=abs(fe - f0) if np.isfinite(fe) else np.nan,
                                            wybrane=info.get("wybrane", "") if met == METODY[1] else ""))
                    if rodz_okna == "caly etap" and (ses, dev) not in przyklady and "r" in info:
                        przyklady[(ses, dev)] = (eid, f0, info["r"], res)
            for nazwa, a0, b0 in CS.kontrole_okna(W, ses, TS.RYTM, OKNO):
                res, _ = jedno_okno(TS, CS, GO, S, a0, b0)
                for met, fe in res.items():
                    for f0 in f0_rytm.values():
                        wiersze.append(dict(sesja=opis, teren=teren, urz=dev, etap=nazwa, rodzaj="kontrola",
                                            okno="60 s", t0=round(a0, 1), f0=round(f0, 3), metoda=met, f_est=fe,
                                            blad=abs(fe - f0) if np.isfinite(fe) else np.nan, wybrane=""))
            p(f"  {opis} {dev}: done ({time.time() - t_start:.0f} s)")
            pd.DataFrame(wiersze).to_csv(os.path.join(OUT, "okna.csv"), index=False, encoding="utf-8-sig")
    T = pd.DataFrame(wiersze)
    if not len(T):
        p("No results.")
        return
    T["trafia"] = T.blad <= TOL
    T.to_csv(os.path.join(OUT, "okna.csv"), index=False, encoding="utf-8-sig")
    agg = (T.groupby(["teren", "okno", "rodzaj", "metoda", "urz"], sort=False)
           .agg(n=("blad", "size"), brak=("blad", lambda v: int(v.isna().sum())), sredni_blad=("blad", "mean"),
                mediana_bledu=("blad", "median"), trafien=("trafia", "mean")).reset_index())
    agg.to_csv(os.path.join(OUT, "podsumowanie.csv"), index=False, encoding="utf-8-sig", float_format="%.3f")

    r = T[(T.okno == "caly etap") & (T.rodzaj == "oddech") & (T.metoda == METODY[0]) & T.sesja.str.contains("15.11")]
    if len(r):
        p(f"\nREGRESSION M0 (GPSense, whole stages 15.11): hits {int(r.trafia.sum())}/{len(r)} "
          f"(gpsense_breathing_spectrum.py: 2/32; window here = full WDECH cycles as there)")
    for teren in ("ogrod", "pokoj"):
        for okno in ("60 s", "caly etap"):
            g = agg[(agg.teren == teren) & (agg.okno == okno)]
            if not len(g):
                continue
            p(f"\n=== {teren.upper()} | window {okno} | GPSense.pdf: mean error {GPSENSE_BLAD[teren]} /min "
              f"({'60 s, outdoors' if teren == 'ogrod' else '90 s, indoors with repeater'})")
            p(f"  {'method':<44}{'dev':<7}{'n':>5}{'mean':>8}{'median':>9}{'+-1/min':>9}   control +-1/min")
            for met in METODY:
                for dev in URZ:
                    o = g[(g.metoda == met) & (g.urz == dev) & (g.rodzaj == "oddech")]
                    k = agg[(agg.teren == teren) & (agg.okno == "60 s") & (agg.metoda == met) & (agg.urz == dev)
                            & (agg.rodzaj == "kontrola")]
                    if not len(o):
                        continue
                    o = o.iloc[0]
                    kk = f"{k.trafien.iloc[0]:.0%}" if len(k) else "-"
                    p(f"  {met:<44}{dev:<7}{o.n:>5}{o.sredni_blad:>8.2f}{o.mediana_bledu:>9.2f}{o.trafien:>9.0%}   {kk}")
    p("\nHow to read: a method shows the rhythm when the hit rate in breathing is clearly higher than in the control "
      "(chance about 9% for the 0.08-0.45 Hz band). The mean error is sensitive to missed windows (bimodal distribution) - "
      "compare with GPSense (0.57 /min) only together with the hit rate. Main methods: M0 (previous state), "
      "M1, M2; M3 and ablations - secondary.")

    rng = np.random.default_rng(0)
    pan = [(t, o) for t in ("ogrod", "pokoj") for o in ("60 s", "caly etap")]
    fig, axs = plt.subplots(len(pan), 1, figsize=(13, 3.2 * len(pan)), sharex=True)
    for ax, (teren, okno) in zip(axs, pan):
        for j, met in enumerate(METODY):
            for d, (dev, kol) in enumerate(((URZ[0], "#2a78d6"), (URZ[1], "#eb6834"))):
                e = T[(T.teren == teren) & (T.okno == okno) & (T.metoda == met) & (T.urz == dev)
                      & (T.rodzaj == "oddech")].blad.dropna().clip(upper=15)
                xx = j + (d - 0.5) * 0.35
                ax.scatter(xx + rng.uniform(-0.12, 0.12, len(e)), e, s=8, color=kol, alpha=0.6, lw=0,
                           label=dev if j == 0 else None)
                if len(e):
                    ax.hlines(e.median(), xx - 0.15, xx + 0.15, color="k", lw=1.6)
        ax.axhline(GPSENSE_BLAD[teren], color="#1baf7a", ls="--", lw=1, label="GPSense.pdf")
        ax.axhline(TOL, color="0.4", ls=":", lw=0.8)
        ax.set_ylabel("|error| [/min]\n(clipped at 15)")
        ax.set_title(f"{teren}, window {okno}", loc="left", fontsize=9)
        ax.legend(fontsize=7, loc="upper right")
        ax.grid(axis="y", alpha=0.3)
    axs[-1].set_xticks(range(len(METODY)), [m.replace(" + ", "\n+ ").replace(": ", ":\n") for m in METODY], fontsize=7)
    fig.suptitle("Breathing: frequency error (line = median); breathing, no control", x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "bledy.png"), dpi=140)
    plt.close(fig)
    for (ses, dev), (eid, f0, r, res) in przyklady.items():
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 3.2), gridspec_kw=dict(width_ratios=[1.4, 1]))
        a1.plot(r["t"], r["x"], lw=0.8, color="#2a78d6")
        a1.set_xlabel("time in stage [s]")
        a1.set_ylabel("waveform (2 most\nperiodic signals)")
        f, P, m = widmo(r["x"], r["fs"], PASMO_A)
        v = (60 * f >= 1.5) & (60 * f <= 30)
        a2.plot(60 * f[v], P[v] / np.median(P[m]), color="#2a78d6")
        a2.axvline(f0, color="tab:green", ls="--", label=f"metronome {f0:.2f}")
        for met, c in ((METODY[0], "tab:red"), (METODY[1], "k")):
            if np.isfinite(res.get(met, np.nan)):
                a2.axvline(res[met], color=c, lw=1, label=f"{met.split(' ')[0]} {res[met]:.2f}")
        a2.set_xlabel("frequency [/min]")
        a2.legend(fontsize=7)
        fig.suptitle(f"{TS.OPIS.get(ses, ses)} | {dev} | {eid} | selected: " + ", ".join(k for k, _, _ in r["wyb"]),
                     x=0.01, ha="left", fontsize=9)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, f"przyklad_{ses}_{dev}_{eid.replace('#', '_')}.png"), dpi=130)
        plt.close(fig)
    p(f"\nTime: {time.time() - t_start:.0f} s; results: {OUT}")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")


if __name__ == "__main__":
    main()
