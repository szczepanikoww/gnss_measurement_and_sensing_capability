import os, io, time, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from scipy.signal import find_peaks
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import commonv2 as W
import gpsense_core as G

OUT = os.path.join(W.TU, "wyniki", "gpsense_oddech"); os.makedirs(OUT, exist_ok=True)
PASMO = (0.08, 0.45)
OKNA, KROK = (60, 90), 30
F0 = {"oddech8": 0.125, "oddech10": 0.1, "oddech": 0.125}
GPSENSE_BLAD = {60: 0.57, 90: 0.6}
WARIANTY = {"GPSense 1:1 (2 satelity, amp+faza)": dict(w="", n=2, wsz=False),
            "ablacja: bez fazy": dict(w="_a", n=2, wsz=False),
            "ablacja: wszystkie systemy": dict(w="", n=2, wsz=True),
            "ablacja: 1 satelita": dict(w="", n=1, wsz=False)}
GLOWNY = "GPSense 1:1 (2 satelity, amp+faza)"


def pasmowy(Z, fs=G.FS):
    ok = np.isfinite(Z.real).all(0)
    out = np.full(Z.shape, np.nan + 0j)
    if not ok.any():
        return out
    X = Z[:, ok] - Z[:, ok].mean(0)
    n = len(X); f = np.abs(np.fft.fftfreq(n, 1 / fs))
    m = (f >= PASMO[0]) & (f <= PASMO[1])
    out[:, ok] = np.fft.ifft(np.fft.fft(X, axis=0) * m[:, None], axis=0)
    return out


def rzut(z):
    X = np.c_[z.real, z.imag]
    X = X - X.mean(0)
    _, _, vt = np.linalg.svd(X, full_matrices=False)
    return X @ vt[0]


def czestosc_szczyty(x, t):
    sd = np.std(x)
    if not np.isfinite(sd) or sd == 0:
        return np.nan, np.array([], int)
    pk, _ = find_peaks(x, distance=int(2.5 * G.FS), prominence=0.5 * sd)
    if len(pk) < 2:
        return np.nan, pk
    return 60.0 * (len(pk) - 1) / (t[pk[-1]] - t[pk[0]]), pk


def czestosc_widmo(x, fs=G.FS):
    n = len(x); nf = 8 * n
    P = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(n), nf)) ** 2
    f = np.fft.rfftfreq(nf, 1 / fs)
    m = (f >= PASMO[0]) & (f <= PASMO[1])
    return 60.0 * f[m][np.argmax(P[m])]


def przebieg(S, ta, tb, w="", n_sat=2, wsz=False):
    O = G.okno(S, ta, tb, baza=None)
    if O is None:
        return None
    Zf = pasmowy(O["Zc" if not w else "Za"])
    X = np.full(Zf.shape[1], np.nan)
    ok = np.isfinite(Zf.real).all(0)
    X[ok] = np.mean(np.abs(Zf[:, ok]) ** 2, 0)
    O2 = dict(O); O2["var" + w] = X
    _, sek = G.sektory(O2, S["gps"], S["os"], w=w, wszystkie_sys=wsz)
    if not sek:
        return None
    naj = sorted(sek.values(), key=lambda v: -v[1])[:n_sat]
    xs = [rzut(Zf[:, k]) if not w else Zf[:, k].real for k, _ in naj]
    x = xs[0] / np.std(xs[0])
    for x2 in xs[1:]:
        s = np.sign(np.corrcoef(xs[0], x2)[0, 1]) or 1.0
        x = x + s * x2 / np.std(x2)
    return O["t"] - ta, x, [S["sig"][k] for k, _ in naj]


def okna_etapu(ta, tb, dl):
    out, c = [], ta
    while c + dl <= tb + 1e-6:
        out.append((c, c + dl)); c += KROK
    return out


