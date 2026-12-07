import argparse
import csv
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd
import paths

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from event_analysis import czytaj_zdarzenia, czytaj_lc29h
from breathing import (czytaj_fazy, czytaj_pixel, seria_cn0, bez_trendu,
                    cykle_okna, wycinek, widmo)


def wybielone(x, nfft, szer):
    f, p = widmo(x, nfft)
    df = f[1] - f[0]
    n = max(3, int(round(szer / df)) | 1)
    tlo = pd.Series(p).rolling(n, center=True, min_periods=1).median().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        w = np.where(tlo > 0, p / tlo, np.nan)
    return f, w


def parabola(f, y, i):
    if 0 < i < len(y) - 1 and np.all(np.isfinite(y[i - 1:i + 2])):
        a, b, c = y[i - 1], y[i], y[i + 1]
        d = a - 2 * b + c
        if d < 0:
            return f[i] + 0.5 * (a - c) / d * (f[1] - f[0])
    return f[i]


def estymuj(syg, idx, ta, tb, pasmo, szer, K, pokrycie):
    T = tb - ta
    nfft = int(2 ** np.ceil(np.log2(max(T, 64) * 16)))
    widma = {}
    for kl, s in syg.items():
        x, _, _ = wycinek(s, idx, ta, tb, pokrycie)
        if x is None or np.nanstd(x) == 0:
            continue
        f, w = wybielone(x, nfft, szer)
        widma[kl] = w
    if not widma:
        return None
    m = (f >= pasmo[0]) & (f <= pasmo[1])
    if K and K < len(widma):
        rank = sorted(widma, key=lambda kl: -np.nanmax(widma[kl][m]))
        uzyte = rank[:K]
    else:
        uzyte = list(widma)
    laczne = np.nanmean([widma[kl] for kl in uzyte], axis=0)
    y = np.where(m, laczne, -np.inf)
    i = int(np.argmax(y))
    f_est = parabola(f, np.where(m, laczne, np.nan), i)
    H = float(laczne[i] / np.nanmedian(laczne[m]))
    return {"f_est": float(f_est), "H": H, "n": len(widma), "n_uzyte": len(uzyte),
            "f": f, "laczne": laczne, "m": m, "uzyte": uzyte}


def okna_przesuwne(ta, tb, okno, krok):
    out, t = [], ta
    while t + okno <= tb + 1e-6:
        out.append((t, t + okno))
        t += krok
    return out


