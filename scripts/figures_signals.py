import argparse
import importlib.util
import os
import sys
import traceback

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, Normalize, LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import thesis_style as ts

ROOT = paths.inz_root()
W = ts.TEXTWIDTH_CM
C_LC, C_PX, C_F1 = ts.BLUE, ts.VERMILLION, ts.GREY
DEVNAME = {"LC29H": "LC29H", "Pixel": "Pixel 8 Pro"}
DEVCOL = {"LC29H": C_LC, "Pixel": C_PX}
MIN1 = r"min$^{-1}$"
CLS_COL = [ts.GREEN, ts.PURPLE, ts.ORANGE]
GCLASS = {"MACHNIJ_LEWA": "Wave L", "MACHNIJ_PRAWA": "Wave R", "PODNIES_REKE": "Arm up",
          "PODNIES_NOGE": "Knee up", "KUCNIJ": "Squat", "WSTAN": "Stand up", "OBROT_W_LEWO": "Turn L",
          "OBROT_W_PRAWO": "Turn R", "IDZ": "Walk"}
GTASK = {"g1": ["MACHNIJ_LEWA", "MACHNIJ_PRAWA"], "g2": ["PODNIES_REKE", "PODNIES_NOGE"],
         "g3": ["KUCNIJ", "WSTAN"], "g4": ["OBROT_W_LEWO", "OBROT_W_PRAWO", "IDZ"]}
GTASK_NAME = {"g1": "wave left / wave right", "g2": "arm up / knee up", "g3": "squat / stand up",
              "g4": "turn left / turn right / walk"}
DAYNAME = {"2410": "Outdoor", "1710": "Indoor"}
STAGE_B = {"oddech8": f"Breathing 7.5 {MIN1}", "obecnosc": "Presence, no rhythm", "oddech10": f"Breathing 6 {MIN1}"}
SES_B = {"ogrod": "outdoor 24.10", "pokoj": "indoor 01.11"}


_tw = plt.get_cmap("twilight")(np.linspace(0, 1, 256))
_tw[:, :3] *= 0.72
CM_AZ = ListedColormap(_tw, name="twilight_dark")
CM_DIV = LinearSegmentedColormap.from_list("puor", ["#7B3294", "#C2A5CF", "#F7F7F7", "#E6A04B", "#B35806"])
CM_SEQ = plt.get_cmap("Greys")

FIGS = []


def figure(group, name, caption, sources):
    def deco(fn):
        FIGS.append(dict(group=group, name=name, fn=fn, caption=caption, sources=sources))
        return fn
    return deco


_MODS = {}


def _load(key, folder, fname):
    if key in _MODS:
        return _MODS[key]
    d = os.path.join(ROOT, folder)
    sys.path.insert(0, d)
    for m in ("dane", "wspolne_0811", "msm7"):
        sys.modules.pop(m, None)
    try:
        spec = importlib.util.spec_from_file_location(key, os.path.join(d, fname))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(d)
        for m in ("dane",):
            sys.modules.pop(m, None)
    _MODS[key] = mod
    return mod


def gesty():
    return _load("fs_gesty_csi", "gesty_podnosne", "gestures_csi.py")


def zliczanie():
    return _load("fs_dane_zliczanie", "zliczanie_podnosne", "dane.py")


def czestosc():
    return _load("fs_czestosc_faza", "czestosc_faza", "breathing_rate_phase.py")


def oddech():
    if "fs_oddech" in _MODS:
        return _MODS["fs_oddech"]
    D = _load("fs_dane_oddech", "oddech_podnosne", "dane.py")
    path = os.path.join(paths.CODE, "breathing_csi.py")
    src = open(path, encoding="utf-8").read()
    cut = src.index("WYN, MAC, REL, OKN, GEO = {}")
    src = src[:cut].replace("import dane as D", "")
    ns = {"__file__": path, "__name__": "fs_oddech", "D": D}
    exec(compile(src, path, "exec"), ns)
    ns["D"] = D
    _MODS["fs_oddech"] = ns
    return ns


def az_colors(az):
    return CM_AZ(Normalize(0, 360)(np.nan_to_num(np.asarray(az, float), nan=0.0)))