def zadania_sesji(ses):
    z = W.zdarzenia(ses); f = W.fazy(ses)
    out = []
    if f is not None:
        for etap in sorted(f.etap.unique()):
            if not str(etap).startswith("oddech"):
                continue
            wd = np.sort(f[(f.etap == etap) & (f.faza == "WDECH")].t.to_numpy())
            if ses == "d2":
                wd = wd[:51]
            if len(wd) >= 5:
                out.append((etap, "oddech", F0.get(etap, 0.125), wd[0], wd[-1], ses))
    kontrole = [("obecnosc", ses), ("tlo_start", ses), ("tlo_koniec", ses)]
    if ses == "d2":
        kontrole = [(e, s) for s in ("a", "b") for e in ("tlo_start", "tlo_koniec")]
    f0s = sorted({F0.get(e[0], 0.125) for e in out}) or [0.125]
    for etap, s in kontrole:
        if not os.path.exists(os.path.join(W.kat(s), "zdarzenia.csv")):
            continue
        zz = W.zdarzenia(s)
        r = zz[zz.etap == etap]
        if not len(r):
            continue
        ta, tb = r.t0.min() + 10, r.t1.max() - 10
        for f0 in f0s:
            out.append((f"{etap}" + (f" ({s})" if s != ses else ""), "control", f0, ta, tb, s))
    return out


def main():
    buf = io.StringIO(); rows = []; t_start = time.time()
    przyklady = {}

    def p(s=""):
        print(s, flush=True); buf.write(s + "\n")
    p(f"gpsense_breathing.py v1 (08.11) - {time.strftime('%Y-%m-%d %H:%M')}; band {PASMO[0]}-{PASMO[1]} Hz, "
      f"windows {OKNA} s every {KROK} s; GPSense: {'+'.join(G.SYS_GPSENSE)}, spline {G.FS} Hz")
    cache_S = {}

    def daj_S(s, dev):
        if (s, dev) not in cache_S:
            cache_S[(s, dev)] = G.sesja(s, dev)
        return cache_S[(s, dev)]

    for ses in ("d2", "ogrod", "pokoj"):
        if not os.path.exists(os.path.join(W.kat(ses), "raw.bin")):
            p(f"\n### {ses}: no data - skipping"); continue
        zad = zadania_sesji(ses)
        for dev in ("LC29H", "Pixel"):
            try:
                S0 = daj_S(ses, dev)
            except FileNotFoundError as e:
                p(f"\n### {ses} {dev}: no data ({e})"); continue
            p(f"\n{'#' * 100}\n# {ses} | {dev} | {W.SES[ses]['opis']}; signals with phase (GPS+BDS) "
              f"{int((S0['z_faza'] & S0['gps']).sum())} of {int(S0['gps'].sum())}")
            for etap, rodz, f0, ta, tb, s in zad:
                try:
                    S = daj_S(s, dev)
                except FileNotFoundError:
                    continue
                for dl in OKNA:
                    for war, kw in WARIANTY.items():
                        for (a, b) in okna_etapu(ta, tb, dl):
                            r = przebieg(S, a, b, kw["w"], kw["n"], kw["wsz"])
                            if r is None:
                                continue
                            t, x, wyb = r
                            fp, pk = czestosc_szczyty(x, t)
                            fw = czestosc_widmo(x)
                            rows.append(dict(sesja=ses, urz=dev, etap=etap, rodzaj=rodz, f0_min=60 * f0, okno_s=dl,
                                             wariant=war, t0=a, czest_szczyty=fp, czest_widmo=fw,
                                             blad_szczyty=abs(fp - 60 * f0) if np.isfinite(fp) else np.nan,
                                             blad_widmo=abs(fw - 60 * f0), satelity="; ".join(wyb)))
                            if war == GLOWNY and rodz == "oddech" and dl == 90 and (ses, dev) not in przyklady:
                                przyklady[(ses, dev)] = (t, x, pk, fp, f0, etap, wyb)
            pd.DataFrame(rows).to_csv(os.path.join(OUT, "okna.csv"), index=False, encoding="utf-8")
    if not rows:
        p("No results - run kopiuj_dane.py"); return
    T = pd.DataFrame(rows)
    T["traf_szczyty"] = T.blad_szczyty <= 1.0; T["traf_widmo"] = T.blad_widmo <= 1.0
    agg = T.groupby(["sesja", "urz", "rodzaj", "etap", "f0_min", "okno_s", "wariant"], sort=False).agg(
        n=("blad_szczyty", "size"), brak_szczytow=("blad_szczyty", lambda v: int(v.isna().sum())),
        med_blad=("blad_szczyty", "median"), sr_blad=("blad_szczyty", "mean"),
        traf_1min=("traf_szczyty", "mean"), med_blad_widmo=("blad_widmo", "median"),
        traf_widmo=("traf_widmo", "mean")).reset_index()
    agg.to_csv(os.path.join(OUT, "podsumowanie.csv"), index=False, encoding="utf-8", float_format="%.3f")
    for (ses, dev), g in agg.groupby(["sesja", "urz"], sort=False):
        p(f"\n=== {ses} | {dev}")
        for dl in OKNA:
            p(f"  window {dl} s (GPSense: mean error {GPSENSE_BLAD[dl]} /min)")
            p(f"    {'stage':<24}{'kind':<10}{'rhythm':>6} {'variant':<36}{'n':>4}{'med':>7}{'sr':>7}{'+-1/min':>9}"
              f"{'spectrum med':>13}{'+-1':>6}")
            for r in g[g.okno_s == dl].itertuples():
                p(f"    {r.etap:<24}{r.rodzaj:<10}{r.f0_min:>6.1f} {r.wariant:<36}{r.n:>4}{r.med_blad:>7.2f}"
                  f"{r.sr_blad:>7.2f}{r.traf_1min:>9.0%}{r.med_blad_widmo:>11.2f}{r.traf_widmo:>6.0%}")
    p("\nHow to read: 'med' / 'sr' = median / mean error of breaths per minute from peaks (GPSense);"
      " '+-1/min' = fraction of windows with error <= 1/min.\nControl = the same pipeline on a segment without rhythm: its '+-1/min' "
      "is the chance level. Breathing is visible only when the breathing result is clearly better than the control.\n"
      "Comparison with A8 (01.11, amplitude only, peaks, 90 s window): median 0.75 /min (band B), spectrum 0.21 /min.")
    p(f"\nTime: {time.time() - t_start:.0f} s")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write(buf.getvalue())
    wykresy(T, przyklady)
    print("\nResults: " + OUT)