def main():
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    ap = argparse.ArgumentParser(description="Blind breathing frequency from C/N0")
    ap.add_argument("katalog")
    ap.add_argument("--pixel")
    ap.add_argument("--etap")
    ap.add_argument("--pomin", type=int, default=0)
    ap.add_argument("--cykli", type=int)
    ap.add_argument("--udawaj-etap", metavar="ETAP",
                    help="control: stage window from zdarzenia.csv (without 10 s at the edges)")
    ap.add_argument("--okres", type=float, default=8.0, help="fake period for the control [s] (8)")
    ap.add_argument("--okno", type=float, default=0, help="length of sliding windows [s] (0 = none)")
    ap.add_argument("--krok", type=float, default=30, help="step of sliding windows [s] (30)")
    ap.add_argument("--K", type=int, default=0,
                    help="number of signals in the pooled spectrum (0 = all; blind selection)")
    ap.add_argument("--pasmo", nargs=2, type=float, default=(0.08, 0.45), metavar=("OD", "DO"))
    ap.add_argument("--wybiel", type=float, default=0.08, help="whitening width [Hz] (0.08)")
    ap.add_argument("--pokrycie", type=float, default=0.8)
    ap.add_argument("--csv")
    a = ap.parse_args()

    k = a.katalog
    zd = czytaj_zdarzenia(os.path.join(k, "zdarzenia.csv"))
    t_prot = min(z["t0"] for z in zd)
    if a.udawaj_etap:
        w = [z for z in zd if z["etap"] == a.udawaj_etap]
        if not w:
            sys.exit("Stage {} not found in zdarzenia.csv; available: {}".format(
                a.udawaj_etap, ", ".join(sorted(set(z["etap"] for z in zd)))))
        ta, tb = w[0]["t0"] + 10, w[0]["t1"] - 10
        f0 = 1.0 / a.okres
        tryb, suf = "kontrola", "_kontrola_" + a.udawaj_etap
    else:
        fazy = czytaj_fazy(os.path.join(k, "fazy.csv"), a.etap)
        if not fazy:
            sys.exit("No WDECH/WYDECH in fazy.csv - control? use --udawaj-etap")
        granice, okres = cykle_okna(fazy, a.pomin)
        if a.cykli:
            granice = granice[:a.cykli + 1]
        ta, tb, f0 = granice[0], granice[-1], 1.0 / okres
        tryb, suf = "oddech", ("_" + a.etap if a.etap else "")
    t_kon = max([z["t1"] for z in zd] + [tb])
    idx = np.arange(int(min(t_prot, ta)) - 60, int(t_kon) + 60)
    data = dt.datetime.fromtimestamp(t_prot, dt.timezone.utc)

    grupy = []
    print("LC29H: reading raw.bin ...")
    lc = czytaj_lc29h(os.path.join(k, "raw.bin"), data)
    grupy.append(("LC29H", {kl: bez_trendu(seria_cn0(v, idx)) for kl, v in lc.items()}))
    if a.pixel:
        print("Pixel: reading log ...")
        pc, _ = czytaj_pixel(a.pixel)
        grupy.append(("Pixel", {kl: bez_trendu(seria_cn0(v, idx)) for kl, v in pc.items()}))

    sesja = os.path.basename(os.path.normpath(k))
    out = open(os.path.join(paths.sesja(k), "czestosc{}.txt".format(suf)), "w")

    def p(s=""):
        print(s)
        out.write(s + "\n")

    p("breathing_rate.py v1 - {} [{}{}]".format(sesja, tryb, ", stage " + a.etap if a.etap else ""))
    p("window {:.0f} s ({} - {} UTC); f0 {} = {:.4f} Hz = {:.2f} breaths/min; band {:.2f}-{:.2f} Hz "
      "({:.1f}-{:.1f} /min); K = {}; rozdzielczosc 1/T = {:.2f} /min".format(
          tb - ta, dt.datetime.fromtimestamp(ta, dt.timezone.utc).strftime("%H:%M:%S"),
          dt.datetime.fromtimestamp(tb, dt.timezone.utc).strftime("%H:%M:%S"),
          "(fake)" if tryb == "kontrola" else "(pilot)", f0, 60 * f0, a.pasmo[0], a.pasmo[1],
          60 * a.pasmo[0], 60 * a.pasmo[1], a.K or "wszystkie", 60 / (tb - ta)))
    p("WARNING: f0 is NOT used to select signals or to find the peak - only for the error.")

    wiersze, rys = [], []
    for urz, syg in grupy:
        r = estymuj(syg, idx, ta, tb, a.pasmo, a.wybiel, a.K, a.pokrycie)
        p("\n" + "=" * 80 + "\n{} C/N0".format(urz))
        if r is None:
            p("no signals with coverage >= {:.0%}".format(a.pokrycie))
            continue
        bl = 60 * (r["f_est"] - f0)
        p("whole: signals {} (in the pooled spectrum {}); f_est = {:.4f} Hz = {:.2f} /min; "
          "blad = {:+.2f} /min; H = {:.2f}".format(r["n"], r["n_uzyte"], r["f_est"],
                                                    60 * r["f_est"], bl, r["H"]))
        rys.append((urz, r))
        wiersz = [sesja, tryb + ("/" + a.etap if a.etap else ""), a.udawaj_etap or "", urz,
                  round(tb - ta), r["n"], r["n_uzyte"], "{:.3f}".format(60 * f0),
                  "{:.3f}".format(60 * r["f_est"]), "{:+.3f}".format(bl), "{:.2f}".format(r["H"])]
        if a.okno:
            ok = okna_przesuwne(ta, tb, a.okno, a.krok)
            bledy, Hs = [], []
            p("windows {:.0f} s every {:.0f} s ({} windows):".format(a.okno, a.krok, len(ok)))
            for t0, t1 in ok:
                rr = estymuj(syg, idx, t0, t1, a.pasmo, a.wybiel, a.K, a.pokrycie)
                if rr is None:
                    continue
                b = 60 * (rr["f_est"] - f0)
                bledy.append(b)
                Hs.append(rr["H"])
                p("   {:>6.0f}-{:<6.0f} s: f_est {:5.2f} /min, error {:+6.2f} /min, H {:.2f}".format(
                    t0 - ta, t1 - ta, 60 * rr["f_est"], b, rr["H"]))
            if bledy:
                bb = np.abs(bledy)
                p("   |error|: median {:.2f} /min, mean {:.2f} /min; within +-1 /min: {}/{}; "
                  "H mediana {:.2f}".format(np.median(bb), np.mean(bb), int(np.sum(bb <= 1)),
                                            len(bb), np.median(Hs)))
                p("   (GPSense: 0.6 /min indoors with repeater, 90 s window; 0.57 /min outdoors, 1 min)")
                wiersz += [round(a.okno), len(bb), "{:.3f}".format(np.median(bb)),
                           "{:.3f}".format(np.mean(bb)), int(np.sum(bb <= 1))]
        wiersze.append(wiersz)
    out.close()

    if a.csv:
        nowy = not os.path.exists(a.csv)
        with open(a.csv, "a", newline="") as fh:
            w = csv.writer(fh)
            if nowy:
                w.writerow(["sesja", "tryb", "okno_kontroli", "urzadzenie", "okno_s", "n_syg",
                            "n_uzyte", "f0_min", "f_est_min", "blad_min", "H",
                            "okno_przes_s", "n_okien", "med_abs_blad", "sr_abs_blad", "w_1_min"])
            w.writerows(wiersze)
        print("appended to: " + a.csv)

    if rys:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(len(rys), 1, figsize=(10, 3 * len(rys)), squeeze=False)
        for ax, (urz, r) in zip(axes[:, 0], rys):
            mm = (r["f"] >= 0.03) & (r["f"] <= 0.5)
            ax.plot(60 * r["f"][mm], r["laczne"][mm], lw=0.9, color="#1f3b73")
            ax.axvspan(60 * a.pasmo[0], 60 * a.pasmo[1], color="grey", alpha=0.08, lw=0)
            ax.axvline(60 * f0, color="#2ca02c", ls="--", lw=1,
                       label="f0 {} {:.2f} /min".format("fake" if tryb == "kontrola" else "pilot",
                                                         60 * f0))
            ax.axvline(60 * r["f_est"], color="#d62728", lw=1,
                       label="f_est {:.2f} /min (H {:.2f})".format(60 * r["f_est"], r["H"]))
            ax.set_ylabel("{}\nwidmo laczne\n(wybielone)".format(urz), fontsize=8)
            ax.grid(alpha=0.3)
            ax.legend(fontsize=8)
        axes[-1, 0].set_xlabel("frequency [breaths/min]")
        fig.suptitle("{} - {}; okno {:.0f} s".format(sesja, tryb, tb - ta), fontsize=10)
        fig.tight_layout()
        plik = os.path.join(paths.sesja(k), "czestosc{}.png".format(suf))
        fig.savefig(plik, dpi=110)
        plt.close(fig)
        print("plot: " + plik)
    print("table: " + os.path.join(paths.sesja(k), "czestosc{}.txt".format(suf)))


if __name__ == "__main__":
    main()