def az_colorbar(fig, axs, label="Azimuth of the satellite (°)"):
    sm = plt.cm.ScalarMappable(cmap=CM_AZ, norm=Normalize(0, 360))
    cb = fig.colorbar(sm, ax=axs, orientation="horizontal", location="bottom", fraction=0.025, aspect=60,
                      shrink=0.8, pad=0.015, ticks=range(0, 361, 45))
    cb.set_label(label)
    cb.ax.tick_params(direction="out", top=False, length=2)
    cb.outline.set_linewidth(0.5)
    return cb


def ptitle(ax, k, text):
    ax.set_title(f"({'abcdefghij'[k]}) {text}", loc="left")


def legend_top(fig, handles, ncol=None):
    fig.legend(handles=handles, loc="outside upper center", ncol=ncol or len(handles))


def sat_of(k):
    return k.rsplit(" ", 1)[0]


def _gest_trace(g):
    GC = gesty()
    ts.apply()
    rows = [("2410", "LC29H"), ("2410", "Pixel"), ("1710", "LC29H"), ("1710", "Pixel")]
    cls = GTASK[g]
    fig, axs = plt.subplots(4, 1, figsize=ts.size(W, 17.5), sharex=True)
    for k, (ax, (day, dev)) in enumerate(zip(axs, rows)):
        R = GC.przygotuj(f"{day}_{g}", dev)
        ir, y, rnd = R["i_rep"], R["y"], R["rnd"]
        m = ir[rnd == "r2"]
        if len(m) == 0:
            m = ir
        st = max(m, key=lambda a: np.sum((m >= a) & (m < a + 60))) - 5
        st = int(np.clip(st, 0, len(R["T"]) - 61))
        with np.errstate(divide="ignore", invalid="ignore"):
            C = 20 * np.log10(R["A"][st:st + 60])
        col = az_colors(R["az"].reindex(R["sig"]).values)
        tt = np.arange(60)
        for i, k_ in zip(ir, y):
            if st <= i < st + 60 and k_ in cls:
                c = CLS_COL[cls.index(k_)]
                ax.axvspan(i - st + 1, i - st + GC.L, color=c, alpha=0.22, lw=0)
                ax.axvline(i - st, color=c, lw=0.8)
        for j in range(C.shape[1]):
            ax.plot(tt, C[:, j], color=col[j], lw=0.6)
        ax.set_xlim(0, 59)
        ax.set_ylabel(r"$C/N_0$ (dB-Hz)")
        ptitle(ax, k, f"{DAYNAME[day]}, {DEVNAME[dev]} ({len(R['sig'])} signals)")
    axs[-1].set_xlabel("Time (s)")
    legend_top(fig, [Patch(facecolor=CLS_COL[i], alpha=0.35, edgecolor="none",
                           label=f"{GCLASS[c]} (cue + window +1...+5 s)") for i, c in enumerate(cls)])
    az_colorbar(fig, list(axs))
    return fig


def _gest_caption(g):
    return (f"Gestures {g} ({GTASK_NAME[g]}): $C/N_0$ of every tracked signal (one line = one satellite on one "
            "band, the GNSS counterpart of a WiFi subcarrier; colour = azimuth of the satellite) during 60 s of "
            "the second round; vertical line = audio cue, shaded = gesture window (+1 to +5 s) used by the "
            "methods. Signals present at least 90% of the session. (a)(b) outdoor 24.10 (random class order), "
            "(c)(d) indoor 17.10 (classes recorded in blocks)."
            + (" Pixel 8 Pro indoors in g1 / g2 tracked only 4-9 signals after 17:24 UTC." if g in ("g1", "g2") else ""))


for _g in GTASK:
    figure("gestures", f"sc_gestures_{_g}", _gest_caption(_g),
           ["gesty_podnosne/gestures_csi.py: przygotuj() (cache gesty_podnosne/cache/*.pkl)",
            f"1710/malina/*-{_g}/fazy.csv, 2410/malina/*-{_g}/fazy.csv"])((lambda gg: lambda: _gest_trace(gg))(_g))


