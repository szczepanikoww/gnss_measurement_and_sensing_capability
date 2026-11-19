import argparse
import csv
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd
import matplotlib
import paths
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from event_analysis import czytaj_zdarzenia, czytaj_lc29h, czytaj_pixel

SPOKOJ = {"PUSTKA", "SPOCZYNEK", "PUSTY_POKOJ", "STOJ_G"}
SPOKOJ_RANK = SPOKOJ | {"BOK10", "BOK15"}

KOLORY = {
    "PRZED": "#d62728", "LINIA": "#ff7f0e",
    "O10": "#e377c2", "O15": "#9467bd",
    "BOK10": "#7f7f7f", "BOK15": "#bcbd22",
    "N1": "#2ca02c", "N2": "#17becf", "N3": "#1f77b4",
    "STOJ_OD": "#8c564b", "OD8S": "#2ca02c",
}
ZAPAS = ["#1f77b4", "#2ca02c", "#9467bd", "#8c564b", "#17becf", "#bcbd22"]
KOLOR_URZ = {"LC29H": "#1f3b73", "Pixel": "#7b2d26"}
FAZY_KOLORY = ["#000000", "#d62728"]


def czytaj_fazy(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path) as fh:
        for r in csv.DictReader(fh):
            t = dt.datetime.strptime(r["t_utc"], "%Y-%m-%d %H:%M:%S.%f")
            out.append((t.replace(tzinfo=dt.timezone.utc).timestamp(), r["faza"]))
    return out


def siatka(obs, t0, t1, min_pokrycie):
    idx = np.arange(int(np.floor(t0)), int(np.ceil(t1)) + 1)
    out = {}
    for k, ser in obs.items():
        d = {}
        for t, c in ser:
            ti = int(round(t))
            if idx[0] <= ti <= idx[-1]:
                d[ti] = c
        if len(d) < min_pokrycie * len(idx):
            continue
        out[k] = pd.Series(d).reindex(idx)
    return idx, out


def bez_trendu(s, okno, m_spok):
    spok = s.where(m_spok)
    trend = spok.rolling(okno, center=True, min_periods=10).median()
    trend = trend.interpolate().bfill().ffill()
    return s - trend


def maska(idx, zd, stany, spoza, marg):
    m = np.zeros(len(idx), bool)
    for z in zd:
        if (z["stan"] in stany) != spoza:
            m |= (idx >= z["t0"] + marg) & (idx <= z["t1"] - marg)
    return m


def ranking(siat, idx, zd, okno, marg):
    m_spok = maska(idx, zd, SPOKOJ_RANK, False, marg)
    m_zd = maska(idx, zd, SPOKOJ_RANK, True, marg)
    wyn = []
    for k, s in siat.items():
        d = bez_trendu(s, okno, m_spok).to_numpy()
        a, b = d[m_zd], d[m_spok]
        a, b = a[~np.isnan(a)], b[~np.isnan(b)]
        if len(a) < 30 or len(b) < 30:
            continue
        r = np.sqrt(np.mean((a - np.median(b)) ** 2)) / max(np.std(b), 0.3)
        wyn.append((r, k, float(np.nanmedian(s))))
    return sorted(wyn, key=lambda w: -w[0]), m_spok


def wybierz(rank, ile, sygnaly):
    if sygnaly:
        chce = [x.strip() for x in sygnaly.split(";") if x.strip()]
        return [w for w in rank if " ".join(w[1]) in chce]
    return rank[:ile]