def wykresy(T, przyklady):
    G0 = T[T.wariant == GLOWNY]
    klucze = G0.drop_duplicates(["sesja", "urz"])[["sesja", "urz"]].values.tolist()
    if klucze:
        fig, axes = plt.subplots(len(OKNA), len(klucze), figsize=(3.2 * len(klucze), 3.6 * len(OKNA)),
                                 squeeze=False, sharey=True)
        rng = np.random.default_rng(0)
        for i, dl in enumerate(OKNA):
            for j, (ses, dev) in enumerate(klucze):
                ax = axes[i, j]
                g = G0[(G0.sesja == ses) & (G0.urz == dev) & (G0.okno_s == dl)]
                for x, (rodz, kol) in enumerate((("oddech", "#2a78d6"), ("kontrola", "#9a9893"))):
                    e = g[g.rodzaj == rodz].blad_szczyty.clip(upper=15).dropna()
                    ax.scatter(x + rng.uniform(-0.2, 0.2, len(e)), e, s=12, color=kol, alpha=0.7, lw=0)
                    if len(e):
                        ax.hlines(e.median(), x - 0.28, x + 0.28, color="#0b0b0b", lw=1.8)
                ax.axhline(GPSENSE_BLAD[dl], color="#eb6834", ls="--", lw=1)
                ax.axhline(1.0, color="#52514e", ls=":", lw=0.8)
                ax.set_xticks([0, 1], ["oddech", "kontrola"]); ax.set_title(f"{ses} | {dev} | {dl} s", fontsize=9)
                if j == 0:
                    ax.set_ylabel("|error| [breaths/min] (clipped at 15)")
        fig.suptitle("R1  GPSense (amplitude + phase, 2 satellites, peaks): breathing-rate error in windows;\n"
                     "orange = GPSense error from the publication, dotted = 1/min, line = median", x=0.01, ha="left",
                     fontsize=10)
        fig.tight_layout(); fig.savefig(os.path.join(OUT, "R1_bledy.png"), dpi=140); plt.close(fig)
    for (ses, dev), (t, x, pk, fp, f0, etap, wyb) in przyklady.items():
        fig, ax = plt.subplots(figsize=(11, 3))
        ax.plot(t, x, lw=0.9, color="#2a78d6")
        ax.plot(t[pk], x[pk], "v", color="#eb6834", ms=6, label=f"peaks: {fp:.2f} /min (rhythm {60 * f0:.1f} /min)")
        ax.set_xlabel("time in window [s]"); ax.set_ylabel("waveform (rel. units)"); ax.legend(fontsize=8)
        ax.set_title(f"R2  {ses} | {dev} | {etap} | 90 s window | satellites: {', '.join(wyb)}", fontsize=9, loc="left")
        fig.tight_layout(); fig.savefig(os.path.join(OUT, f"R2_przyklad_{ses}_{dev}.png"), dpi=140); plt.close(fig)


if __name__ == "__main__":
    main()