def _count_trace(ses):
    DZ = zliczanie()
    ts.apply()
    z = DZ.zdarzenia(ses).reset_index(drop=True)
    ev = z[z.stan.isin(["N1", "N2", "N3"])]
    t_a, t_b = int(ev.t0.min()) - 90, int(ev.t1.max()) + 90
    fig, axs = plt.subplots(2, 1, figsize=ts.size(W, 11.5), sharex=True)
    ns = sorted(ev.stan.unique())
    for k, (ax, dev) in enumerate(zip(axs, ("LC29H", "Pixel"))):
        cn, geo = DZ.urzadzenie(ses, dev)
        cn = cn.reindex(np.arange(t_a, t_b + 1))
        sig = [c for c in cn.columns if cn[c].notna().mean() >= 0.9]
        az = pd.Series({s: geo.az.get(sat_of(s), np.nan) for s in sig}).sort_values(kind="stable")
        sig = list(az.index)
        col = az_colors(az.values)
        tm = (cn.index.values - t_a) / 60.0
        for r in ev.itertuples():
            c = CLS_COL[ns.index(r.stan)]
            ax.axvspan((r.t0 - t_a) / 60, (r.t1 - t_a) / 60, color=c, alpha=0.22, lw=0)
        for j, s in enumerate(sig):
            ax.plot(tm, cn[s].values, color=col[j], lw=0.5)
        ax.set_xlim(0, (t_b - t_a) / 60)
        ax.set_ylabel(r"$C/N_0$ (dB-Hz)")
        ptitle(ax, k, f"{DEVNAME[dev]} ({len(sig)} signals)")
    axs[-1].set_xlabel("Time (min)")
    lab = {"N1": "1 person", "N2": "2 persons", "N3": "3 persons"}
    legend_top(fig, [Patch(facecolor=CLS_COL[i], alpha=0.35, edgecolor="none", label=lab[n]) for i, n in enumerate(ns)]
               + [Patch(facecolor="white", edgecolor=ts.BLACK, lw=0.5, label="Nobody in front of the antennas")])
    az_colorbar(fig, list(axs))
    return fig


figure("counting", "sc_counting_b",
       "People counting, protocol b indoors (17.10, 1 / 2 / 3 persons in blocks, events of 30 s separated by "
       "30 s with nobody in front of the antennas): $C/N_0$ of every tracked signal (one line = one satellite on "
       "one band = one \"subcarrier\"; colour = azimuth). (a) LC29H, (b) Pixel 8 Pro. Signals present at least "
       "90% of the plotted time.",
       ["zliczanie_podnosne/dane.py: urzadzenie(), zdarzenia() (cache zliczanie_podnosne/cache)",
        "1710/malina/20261017_161840_sw-b/zdarzenia.csv"])(lambda: _count_trace("b"))
figure("counting", "sc_counting_b2",
       "People counting, protocol b2 outdoors (24.10, 1 or 2 persons in random order, 1.0 m from the antennas): "
       "$C/N_0$ of every tracked signal (one line = one satellite on one band = one \"subcarrier\"; colour = "
       "azimuth). (a) LC29H, (b) Pixel 8 Pro. Signals present at least 90% of the plotted time.",
       ["zliczanie_podnosne/dane.py: urzadzenie(), zdarzenia() (cache zliczanie_podnosne/cache)",
        "2410/malina/20261024_163657_og-b2/zdarzenia.csv"])(lambda: _count_trace("b2"))


_BR = {}


def _breath_data(ses):
    if ses in _BR:
        return _BR[ses]
    O = oddech()
    D = O["D"]
    okn = O["okna"](ses)
    out = {}
    for dev in ("LC29H", "Pixel"):
        cn, geo = D.urzadzenie(ses, dev)
        rel = O["modulacja"](cn)
        st = {}
        for etap in ("oddech8", "obecnosc", "oddech10"):
            ok = okn[etap]
            okres = ok["okres"] or 8
            df, (t, X, f, P, floor) = O["test_podnosnych"](rel, ok, okres)
            st[etap] = (t, X, f, P, floor, df, ok)
        out[dev] = dict(geo=geo, st=st)
    _BR[ses] = out
    return out