def main():
    ap = argparse.ArgumentParser(description="C/N0 over time with protocol-state stripes")
    ap.add_argument("katalog", help="LC29H session directory (raw.bin, zdarzenia.csv)")
    ap.add_argument("--pixel", help="GnssLogger .txt file")
    ap.add_argument("--ile", type=int, default=6, help="signals from each device (6)")
    ap.add_argument("--od", type=float, help="view start [min from protocol start]")
    ap.add_argument("--do", type=float, help="view end [min]")
    ap.add_argument("--detrend", action="store_true", help="plot after detrending")
    ap.add_argument("--okno", type=int, default=181, help="median window for the trend [s] (181)")
    ap.add_argument("--margines", type=float, default=3.0,
                    help="seconds to trim from interval edges in the ranking (3)")
    ap.add_argument("--sygnaly", help='np. "BDS 33 sig1;GPS 24 1176MHz" (names as in the ranking)')
    a = ap.parse_args()

    k = a.katalog
    zd_plik = os.path.join(k, "zdarzenia.csv")
    if not os.path.exists(zd_plik):
        sys.exit("Missing " + zd_plik)
    zd = czytaj_zdarzenia(zd_plik)
    fazy = czytaj_fazy(os.path.join(k, "fazy.csv"))
    t0 = min(z["t0"] for z in zd)
    t1 = max(z["t1"] for z in zd)
    if fazy:
        t1 = max(t1, max(t for t, _ in fazy) + 10)
    data = dt.datetime.fromtimestamp(t0, dt.timezone.utc)
    print("Protocol: {} intervals, {:.1f} min, start {} UTC; fazy.csv: {}".format(
        len(zd), (t1 - t0) / 60, data.strftime("%Y-%m-%d %H:%M:%S"),
        "{} phases".format(len(fazy)) if fazy else "none"))

    print("LC29H: reading raw.bin ...")
    urz = [("LC29H", czytaj_lc29h(os.path.join(k, "raw.bin"), data))]
    if a.pixel:
        print("Pixel: reading log (large file - may take about a minute) ...")
        urz.append(("Pixel", czytaj_pixel(a.pixel)))

    panele = []
    for nazwa, obs in urz:
        idx, siat = siatka(obs, t0, t1, 0.3)
        rank, m_spok = ranking(siat, idx, zd, a.okno, a.margines)
        print("\n{}: {} signals present in >= 30% of the session; ranking r (top 15):".format(
            nazwa, len(siat)))
        for r, kl, med in rank[:15]:
            print("  {:<22} r = {:4.1f}   median C/N0 {:5.1f} dB-Hz".format(" ".join(kl), r, med))
        for r, kl, med in wybierz(rank, a.ile, a.sygnaly):
            s = bez_trendu(siat[kl], a.okno, m_spok) if a.detrend else siat[kl]
            panele.append((nazwa, kl, r, idx, s))

    if not panele:
        sys.exit("No signals to plot.")

    xmin = a.od if a.od is not None else 0.0
    xmax = a.do if a.do is not None else (t1 - t0) / 60

    kolory = dict(KOLORY)
    zapas = iter(ZAPAS * 5)
    stany = []
    for z in zd:
        st = z["stan"]
        if st in SPOKOJ:
            continue
        if st not in kolory:
            kolory[st] = next(zapas)
        if st not in stany:
            stany.append(st)
    nazwy_faz = sorted(set(f for _, f in fazy))

    fig, axes = plt.subplots(len(panele), 1, figsize=(14, 1.4 * len(panele) + 1.8),
                             sharex=True, squeeze=False)
    axes = axes[:, 0]
    for ax, (nazwa, kl, r, idx, s) in zip(axes, panele):
        x = (idx - t0) / 60
        y = s.to_numpy()
        for z in zd:
            if z["stan"] not in SPOKOJ:
                ax.axvspan((z["t0"] - t0) / 60, (z["t1"] - t0) / 60,
                           color=kolory[z["stan"]], alpha=0.2, lw=0)
        for tf, f in fazy:
            ax.axvline((tf - t0) / 60, ymin=0.88, ymax=1.0, lw=0.6,
                       color=FAZY_KOLORY[nazwy_faz.index(f) % 2])
        ax.plot(x, y, lw=0.8, color=KOLOR_URZ[nazwa])
        widac = (x >= xmin) & (x <= xmax) & ~np.isnan(y)
        if widac.any():
            lo, hi = y[widac].min(), y[widac].max()
            pad = max(1.0, 0.1 * (hi - lo))
            ax.set_ylim(lo - pad, hi + pad)
        ax.set_ylabel("{}\n{}\nr={:.1f}".format(nazwa, " ".join(kl), r), fontsize=8,
                      rotation=0, ha="right", va="center")
        ax.grid(alpha=0.3)
        ax.tick_params(labelsize=7)

    ost = None
    for z in zd:
        if z["etap"] != ost:
            xe = (z["t0"] - t0) / 60
            if xmin <= xe <= xmax:
                axes[0].text(xe, 1.03, z["etap"], transform=axes[0].get_xaxis_transform(),
                             fontsize=6, rotation=45, ha="left", va="bottom")
            ost = z["etap"]

    axes[-1].set_xlim(xmin, xmax)
    axes[-1].set_xlabel("time from protocol start [min]")
    opis = "C/N0 after subtracting the rest trend (median {} s) [dB]".format(a.okno) if a.detrend \
        else "C/N0 [dB-Hz]"
    if fazy:
        opis += "; top ticks = rhythm phases: " + ", ".join(
            "{} ({})".format(f, "czarna" if i % 2 == 0 else "czerwona")
            for i, f in enumerate(nazwy_faz))
    fig.suptitle("{} - {}".format(os.path.basename(os.path.normpath(k)), opis), fontsize=10)
    if stany:
        fig.legend(handles=[Patch(color=kolory[s], alpha=0.35, label=s) for s in stany],
                   loc="lower center", ncol=min(len(stany), 8), fontsize=8, frameon=False)
    fig.tight_layout(rect=[0, 0.035, 1, 0.95])

    suf = ("_det" if a.detrend else "")
    if a.od is not None or a.do is not None:
        suf += "_{:g}-{:g}".format(xmin, xmax)
    plik = os.path.join(paths.sesja(k), "zebra{}.png".format(suf))
    fig.savefig(plik, dpi=110)
    plt.close(fig)
    print("\nplot: " + plik)


if __name__ == "__main__":
    main()
