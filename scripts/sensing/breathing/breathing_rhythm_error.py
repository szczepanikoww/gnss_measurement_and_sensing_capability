import os, sys, io
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import breathing_new_day_3methods as M
import commonv2 as W

OUT = M.OUT
OKNA, KROK, MARG, PROG = (60, 100), 30, 10, 1.0
MET = {"1 sygnal=podnosna": "med_fp", "2 GPSense 1:1 (amp)": "f_szczyty", "3 wybrana (czestosc)": "f_est"}
RYTMY = {"7.5/min": 7.5, "6/min": 6.0}


def f_metronom(fz, etap, a, b):
    wd = fz[(fz.etap == etap) & (fz.faza == "WDECH")].t.to_numpy()
    wd = wd[(wd >= a) & (wd <= b)]
    return 60.0 / np.median(np.diff(wd)) if len(wd) >= 3 else np.nan


def main():
    buf = io.StringIO()

    def p(s=""):
        print(s, flush=True); buf.write(s + "\n")
    rows = []
    for dev in ("LC29H", "Pixel"):
        for lab, ses in M.DZIEN.items():
            S, cn = M.sesja_amp(ses, dev)
            Cd = cn - cn.rolling(31, center=True, min_periods=10).median()
            z = W.zdarzenia(ses); fz = W.fazy(ses)
            for r in z.itertuples():
                if r.etap not in M.ETAP_KL:
                    continue
                for dl in OKNA:
                    a = r.t0 + MARG
                    while a + dl <= r.t1 - MARG + 1e-6:
                        c = M.cechy_okna(S, Cd, a, a + dl)
                        if r.etap in ("oddech8", "oddech10"):
                            celow = [("oddech", M.ETAP_KL[r.etap], f_metronom(fz, r.etap, a, a + dl))]
                        else:
                            celow = [("kontrola", f"{r.etap} vs {k}", f0) for k, f0 in RYTMY.items()]
                        for rodz, opis, f0 in celow:
                            for nm, kol in MET.items():
                                fe = c.get(kol, np.nan)
                                rows.append(dict(urz=dev, dzien=lab, okno=dl, metoda=nm, rodzaj=rodz, opis=opis,
                                                 etap=r.etap, t0=a, f_wzorzec=f0, f_est=fe,
                                                 blad=abs(fe - f0) if np.isfinite(fe) else np.nan))
                        a += KROK
    T = pd.DataFrame(rows)
    T["traf"] = T.blad <= PROG
    T.to_csv(os.path.join(OUT, "rytm_okna.csv"), index=False, encoding="utf-8")

    def agg(g):
        return pd.Series(dict(n=len(g), bez_estymaty=int(g.blad.isna().sum()),
                              proc_traf=100 * g.traf.mean(),
                              mediana_bledu=g.blad.median(), sredni_blad=g.blad.mean()))
    klucz = ["urz", "okno", "metoda", "dzien", "rodzaj"]
    A = T.groupby(klucz, sort=False).apply(agg).reset_index()
    Aw = T.assign(dzien="oba dni").groupby(klucz, sort=False).apply(agg).reset_index()
    A = pd.concat([A, Aw]); A.to_csv(os.path.join(OUT, "rytm_podsumowanie.csv"), index=False, encoding="utf-8", float_format="%.3f")
    R = T[T.rodzaj == "oddech"].groupby(["urz", "okno", "metoda", "dzien", "opis"], sort=False).apply(agg).reset_index()
    R.to_csv(os.path.join(OUT, "rytm_per_rytm.csv"), index=False, encoding="utf-8", float_format="%.3f")

    p(f"Is the rhythm detected correctly: |error| <= {PROG} bpm relative to the metronome; windows {OKNA} s every {KROK} s; NO PHASE, no training")
    p("control = background / presence with fake rhythm 7.5 and 6/min (chance level). mean error = mean |f_est - f_ref| over ALL windows with an estimate.")
    for dev in ("LC29H", "Pixel"):
        for dl in OKNA:
            p(f"\n=== {dev} | window {dl} s")
            p(f"{'method':<24}{'day':<9}{'kind':<10}{'n':>5}{'none':>5}{'<=1bpm':>8}{'median':>9}{'mean':>8}")
            g = A[(A.urz == dev) & (A.okno == dl)]
            for r in g.itertuples():
                p(f"{r.metoda:<24}{r.dzien:<9}{r.rodzaj:<10}{int(r.n):>5}{int(r.bez_estymaty):>5}{r.proc_traf:>7.0f}%{r.mediana_bledu:>9.2f}{r.sredni_blad:>8.2f}")
            p("  per rhythm (breathing):")
            for r in R[(R.urz == dev) & (R.okno == dl)].itertuples():
                p(f"    {r.metoda:<24}{r.dzien:<7}{r.opis:<9} n={int(r.n):>3}  <=1bpm {r.proc_traf:>4.0f}%  median {r.mediana_bledu:.2f}  mean {r.sredni_blad:.2f}")
    p("\n=== MEAN ERROR OVER ALL BREATHING WINDOWS (both rhythms, both days) [bpm]; GPSense: 0.6 (room, 90 s), 0.57 (outdoors, 60 s)")
    S0 = T[T.rodzaj == "oddech"].groupby(["urz", "okno", "metoda"], sort=False).blad.agg(["count", "mean", "median"])
    p(S0.round(2).to_string())
    open(os.path.join(OUT, "rytm_raport.txt"), "w", encoding="utf-8").write(buf.getvalue())
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharey=True)
    for i, dev in enumerate(("LC29H", "Pixel")):
        for j, dl in enumerate(OKNA):
            ax = axes[i, j]; g = A[(A.urz == dev) & (A.okno == dl) & (A.dzien != "oba dni")]
            etyk = [(m, d) for m in MET for d in M.DZIEN]
            x = np.arange(len(etyk))
            for k, (rodz, kol) in enumerate((("oddech", "#2a78d6"), ("kontrola", "#9a9893"))):
                v = [g[(g.metoda == m) & (g.dzien == d) & (g.rodzaj == rodz)].proc_traf.mean() for m, d in etyk]
                ax.bar(x + (k - 0.5) * 0.38, v, 0.38, color=kol, label=rodz)
            ax.set_xticks(x, [f"{m[0]} {d}" for m, d in etyk], fontsize=8)
            ax.set_title(f"{dev} | window {dl} s", fontsize=9)
            if j == 0: ax.set_ylabel("windows with error <= 1 bpm [%]")
            if i == 0 and j == 0: ax.legend(fontsize=8)
    fig.suptitle("Breathing rhythm detected correctly (1 = subcarrier, 2 = GPSense amp, 3 = breathing_rate.py)", fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "rytm_trafienia.png"), dpi=130); plt.close(fig)
    print("Results: " + OUT)


if __name__ == "__main__":
    main()