def pasmowy(X, lo=0.05, hi=0.30):
    F = np.fft.rfft(X, axis=0)
    f = np.fft.rfftfreq(X.shape[0], 1.0)
    F[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(F, X.shape[0], axis=0)


def _order(geo, names):
    return sorted(names, key=lambda k: (geo.az.get(sat_of(k), 999), k))


def _az_ticks(ax, geo, cols, n=6):
    idx = np.linspace(0, len(cols) - 1, n).round().astype(int)
    ax.set_yticks(idx)
    az = [geo.az.get(sat_of(cols[i]), np.nan) for i in idx]
    ax.set_yticklabels([f"{a:.0f}°" if np.isfinite(a) else "n/a" for a in az])


def _breath_time(ses):
    B = _breath_data(ses)
    ts.apply()
    WYC = 120
    fig, axs = plt.subplots(2, 3, figsize=ts.size(W, 12.0), sharex=True)
    im = None
    for i, dev in enumerate(("LC29H", "Pixel")):
        geo = B[dev]["geo"]
        cols = _order(geo, set().union(*[set(B[dev]["st"][e][5].index) for e in STAGE_B]))
        for j, etap in enumerate(STAGE_B):
            t, X, f, P, floor, df, ok = B[dev]["st"][etap]
            Y = pasmowy(X)
            Y = Y / np.where(Y.std(0) > 0, Y.std(0), 1)
            c0 = len(t) // 2 - WYC // 2
            Z = pd.DataFrame(Y[c0:c0 + WYC], columns=df.index).reindex(columns=cols)
            ax = axs[i, j]
            im = ax.imshow(Z.T.values, aspect="auto", cmap=CM_DIV, vmin=-2.5, vmax=2.5, interpolation="nearest",
                           extent=[0, WYC, len(cols) - 0.5, -0.5])
            if ok["wdech"] is not None:
                for w in ok["wdech"]:
                    x = w - t[c0]
                    if 0 <= x <= WYC:
                        ax.axvline(x, color=ts.BLACK, lw=0.5)
            reac = [y for y, kk in enumerate(cols) if df.p_wl.get(kk, 1) <= 0.05]
            if reac:
                ax.plot([WYC + 2.5] * len(reac), reac, ls="none", marker="<", ms=2.2, color=ts.BLACK, clip_on=False)
            ax.set_xlim(0, WYC)
            ax.grid(False)
            ax.tick_params(axis="y", which="both", right=False)
            if j == 0:
                _az_ticks(ax, geo, cols)
                ax.set_ylabel(f"{DEVNAME[dev]}\nsignals by azimuth")
            else:
                ax.set_yticks([])
            if i == 1:
                ax.set_xlabel("Time (s)")
            ptitle(ax, 3 * i + j, STAGE_B[etap] if i == 0 else "")
    cb = fig.colorbar(im, ax=list(axs.ravel()), orientation="horizontal", location="bottom", fraction=0.035,
                      aspect=45, pad=0.02)
    cb.set_label("Relative amplitude, band-pass 0.05-0.30 Hz, normalised per signal (image only)")
    cb.ax.tick_params(direction="out", top=False, length=2)
    cb.outline.set_linewidth(0.5)
    legend_top(fig, [Line2D([], [], color=ts.BLACK, lw=0.6, label="Inhale cue"),
                     Line2D([], [], color=ts.BLACK, ls="none", marker="<", ms=3, label=r"Signal reacts ($p \leq 0.05$)")])
    return fig


def _breath_spectrum(ses):
    B = _breath_data(ses)
    ts.apply()
    fig, axs = plt.subplots(2, 3, figsize=ts.size(W, 12.0), sharex=True)
    im = None
    for i, dev in enumerate(("LC29H", "Pixel")):
        geo = B[dev]["geo"]
        cols = _order(geo, set().union(*[set(B[dev]["st"][e][5].index) for e in STAGE_B]))
        for j, etap in enumerate(STAGE_B):
            t, X, f, P, floor, df, ok = B[dev]["st"][etap]
            m = (f >= 0.05) & (f <= 0.30)
            with np.errstate(divide="ignore", invalid="ignore"):
                Pd = pd.DataFrame(10 * np.log10(P[m] / floor), index=f[m], columns=df.index).reindex(columns=cols)
            ax = axs[i, j]
            im = ax.imshow(Pd.T.values, aspect="auto", cmap=CM_SEQ, vmin=3, vmax=15, interpolation="nearest",
                           extent=[f[m][0] * 60, f[m][-1] * 60, len(cols) - 0.5, -0.5])
            for fr, c in ((7.5, ts.GREEN), (6.0, ts.PURPLE)):
                ax.axvline(fr, color=c, lw=0.9, ls="--")
            ax.grid(False)
            ax.tick_params(axis="y", which="both", right=False)
            if j == 0:
                _az_ticks(ax, geo, cols)
                ax.set_ylabel(f"{DEVNAME[dev]}\nsignals by azimuth")
            else:
                ax.set_yticks([])
            if i == 1:
                ax.set_xlabel(f"Frequency ({MIN1})")
            ptitle(ax, 3 * i + j, STAGE_B[etap] if i == 0 else "")
    cb = fig.colorbar(im, ax=list(axs.ravel()), orientation="horizontal", location="bottom", fraction=0.035,
                      aspect=45, pad=0.02, extend="both")
    cb.set_label("Power above the median of the signal's spectrum (dB)")
    cb.ax.tick_params(direction="out", top=False, length=2)
    cb.outline.set_linewidth(0.5)
    legend_top(fig, [Line2D([], [], color=ts.GREEN, ls="--", lw=0.9, label=f"7.5 {MIN1} (4 s in / 4 s out)"),
                     Line2D([], [], color=ts.PURPLE, ls="--", lw=0.9, label=f"6 {MIN1} (5 s in / 5 s out)")])
    return fig


for _s in ("ogrod", "pokoj"):
    figure("breathing", f"sb_time_{_s}",
           f"Breathing, seated 0.5 m from the antennas ({SES_B[_s]}), \"satellite x band = subcarrier\" image: "
           "relative amplitude of every signal (rows, sorted by azimuth of the satellite) during 120 s from the "
           "middle of the stage; band-pass 0.05-0.30 Hz and per-row normalisation are applied to the image only. "
           f"Breathing is visible as vertical stripes repeating with the inhale cues (every 8 s at 7.5 {MIN1}, "
           f"every 10 s at 6 {MIN1}); the presence stage (person seated, no paced rhythm) is the control. "
           "Arrows: signals whose spectrum peaks at the paced rate (own control frequencies, p ≤ 0.05). "
           "(a)-(c) LC29H, (d)-(f) Pixel 8 Pro.",
           ["oddech_podnosne/breathing_csi.py: modulacja, okna, macierz, test_podnosnych, pasmowy (as C1)",
            "oddech_podnosne/cache/*.pkl"])((lambda ss: lambda: _breath_time(ss))(_s))
    figure("breathing", f"sb_spectrum_{_s}",
           f"Breathing, seated 0.5 m from the antennas ({SES_B[_s]}): spectrum of the relative amplitude of every "
           "signal (rows, sorted by azimuth), whole stage (400 s), in dB above the median of the signal's own "
           f"spectrum. Breathing appears as a vertical band at the paced rate (dashed: 7.5 and 6 {MIN1}); the "
           "presence stage is the control. (a)-(c) LC29H, (d)-(f) Pixel 8 Pro.",
           ["oddech_podnosne/breathing_csi.py: test_podnosnych (P, floor; as C2)",
            "oddech_podnosne/cache/*.pkl"])((lambda ss: lambda: _breath_spectrum(ss))(_s))


@figure("breathing", "sb_rate_spectrum",
        "Blind breathing-rate estimation, seated 0.5 m from the antennas: whitened spectrum averaged over all "
        "signals (divided by its median; the highest peak in the shaded band 4.8-27 min$^{-1}$ is the estimate), "
        "from the amplitude A and from the carrier phase F1 (FineSat phase change). Dashed: paced rate. "
        "Indoors no usable phase. Whole stages (400 s).",
        ["czestosc_faza/breathing_rate_phase.py: wielkosci, cykle, estymuj (cache czestosc_faza/cache)"])
def sb_rate_spectrum():
    CF = czestosc()
    ts.apply()
    rows = [("ogrod", "LC29H"), ("ogrod", "Pixel"), ("pokoj", "LC29H"), ("pokoj", "Pixel")]
    fig, axs = plt.subplots(4, 2, figsize=ts.size(W, 16.0), sharex=True)
    k = 0
    for i, (ses, dev) in enumerate(rows):
        idx, M = CF.wielkosci(ses, dev)
        fz = CF.W.fazy(ses)
        for j, etap in enumerate(("oddech8", "oddech10")):
            ax = axs[i, j]
            ta, tb, f0 = CF.cykle(fz, etap, None)
            for w, col, lw in (("A", DEVCOL[dev], 1.0), ("F1", C_F1, 0.9)):
                r = CF.estymuj(M[w], idx, ta, tb)
                if r is None:
                    continue
                m = (r["f"] >= 0.03) & (r["f"] <= 0.5)
                ax.plot(60 * r["f"][m], r["laczne"][m] / np.nanmedian(r["laczne"][m]), color=col, lw=lw)
            ax.axvspan(60 * CF.PASMO[0], 60 * CF.PASMO[1], color=ts.LIGHTGREY, alpha=0.25, lw=0)
            ax.axvline(60 * f0, color=ts.BLACK, ls="--", lw=0.8)
            ax.set_xlim(1.8, 30)
            ax.set_ylim(bottom=0)
            ptitle(ax, k, f"{'Outdoor' if ses == 'ogrod' else 'Indoor'}, {DEVNAME[dev]}, "
                          f"{60 * f0:.1f} {MIN1}".replace(".0 ", " "))
            k += 1
            if j == 0:
                ax.set_ylabel("Spectrum / median")
            if i == len(rows) - 1:
                ax.set_xlabel(f"Frequency ({MIN1})")
    h = [((Line2D([], [], color=C_LC), Line2D([], [], color=C_PX)), "Amplitude A (LC29H / Pixel)"),
         Line2D([], [], color=C_F1, label="Phase F1"),
         Line2D([], [], color=ts.BLACK, ls="--", lw=0.8, label="Paced rate"),
         Patch(facecolor=ts.LIGHTGREY, alpha=0.5, edgecolor="none", label="Search band")]
    from matplotlib.legend_handler import HandlerTuple
    hs = [x[0] if isinstance(x, tuple) else x for x in h]
    ls = [x[1] if isinstance(x, tuple) else x.get_label() for x in h]
    fig.legend(hs, ls, loc="outside lower center", ncol=4, handler_map={tuple: HandlerTuple(ndivide=None, pad=0.0)})
    return fig


SHADOW_AZ, SHADOW_EL, SIDE = 30.0, 35.0, 90.0
AXIS = {"pokoj 17.10": 225.0, "ogrod 24.10": 240.0}


@figure("gestures", "sk_reacting_g3",
        "Sky plots for squat / stand up (g3): all signals in the sky (grey), signals tested (present in at least "
        "the required share of repetitions; dark grey) and signals reacting to the gesture (energy in the "
        "gesture window greater than before it, Wilcoxon + Benjamini-Hochberg q ≤ 0.05; coloured). One marker = "
        "one satellite (reacting if any of its bands reacts). Solid line: axis of the person (indoor 225°, "
        "assumed; outdoor 240°); light sector: the person's side (|Δaz| < 90°); darker sector: \"shadow\" "
        "(|Δaz| ≤ 30°, elevation < 35°). Centre = zenith, rings every 30° of elevation. (a)(b) indoor 17.10, "
        "(c)(d) outdoor 24.10. Compare GPSense, Fig. 11.",
        ["dodatki_gesty/wyniki_kierunki/sygnaly.csv (sesja g3; kierunki_reagujacych.py)"])
def sk_reacting_g3():
    ts.apply()
    s = pd.read_csv(os.path.join(paths.results(), "dodatki_gesty", "wyniki_kierunki", "sygnaly.csv"))
    s = s[s.sesja == "g3"].copy()
    s["sat"] = s.syg.map(sat_of)
    fig, axs = plt.subplots(2, 2, figsize=ts.size(W, 15.0), subplot_kw=dict(projection="polar"))
    k = 0
    for i, day in enumerate(("pokoj 17.10", "ogrod 24.10")):
        for j, dev in enumerate(("LC29H", "Pixel")):
            ax = axs[i, j]
            q = s[(s.dzien == day) & (s.urz == dev)]
            g = q.groupby("sat").agg(az=("az", "median"), el=("el", "median"), test=("testowany", "max"),
                                     reag=("reag", "max")).dropna(subset=["az", "el"])
            os_ = AXIS[day]
            ax.set_theta_zero_location("N")
            ax.set_theta_direction(-1)
            th = np.radians(np.linspace(os_ - SIDE, os_ + SIDE, 60))
            ax.fill_between(th, 0, 90, color=ts.YELLOW, alpha=0.12, lw=0)
            th2 = np.radians(np.linspace(os_ - SHADOW_AZ, os_ + SHADOW_AZ, 30))
            ax.fill_between(th2, 90 - SHADOW_EL, 90, color=ts.YELLOW, alpha=0.40, lw=0)
            ax.plot([np.radians(os_)] * 2, [0, 90], color=ts.BLACK, lw=1.0)
            r = 90 - g.el.clip(0, 90)
            th = np.radians(g.az)
            a = ~g.test.astype(bool)
            b = g.test.astype(bool) & ~g.reag.astype(bool)
            c = g.reag.astype(bool)
            ax.scatter(th[a], r[a], s=6, color=ts.LIGHTGREY, lw=0, zorder=3)
            ax.scatter(th[b], r[b], s=9, color=ts.GREY, lw=0, zorder=3)
            ax.scatter(th[c], r[c], s=20, color=DEVCOL[dev], edgecolor=ts.BLACK, lw=0.5, zorder=4)
            ax.set_ylim(0, 90)
            ax.set_yticks([30, 60, 90])
            ax.set_yticklabels(["60°", "30°", ""], fontsize=ts.FONT_PT - 2.5, color=ts.GREY)
            ax.set_rlabel_position(100)
            ax.set_xticks(np.radians(range(0, 360, 45)))
            ax.set_xticklabels(["N", "45°", "E", "135°", "S", "225°", "W", "315°"])
            ax.tick_params(axis="x", pad=-2)
            ax.grid(True, lw=0.4, ls=":", color="#B0B0B0")
            nr = int(q[q.reag.astype(bool)].shape[0])
            nt = int(q[q.testowany.astype(bool)].shape[0])
            ax.set_title(f"({'abcd'[k]}) {'Indoor' if day.startswith('pokoj') else 'Outdoor'}, {DEVNAME[dev]}: "
                         f"{nr} / {nt} signals react", loc="left", pad=10)
            k += 1
    h = [Line2D([], [], ls="none", marker="o", ms=3, color=ts.LIGHTGREY, label="Present"),
         Line2D([], [], ls="none", marker="o", ms=3.5, color=ts.GREY, label="Tested"),
         ((Line2D([], [], ls="none", marker="o", ms=4.5, mfc=C_LC, mec=ts.BLACK, mew=0.5),
           Line2D([], [], ls="none", marker="o", ms=4.5, mfc=C_PX, mec=ts.BLACK, mew=0.5)), "Reacting"),
         Line2D([], [], color=ts.BLACK, lw=1.0, label="Person's axis"),
         Patch(facecolor=ts.YELLOW, alpha=0.25, edgecolor="none", label="Person's side"),
         Patch(facecolor=ts.YELLOW, alpha=0.6, edgecolor="none", label="Shadow")]
    from matplotlib.legend_handler import HandlerTuple
    hs = [x[0] if isinstance(x, tuple) else x for x in h]
    ls = [x[1] if isinstance(x, tuple) else x.get_label() for x in h]
    fig.legend(hs, ls, loc="outside lower center", ncol=3, handler_map={tuple: HandlerTuple(ndivide=None, pad=0.0)})
    return fig


DESC = "Thesis figures that show the signals themselves."

def main():
    global ROOT
    ap = argparse.ArgumentParser(description=DESC)
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--out", default=os.path.join(paths.wyniki("rysunki_pracy"), "figures"))
    ap.add_argument("--only", nargs="*", default=None, help="groups or figure names")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--format", choices=("pdf", "png", "both"), default="both")
    ap.add_argument("--dpi", type=int, default=300)
    a = ap.parse_args()
    ROOT = a.root
    os.environ["INZ_ROOT"] = ROOT.replace("\\", "/")
    sel = [f for f in FIGS if not a.only or f["group"] in a.only or f["name"] in a.only]
    if a.list:
        for f in sel:
            print(f"{f['group']:10s} {f['name']:24s} <- " + "; ".join(f["sources"]))
        return
    fmts = ("pdf", "png") if a.format == "both" else (a.format,)
    ok = 0
    for f in sel:
        print(f"[{f['group']}] {f['name']}", flush=True)
        try:
            fig = f["fn"]()
            ts.save(fig, os.path.join(a.out, f["group"], f["name"]), formats=fmts, dpi=a.dpi)
            ok += 1
        except Exception:
            print("ERROR", f["name"])
            traceback.print_exc()
            plt.close("all")
    cap = os.path.join(a.out, "captions_signals.md")
    with open(cap, "w", encoding="utf-8") as fh:
        fh.write("# Captions (drafts) - figures_signals.py\n\n")
        for f in FIGS:
            fh.write(f"## {f['group']}/{f['name']}\n\n{f['caption']}\n\nSources: " + "; ".join(f["sources"]) + "\n\n")
    print(f"\nDone: {ok} figures in {a.out}")


if __name__ == "__main__":
    main()
