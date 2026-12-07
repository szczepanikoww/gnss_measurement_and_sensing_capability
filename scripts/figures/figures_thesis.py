import argparse
import os
import re
import sys
import traceback

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.legend_handler import HandlerTuple
from matplotlib.ticker import FuncFormatter, LogLocator

TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import thesis_style as ts

ROOT = paths.inz_root()
P = lambda *a: paths.stary(*a)


C_LC, C_LC2, C_PX, C_PX2 = ts.BLUE, ts.SKY, ts.VERMILLION, ts.ORANGE
C_PX3 = "#F4C49B"
C_F1, C_F2 = ts.GREY, ts.LIGHTGREY
DEVNAME = {"LC29H": "LC29H", "Pixel": "Pixel 8 Pro"}
DEVCOL = {"LC29H": C_LC, "Pixel": C_PX}
DEVCOL2 = {"LC29H": C_LC2, "Pixel": C_PX2}
MIN1 = r"min$^{-1}$"
W = ts.TEXTWIDTH_CM

TASK = {"g1 machniecie L / machniecie P": "Wave\nL / R", "g2 reka w gore / kolano w gore": "Arm /\nknee",
        "g3 przysiad / wstawanie": "Squat /\nstand", "g4 obrot / chodzenie": "Turn /\nwalk",
        "4 klas (g3+g4)": "4\nclasses", "8 klas": "8\nclasses"}
TASK_ORDER = list(TASK)
DAY = {"pokoj 17.10": "Indoor (classes recorded in blocks)", "ogrod 24.10": "Outdoor (random class order)"}
STAGE = {"negatyw": "Person\naside", "odl10": "Person\n1.0 m", "odl15": "Person\n1.5 m",
         "czas10": "Occlusion\n10 s", "czas5": "Occlusion\n5 s", "czas3": "Occlusion\n3 s",
         "czas1": "Occlusion\n1 s"}
STAGES = list(STAGE)
GCLASS = {"MACHNIJ_LEWA": "Wave L", "MACHNIJ_PRAWA": "Wave R", "PODNIES_REKE": "Arm up",
          "PODNIES_NOGE": "Knee up", "KUCNIJ": "Squat", "WSTAN": "Stand up", "OBROT_W_LEWO": "Turn L",
          "OBROT_W_PRAWO": "Turn R", "IDZ": "Walk"}


FIGS = []


def figure(group, name, caption, sources, note=""):
    def deco(fn):
        FIGS.append(dict(group=group, name=name, fn=fn, caption=caption, sources=sources, note=note))
        return fn
    return deco


def smart(v):
    a = abs(v)
    if a >= 10 or a == 0:
        return f"{v:.0f}"
    if a >= 1:
        return f"{v:.1f}"
    return f"{v:.2g}"


def bars(ax, labels, series, colors, width=0.8, values=None, fmt="{:.0f}", vsize=None):
    n = len(series)
    x = np.arange(len(labels))
    w = width * ts.BAR_SCALE / n
    for i, (v, c) in enumerate(zip(series, colors)):
        xs = x + (i - (n - 1) / 2) * w
        v = np.asarray(v, float)
        ax.bar(xs, v, w * ts.BAR_FILL, facecolor=c, edgecolor="none")
        if values:
            fs = vsize or ts.FONT_PT - 2.5
            txt = [(xi, vi, fmt(vi) if callable(fmt) else fmt.format(vi)) for xi, vi in zip(xs, v) if np.isfinite(vi)]

            fw_in = ax.figure.get_figwidth() * ax.get_position().width
            slot_in = w * fw_in / (len(labels) + 0.2)
            rot = 90 if txt and max(len(t) for _, _, t in txt) * 0.55 * fs / 72 > slot_in else 0
            for xi, vi, t in txt:
                ax.text(xi, vi, (" " + t) if rot else t, ha="center", va="bottom", fontsize=fs, rotation=rot)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.tick_params(axis="x", which="both", top=False, bottom=False)
    ax.grid(axis="x", visible=False)
    ax.set_xlim(-0.6, len(labels) - 0.4)
    return x, w


def offsets(n, width=0.8):
    w = width * ts.BAR_SCALE / n
    return [(i - (n - 1) / 2) * w for i in range(n)]


def chance(ax, x, level, half=0.42, **kw):
    half = half * ts.BAR_SCALE + 0.04
    level = np.broadcast_to(np.asarray(level, float), np.shape(x))
    for xi, c in zip(x, level):
        ax.plot([xi - half, xi + half], [c, c], color=ts.BLACK, lw=0.9, ls="--", **kw)


def h_patch(color, label):
    return Patch(facecolor=color, edgecolor="none", label=label)


def h_line(label, ls="--", color=ts.BLACK, lw=0.9):
    return Line2D([], [], color=color, ls=ls, lw=lw, label=label)


def h_mark(label, marker="x", color=ts.BLACK, ms=4.5):
    return Line2D([], [], color=color, ls="none", marker=marker, ms=ms, mew=0.9, label=label)


def legend_below(fig, handles, ncol=None):
    hs, ls = [], []
    for h in handles:
        if isinstance(h, tuple):
            hs.append(h[0])
            ls.append(h[1])
        else:
            hs.append(h)
            ls.append(h.get_label())
    fig.legend(hs, ls, loc="outside lower center", ncol=ncol or len(hs),
               handler_map={tuple: HandlerTuple(ndivide=None, pad=0.0)})


def title(ax, k, text=""):
    ax.set_title(f"({'abcdefgh'[k]}) {text}".rstrip(), loc="left")


def pct_axis(ax, top=100):
    ax.set_ylim(0, top)
    ax.set_yticks(range(0, top + 1, 20))


def read(path, **kw):
    return pd.read_csv(path, **kw)


@figure("goal1", "c1_summary",
        "Horizontal accuracy of the LC29H (RTK, live VRS corrections) and of the Pixel 8 Pro (chipset fix): "
        "(a) median horizontal error H50 (log scale), (b) share of epochs with a horizontal error below 10 cm. "
        "Kraków sessions next to an apartment block, reference = ground truth; open sky = precision about "
        "the session median of RTK Fix.",
        ["LOG.md, entry 2026-10-13 (robust table, stat_robust.py) - numbers in the code"])
def c1_summary():
    d = {"Kraków,\nday 1": [(0.06, 65.6), (2.49, 15.9), (2.37, 0.2)],
         "Kraków,\nday 2": [(0.08, 56.2), (0.59, 25.2), (2.71, 0.2)],
         "Open\nsky": [(0.01, 100.0), (0.01, 96.8), (1.02, 0.0)]}
    names = ["LC29H RTK, Fix only", "LC29H RTK, all epochs", "Pixel 8 Pro, chipset fix"]
    cols = [C_LC, C_LC2, C_PX]
    lab = list(d)
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.2))
    for j, (ylab, fmt) in enumerate([("H50 (m)", "{:.2f}"), ("Error < 10 cm (% of epochs)", "{:.0f}")]):
        ser = [[d[k][i][j] for k in lab] for i in range(3)]
        bars(axs[j], lab, ser, cols, values=True, fmt=fmt)
        axs[j].set_ylabel(ylab)
        title(axs[j], j)
    axs[0].set_yscale("log")
    axs[0].set_ylim(5e-3, 10)
    axs[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    axs[0].axhline(0.1, color=ts.GREY, lw=0.6, ls="--", zorder=0)
    pct_axis(axs[1], 100)
    axs[1].set_ylim(0, 110)
    legend_below(fig, [h_patch(c, n) for c, n in zip(cols, names)])
    return fig


def _read_pos(f):
    w = []
    with open(f, errors="ignore") as h:
        for line in h:
            if line.startswith("%") or not line.strip():
                continue
            p = line.split()
            try:
                w.append((float(p[2]), float(p[3]), int(p[5])))
            except (ValueError, IndexError):
                pass
    return np.array(w)


def _err_h(a, lat0, lon0):
    R = 6378137.0
    dn = np.radians(a[:, 0] - lat0) * R
    de = np.radians(a[:, 1] - lon0) * R * np.cos(np.radians(lat0))
    return np.hypot(dn, de)


@figure("goal1", "c1_horizontal_error_cdf",
        "Cumulative distribution of the horizontal error. (a), (b) Kraków next to an apartment block, "
        "reference = ground truth (RTK Fix of 5-6 h sessions); (c) open sky, reference = median of RTK Fix "
        "of the session (precision). Share of RTK Fix epochs: 24%, 42% and 97% (printed by the script). "
        "Dashed line: 10 cm.",
        ["malina_0211/sesje/<session>/rtk_<day>.pos", "malina_0211/sesje/<session>/pixel/fw_<day>.pos"])
def c1_cdf():
    S = P("malina_0211", "sesje")
    sess = [("Kraków, day 1", "20261005_081233_krk-6h-vrs-pixel", "0510", (50.0803865, 19.9201733)),
            ("Kraków, day 2", "20261006_084129_krk-5h-vrs-pixel-2", "0610", (50.0803865, 19.9201733)),
            ("Open sky", "20261003_185554_rown-vrs-pixel-statyw", "0310", None)]
    st = {"all": dict(color=C_LC2), "fix": dict(color=C_LC), "px": dict(color=C_PX)}
    fig, axs = plt.subplots(1, 3, figsize=ts.size(W, 5.6), sharey=True)
    for k, (ax, (name, d, day, ref)) in enumerate(zip(axs, sess)):
        rtk = _read_pos(os.path.join(S, d, f"rtk_{day}.pos"))
        fw = _read_pos(os.path.join(S, d, "pixel", f"fw_{day}.pos"))
        fix = rtk[rtk[:, 2] == 1]
        if ref is None:
            ref = (np.median(fix[:, 0]), np.median(fix[:, 1]))
        for data, key in ((rtk, "all"), (fix, "fix"), (fw, "px")):
            e = np.sort(_err_h(data, *ref))
            ax.plot(np.maximum(e, 1e-3), np.arange(1, len(e) + 1) / len(e) * 100, **st[key])
        ax.axvline(0.1, color=ts.GREY, lw=0.6, ls="--", zorder=0)
        ax.set_xscale("log")
        ax.set_xlim(5e-3, 100)
        ax.set_ylim(0, 100)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.xaxis.set_minor_locator(LogLocator(subs=np.arange(2, 10)))
        ax.set_yticks(range(0, 101, 20))
        ax.set_xlabel("Horizontal error (m)")
        title(ax, k, name)
        print(f"    {name}: RTK Fix {100 * len(fix) / len(rtk):.0f}% of epochs (-> caption)")
    axs[0].set_ylabel("Cumulative probability (%)")
    legend_below(fig, [Line2D([], [], label="LC29H RTK, all epochs", **st["all"]),
                     Line2D([], [], label="LC29H RTK, Fix only", **st["fix"]),
                     Line2D([], [], label="Pixel 8 Pro, chipset fix", **st["px"])])
    return fig


@figure("goal1", "c1_rtk_vs_ppk",
        "Live RTK computed by the receiver versus post-processing (PPK) in RTKLIB. (a) LC29H: share of epochs "
        "with a horizontal error below 10 cm; (b) Pixel 8 Pro: median horizontal error H50 (log scale) of the "
        "chipset fix and of PPK with C/N0 masks of 35 and 40 dB-Hz.",
        ["LOG.md, entry 2026-10-13 - numbers in the code (open sky: LC29H 04.10, Pixel 03.10)"])
def c1_rtk_ppk():
    lab = ["Kraków,\nday 1", "Kraków,\nday 2", "Open\nsky"]
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.2))
    bars(axs[0], lab, [[15.9, 25.2, 28.2], [7.1, 0.0, 1.4]], [C_LC, C_LC2], values=True, fmt="{:.1f}")
    axs[0].set_ylabel("Epochs with error < 10 cm (%)")
    axs[0].set_ylim(0, 35)
    title(axs[0], 0, "LC29H")
    bars(axs[1], lab, [[2.37, 2.71, 1.02], [12.92, 46.37, 0.74], [4.87, 12.09, 1.42]], [C_PX, C_PX2, C_PX3],
         values=True, fmt="{:.1f}")
    axs[1].set_yscale("log")
    axs[1].set_ylim(0.3, 150)
    axs[1].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    axs[1].set_ylabel("H50 (m)")
    title(axs[1], 1, "Pixel 8 Pro")
    legend_below(fig, [h_patch(C_LC, "LC29H live RTK"), h_patch(C_LC2, "LC29H PPK (RTKLIB)"),
                     h_patch(C_PX, "Pixel chipset fix"), h_patch(C_PX2, r"Pixel PPK, C/N$_0$ mask 35"),
                     h_patch(C_PX3, r"Pixel PPK, C/N$_0$ mask 40")], ncol=3)
    return fig


PLACES = [("ref", "Outdoor"), ("pok_zamk", "Room,\n1.2 m"),
          ("glab", "Inner\nroom, 5 m"), ("piw", "Basement")]
C2 = ("wyniki", "cel2_wewnatrz", "cel2_spp")


@figure("goal2", "c2_attenuation",
        "Signal reception inside building 1: (a) median attenuation relative to the outdoor elevation curve, "
        "(b) mean number of tracked signals per epoch. Room: 1.2 m from the window; inner room: 5 m from the window.",
        ["wyniki/cel2_wewnatrz/cel2_spp/tlumienie.csv (row RAZEM)"])
def c2_attenuation():
    t = read(P(*C2, "tlumienie.csv"))
    t = t[t.sygnal == "RAZEM"].drop_duplicates(["odcinek", "urzadzenie"]).set_index(["odcinek", "urzadzenie"])
    lab = [m[1] for m in PLACES]
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.4))
    for j, (col, ylab) in enumerate([("tl_med", "Attenuation (dB)"), ("sv_ep", "Tracked signals per epoch")]):
        ser = [[t.loc[(m, u), col] for m, _ in PLACES] for u in ("lc29h", "pixel")]
        bars(axs[j], lab, ser, [C_LC, C_PX], values=True)
        axs[j].set_ylabel(ylab)
        title(axs[j], j)
    axs[0].set_ylim(0, 25)
    axs[1].set_ylim(0, 45)
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro")])
    return fig


@figure("goal2", "c2_position_spread",
        "Spread of the static position (CEP50, log scale) inside building 1: (a) position computed by the "
        "receiver (firmware), (b) single-point positioning from raw measurements in RTKLIB (elevation mask "
        "10 deg, no C/N0 mask). White numbers at the bottom of Pixel bars: share of seconds with a position, "
        "where below 95%. Room: 1.2 m from the window; inner room: 5 m from the window.",
        ["wyniki/cel2_wewnatrz/cel2_spp/firmware.csv", "wyniki/cel2_wewnatrz/cel2_spp/precyzja.csv"])
def c2_position():
    fw = read(P(*C2, "firmware.csv")).drop_duplicates(["odcinek", "urzadzenie"]).set_index(["odcinek", "urzadzenie"])
    pr = read(P(*C2, "precyzja.csv"))
    pr = pr[(pr.maska == 10) & (pr.cn0 == "bez")].drop_duplicates(["odcinek", "urzadzenie"]) \
        .set_index(["odcinek", "urzadzenie"])
    lab = [m[1] for m in PLACES]
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.6), sharey=True)
    for k, (ax, df, name) in enumerate(zip(axs, (fw, pr), ("Receiver (firmware)", "RTKLIB SPP"))):
        ser = [[df.loc[(m, u), "cep50"] for m, _ in PLACES] for u in ("lc29h", "pixel")]
        x, w = bars(ax, lab, ser, [C_LC, C_PX], values=True, fmt=smart)
        for xi, (m, _) in zip(x, PLACES):
            p = df.loc[(m, "pixel"), "proc"]
            if p < 95:
                ax.text(xi + w / 2, 0.008, f"{p:.0f}%", ha="center", va="bottom", fontsize=ts.FONT_PT - 2.5,
                        color="white")
        ax.set_yscale("log")
        ax.set_ylim(0.005, 3000)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        title(ax, k, name)
    axs[0].set_ylabel("CEP50 (m)")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro")])
    return fig


@figure("goal2", "c2_availability",
        "(a) Share of seconds with an RTKLIB SPP solution without and with a C/N0 mask (LC29H 40 dB-Hz, "
        "Pixel 35 dB-Hz); (b) Pixel 8 Pro indoors: tracked signals and signals with a valid measurement "
        "11 min and about 2.5 h after starting GnssLogger. Room: 1.2 m from the window; inner room: 5 m from the window.",
        ["wyniki/cel2_wewnatrz/cel2_spp/precyzja.csv", "Pixel warm-up 01.11: LOG.md, entry 2026-11-01 (no data file) - in the code"])
def c2_availability():
    pr = read(P(*C2, "precyzja.csv"))
    pr = pr[pr.maska == 10].drop_duplicates(["odcinek", "urzadzenie", "cn0"]).set_index(["odcinek", "urzadzenie", "cn0"])
    lab = [m[1] for m in PLACES]
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.6), gridspec_kw={"width_ratios": [3, 1.6]})
    ser = [[pr.loc[(m, u, c), "proc"] for m, _ in PLACES] for u in ("lc29h", "pixel") for c in ("bez", "snr")]
    bars(axs[0], lab, ser, [C_LC, C_LC2, C_PX, C_PX2], values=True)
    axs[0].set_ylim(0, 115)
    axs[0].set_yticks(range(0, 101, 20))
    axs[0].set_ylabel("Seconds with a position (%)")
    title(axs[0], 0)
    bars(axs[1], ["11 min", "2.5 h"], [[17, 49], [4, 17]], [C_PX, C_PX2], values=True)
    axs[1].set_ylabel("Pixel 8 Pro signals")
    axs[1].set_ylim(0, 62)
    title(axs[1], 1)
    legend_below(fig, [h_patch(C_LC, "LC29H, no mask"), h_patch(C_LC2, r"LC29H, C/N$_0$ mask"),
                     h_patch(C_PX, "Pixel: no mask (a) / tracked (b)"),
                     h_patch(C_PX2, r"Pixel: C/N$_0$ mask (a) / valid (b)")], ncol=2)
    return fig


@figure("presence", "p1_wifi_sensing",
        "Presence detection, method (1) WiFi sensing (every satellite signal treated as a subcarrier; score = "
        "share of signals below their own background threshold): AUC of event versus background. Session a, "
        "indoors. 'Person aside' is the negative control (expected AUC about 0.5).",
        ["uzupelnienia_0811/wyniki/obecnosc_csi/wyniki.csv (score S2)"])
def p1_wifi():
    d = read(P("uzupelnienia_0811", "wyniki", "obecnosc_csi", "wyniki.csv"))
    d = d[d.score == "S2"].set_index(["urz", "etap"])
    fig, ax = plt.subplots(figsize=ts.size(W, 6.0))
    ser = [[d.loc[(u, e), "AUC"] for e in STAGES] for u in ("LC29H", "Pixel")]
    x, _ = bars(ax, [STAGE[e] for e in STAGES], ser, [C_LC, C_PX], values=True, fmt="{:.2f}")
    ax.axhline(0.5, color=ts.BLACK, lw=0.9, ls="--")
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("AUC")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Chance (AUC 0.5)")])
    return fig


@figure("presence", "p2_gpsense",
        "Presence detection, method (2) GPSense reproduced 1:1 (template matching, one template): accuracy of "
        "the decision 'person / background' per protocol stage. Session a, indoors; chance 50%.",
        ["uzupelnienia_0811/wyniki/gpsense_obecnosc_zliczanie/wyniki.csv (wariant 'GPSense 1:1 (szablon nr 1)')"])
def p2_gpsense():
    d = read(P("uzupelnienia_0811", "wyniki", "gpsense_obecnosc_zliczanie", "wyniki.csv"))
    d = d[(d.sesja == "a") & d.wariant.str.startswith("GPSense 1:1")]
    d = d.assign(etap=d.zadanie.str.replace("obecnosc ", "", regex=False)).set_index(["urz", "etap"])
    fig, ax = plt.subplots(figsize=ts.size(W, 6.0))
    ser = [[d.loc[(u, e), "trafnosc"] * 100 for e in STAGES] for u in ("LC29H", "Pixel")]
    bars(ax, [STAGE[e] for e in STAGES], ser, [C_LC, C_PX], values=True)
    ax.axhline(50, color=ts.BLACK, lw=0.9, ls="--")
    pct_axis(ax)
    ax.set_ylabel("Accuracy (%)")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Chance level")])
    return fig


def _parse_v3(path):
    out, on = {}, False
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("Wariant wlasny"):
                on = True
                continue
            if on and line.startswith("Wariant "):
                break
            if not on or "|" not in line:
                continue
            parts = line.split("|")
            st = parts[0].split()
            if not st or st[0] not in STAGES + ["kontrola"]:
                continue
            for dev, blk in zip(("LC29H", "Pixel"), parts[1:3]):
                t = blk.split()
                k, n = t[2].split("/")
                out[(dev, st[0])] = (float(t[-1]), int(k), int(n))
    return out


@figure("presence", "p3_best_method",
        "Presence detection, method (3) best method (mean change of C/N0 of the 3 most reactive signals, "
        "threshold from the background at 5% false alarms; signals present at least 90% of the background): "
        "AUC of event versus background, numbers above the bars = detected / repetitions. Session a, indoors.",
        ["1710/malina/20261017_150004_sw-a/tabela_a_v3.txt (presence_tables.py v3.1, variant 'wlasny', M = 3)"])
def p3_best():
    v = _parse_v3(P("1710", "malina", "20261017_150004_sw-a", "tabela_a_v3.txt"))
    fig, ax = plt.subplots(figsize=ts.size(W, 6.0))
    ser = [[v[(u, e)][0] for e in STAGES] for u in ("LC29H", "Pixel")]
    x, _ = bars(ax, [STAGE[e] for e in STAGES], ser, [C_LC, C_PX])
    for off, u in zip(offsets(2), ("LC29H", "Pixel")):
        for xi, e in zip(x, STAGES):
            a, k, n = v[(u, e)]
            ax.text(xi + off, a, f"{k}/{n}", ha="center", va="bottom", fontsize=ts.FONT_PT - 2.5)
    ax.axhline(0.5, color=ts.BLACK, lw=0.9, ls="--")
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("AUC")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Chance (AUC 0.5)")])
    return fig


def _parse_podnosne(path):
    out, ses, dev = {}, None, None
    rx = re.compile(r"wszystkie\s+\(\s*\d+ cech\).*?probki 1 Hz: zdarzenie (\d+)% \(p ([\d.]+)\).*?"
                    r"KONTROLA[^:]*: (\d+)% \(p ([\d.]+)\) / (\d+)% \(p ([\d.]+)\)")
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = re.match(r"^(b2?): ", line)
            if m:
                ses = m.group(1)
            m = re.match(r"^--- (LC29H|Pixel):", line)
            if m:
                dev = m.group(1)
            m = rx.search(line)
            if m and ses and dev:
                out[(ses, dev)] = dict(acc=int(m.group(1)), p=float(m.group(2)),
                                       ctrl=int(m.group(5)), p_ctrl=float(m.group(6)))
    return out


def _counting_panels(get, chance_lv):
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.0), sharey=True)
    for k, (ax, (ses, name)) in enumerate(zip(axs, (("b", "Indoor, 1 / 2 / 3 persons (blocks)"),
                                                     ("b2", "Outdoor, 1 / 2 persons (random)")))):
        ser = [[get(ses, u)[0], get(ses, u)[1]] for u in ("LC29H", "Pixel")]
        x, _ = bars(ax, ["Number of\npersons", "Time control"], ser, [C_LC, C_PX], width=0.6, values=True)
        chance(ax, x, chance_lv[ses], half=0.36)
        pct_axis(ax)
        title(ax, k, name)
    axs[0].set_ylabel("Accuracy (%)")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Chance level")])
    return fig


@figure("counting", "n1_wifi_sensing",
        "People counting, method (1) WiFi sensing (vector of linear amplitudes of all signals, nearest "
        "centroid, leave-one-event-out, 1 Hz samples with voting). Time control: the same classifier on rest "
        "periods labelled with the block - should stay at chance.",
        ["zliczanie_podnosne/wyniki/raport.txt (set 'wszystkie', 'probki 1 Hz')"])
def n1_wifi():
    r = _parse_podnosne(P("zliczanie_podnosne", "wyniki", "raport.txt"))
    return _counting_panels(lambda s, u: (r[(s, u)]["acc"], r[(s, u)]["ctrl"]), {"b": 100 / 3, "b2": 50})


@figure("counting", "n2_gpsense",
        "People counting, method (2) GPSense reproduced 1:1 (one template). Time control: rest periods "
        "labelled by the preceding event.",
        ["uzupelnienia_0811/wyniki/gpsense_obecnosc_zliczanie/wyniki.csv (wariant 'GPSense 1:1 (szablon nr 1)')"])
def n2_gpsense():
    d = read(P("uzupelnienia_0811", "wyniki", "gpsense_obecnosc_zliczanie", "wyniki.csv"))
    d = d[d.wariant.str.startswith("GPSense 1:1") & d.sesja.isin(["b", "b2"])]

    def get(s, u):
        q = d[(d.sesja == s) & (d.urz == u)]
        a = q[q.zadanie == "liczba osob"].trafnosc.iloc[0] * 100
        c = q[q.zadanie.str.startswith("KONTROLA")].trafnosc.iloc[0] * 100
        return a, c
    return _counting_panels(get, {"b": 100 / 3, "b2": 50})


@figure("counting", "n3_best_method",
        "People counting, method (3) best method (mean change of C/N0 of 3 signals): (a) presence of N "
        "persons versus background (AUC); (b) classification of the number of persons (nearest centroid, "
        "leave-one-out). Indoor classification is confounded with recording time (blocks).",
        ["LOG.md, entry 2026-10-23 (counting_mean_signals_room.py, b)",
         "LOG.md, entry 2026-10-24 (counting_all_signals_garden.py, b2) - numbers in the code"],
        note="counting_mean_signals_room.py / counting_all_signals_garden.py write their results only to the console - numbers copied from LOG.md.")
def n3_best():
    auc = {"LC29H": [0.93, 0.78, 0.72, 0.63, 0.71], "Pixel": [0.86, 0.93, 0.96, 0.69, 0.60]}
    lab = ["Indoor\n1 person", "Indoor\n2 persons", "Indoor\n3 persons", "Outdoor\n1 person", "Outdoor\n2 persons"]
    acc = {"LC29H": [67, 70], "Pixel": [40, 60]}
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.2), gridspec_kw={"width_ratios": [5, 2.4]})
    bars(axs[0], lab, [auc["LC29H"], auc["Pixel"]], [C_LC, C_PX], values=True, fmt="{:.2f}")
    axs[0].axhline(0.5, color=ts.BLACK, lw=0.9, ls="--")
    axs[0].set_ylim(0, 1.08)
    axs[0].set_ylabel("AUC")
    title(axs[0], 0, "Presence vs background")
    x, _ = bars(axs[1], ["Indoor\n1/2/3", "Outdoor\n1/2"], [acc["LC29H"], acc["Pixel"]], [C_LC, C_PX],
                width=0.6, values=True)
    chance(axs[1], x, [100 / 3, 50], half=0.36)
    pct_axis(axs[1])
    axs[1].set_ylabel("Accuracy (%)")
    title(axs[1], 1, "Number of persons")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Chance")])
    return fig


@figure("gestures", "g1_wifi_sensing",
        "Gestures, method (1) WiFi sensing (pattern of changes of all signals, each class versus the others): "
        "AUC per class. Cross: level control (C/N0 level before the gesture; should be about 0.5). Indoors the "
        "level control is high, so indoor results other than squat / stand up are not interpretable. Pixel "
        "indoors, g1 and g2: the receiver tracked only 4-9 signals for most of the session.",
        ["gesty_podnosne/wyniki/wyniki_klasy.csv (auc_in, auc_lv)"])
def g1_wifi():
    d = read(P("gesty_podnosne", "wyniki", "wyniki_klasy.csv"))
    fig, axs = plt.subplots(2, 1, figsize=ts.size(W, 10.5), sharex=True)
    cls = list(GCLASS)
    for k, (ax, (day, name)) in enumerate(zip(axs, ((2410, "Outdoor (random class order)"),
                                                     (1710, "Indoor (classes recorded in blocks)")))):
        q = d[d.dzien == day].set_index(["urz", "klasa"])
        g = lambda u, c, col: q.loc[(u, c), col] if (u, c) in q.index else np.nan
        ser = [[g(u, c, "auc_in") for c in cls] for u in ("LC29H", "Pixel")]
        x, _ = bars(ax, [GCLASS[c] for c in cls], ser, [C_LC, C_PX])
        for off, u in zip(offsets(2), ("LC29H", "Pixel")):
            ax.plot(x + off, [g(u, c, "auc_lv") for c in cls], ls="none", marker="x", color=ts.BLACK,
                    ms=4.5, mew=0.9)
        ax.axhline(0.5, color=ts.BLACK, lw=0.9, ls="--")
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("AUC")
        title(ax, k, name)
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Chance (AUC 0.5)"),
                     h_mark("Level control")])
    return fig


@figure("gestures", "g1b_wifi_sensing_online",
        "Gestures, method (1) WiFi sensing in a simulated on-line mode (threshold at the 99th percentile of "
        "quiet periods, decision after 6 s), outdoors: (a) sensitivity, (b) precision per class.",
        ["gesty_podnosne/wyniki/wyniki_klasy.csv (czulosc, precyzja; dzien 2410)"])
def g1b_online():
    d = read(P("gesty_podnosne", "wyniki", "wyniki_klasy.csv"))
    q = d[d.dzien == 2410].set_index(["urz", "klasa"])
    cls = list(GCLASS)
    fig, axs = plt.subplots(2, 1, figsize=ts.size(W, 10.0), sharex=True)
    for k, (ax, col, ylab) in enumerate(zip(axs, ("czulosc", "precyzja"), ("Sensitivity (%)", "Precision (%)"))):
        ser = [[q.loc[(u, c), col] * 100 for c in cls] for u in ("LC29H", "Pixel")]
        bars(ax, [GCLASS[c] for c in cls], ser, [C_LC, C_PX], values=True)
        ax.set_ylim(0, 110)
        ax.set_yticks(range(0, 101, 20))
        ax.set_ylabel(ylab)
        title(ax, k)
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro")])
    return fig


def _gest_two_days(get, ctrl=None, extra_handles=()):
    fig, axs = plt.subplots(2, 1, figsize=ts.size(W, 11.0))
    for k, (ax, day) in enumerate(zip(axs, ("ogrod 24.10", "pokoj 17.10"))):
        tasks = [t for t in TASK_ORDER if np.isfinite(get(day, "LC29H", t)[0]) or np.isfinite(get(day, "Pixel", t)[0])]
        ser = [[get(day, u, t)[0] * 100 for t in tasks] for u in ("LC29H", "Pixel")]
        x, _ = bars(ax, [TASK[t] for t in tasks], ser, [C_LC, C_PX], values=True)
        chance(ax, x, [get(day, "LC29H", t)[1] * 100 for t in tasks])
        if ctrl:
            for off, u in zip(offsets(2), ("LC29H", "Pixel")):
                ax.plot(x + off, [ctrl(day, u, t) * 100 for t in tasks], ls="none", marker="x", color=ts.BLACK,
                        ms=4.5, mew=0.9)
        pct_axis(ax)
        ax.set_xlim(-0.6, 5.4)
        ax.set_ylabel("Accuracy (%)")
        title(ax, k, DAY[day])
    h = [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Chance level")]
    if ctrl:
        h.append(h_mark("Control (expected at chance)"))
    legend_below(fig, h + list(extra_handles))
    return fig


def _gg():
    return read(P("gpsense_gesty", "wyniki", "wyniki.csv"))


def _gg_get(g, method):
    def get(day, u, t):
        q = g[(g.dzien == day) & (g.urz == u) & (g.zadanie == t) & (g.metoda == method)]
        return (q.trafnosc.iloc[0], q.szansa.iloc[0]) if len(q) else (np.nan, np.nan)
    return get


@figure("gestures", "g2_gpsense",
        "Gestures, method (2) GPSense reproduced 1:1 (complex signal A e^{j phi}, spline to 25 Hz, features "
        "1-3, sectors, one template): accuracy for pairs of gestures, 4 and 8 classes. Indoors only g3 is "
        "interpretable (other classes recorded in blocks). Pixel indoors, g1 and g2: only 4-9 signals tracked for "
        "most of the session.",
        ["gpsense_gesty/wyniki/wyniki.csv (metoda 'GPSense 1:1 (szablon nr 1)')"])
def g2_gpsense():
    return _gest_two_days(_gg_get(_gg(), "GPSense 1:1 (szablon nr 1)"))


@figure("gestures", "g3_best_method",
        "Gestures, method (3) best method 'NAJLEPSZY' (fixed before the results: mean of signals in 30 x 20 "
        "deg sectors, class centroid, Fisher weights): accuracy. Cross: control - the same method on the C/N0 "
        "level before the gesture. Indoors only g3 is interpretable; Pixel indoors, g1 and g2: only 4-9 signals "
        "tracked for most of the session.",
        ["gpsense_gesty/wyniki/wyniki.csv (metoda 'NAJLEPSZY' and 'kontrola: NAJLEPSZY na poziomie C/N0 przed gestem')"])
def g3_best():
    g = _gg()
    ctl = _gg_get(g, "kontrola: NAJLEPSZY na poziomie C/N0 przed gestem")
    return _gest_two_days(_gg_get(g, "NAJLEPSZY"), ctrl=lambda d, u, t: ctl(d, u, t)[0])


@figure("gestures", "g3b_per_signal_variant",
        "Gestures, variant (3') chosen after the results (class centroid on every signal separately, without "
        "sectors) - reported separately from the main method.",
        ["gpsense_gesty/wyniki/wyniki.csv (metoda 'ablacja: bez sektorow (kazdy sygnal)')"])
def g3b_per_signal():
    return _gest_two_days(_gg_get(_gg(), "ablacja: bez sektorow (kazdy sygnal)"))


def _phase_panels(rows, series, colors, names):
    fig, axs = plt.subplots(2, 1, figsize=ts.size(W, 11.5))
    for k, (ax, u) in enumerate(zip(axs, ("LC29H", "Pixel"))):
        q = rows[rows.urz == u]
        tasks = [t for t in TASK_ORDER if t in set(q.zadanie)]
        ser = []
        for key in series:
            ser.append([q[(q.zadanie == t) & key(q)].trafnosc.iloc[0] * 100
                        if len(q[(q.zadanie == t) & key(q)]) else np.nan for t in tasks])
        x, _ = bars(ax, [TASK[t] for t in tasks], ser, [c(u) for c in colors], values=True)
        chance(ax, x, [q[q.zadanie == t].szansa.iloc[0] * 100 for t in tasks])
        pct_axis(ax)
        ax.set_ylabel("Accuracy (%)")
        title(ax, k, f"{DEVNAME[u]}, outdoor")
    hs = []
    for c, n in zip(colors, names):
        a, b = c("LC29H"), c("Pixel")
        hs.append((h_patch(a, n), n) if a == b else
                  ((h_patch(a, n), h_patch(b, n)), n + " (LC29H / Pixel)"))
    legend_below(fig, hs + [h_line("Chance level")], ncol=2)
    return fig


@figure("gestures", "g4_phase_channel",
        "Gestures outdoors, phase as a separate channel: the main method (NAJLEPSZY) run on the amplitude A "
        "(C/N0), on the change of carrier phase F1 (FineSat) and on the phase rate F2.",
        ["gesty_faza/wyniki_najlepszy/wyniki.csv"])
def g4_phase():
    d = read(P("gesty_faza", "wyniki_najlepszy", "wyniki.csv"))
    keys = [lambda q: q.metoda.str.startswith("A "), lambda q: q.metoda.str.startswith("F1"),
            lambda q: q.metoda.str.startswith("F2")]
    cols = [lambda u: DEVCOL[u], lambda u: C_F1, lambda u: C_F2]
    return _phase_panels(d, keys, cols, ["A amplitude", "F1 phase change", "F2 phase rate"])


@figure("gestures", "g5_phase_gap",
        "Gestures outdoors, where the gap between amplitude and phase comes from: A on all signals, A only on "
        "the signals with a valid phase (A|F1) and the phase change F1 on the same signals. A - A|F1 = effect "
        "of the number of signals, A|F1 - F1 = effect of the quantity.",
        ["dodatki_gesty/wyniki_a_na_f_najlepszy/wyniki.csv"])
def g5_gap():
    d = read(P("dodatki_gesty", "wyniki_a_na_f_najlepszy", "wyniki.csv"))
    keys = [lambda q: q.pole == "z", lambda q: q.pole == "z_F1", lambda q: q.pole == "zf"]
    cols = [lambda u: DEVCOL[u], lambda u: DEVCOL2[u], lambda u: C_F1]
    return _phase_panels(d, keys, cols, ["A, all signals", "A, signals with phase (A|F1)", "F1 phase change"])


BR_SESS = [("d2", "oddech", 7.5, "Indoor, seated (17.10)\n7.5 " + MIN1), ("pokoj", "oddech8", 7.5, "Indoor, seated\n7.5 " + MIN1),
           ("pokoj", "oddech10", 6.0, "Indoor, seated\n6 " + MIN1), ("ogrod", "oddech8", 7.5, "Outdoor, seated\n7.5 " + MIN1),
           ("ogrod", "oddech10", 6.0, "Outdoor, seated\n6 " + MIN1)]


@figure("breathing", "b1_wifi_sensing",
        "Breathing, method (1) WiFi sensing (every signal as a subcarrier): paired difference of the spectral "
        "SNR at the breathing frequency between the breathing period and the controls (median over "
        "satellites). Cross: frequency test (the other rhythm's frequency, should be about 0); plus: presence "
        "without rhythm versus background. Asterisk: significant (permutation, p <= 0.05).",
        ["oddech_podnosne/wyniki/test_sparowany.csv"])
def b1_wifi():
    d = read(P("oddech_podnosne", "wyniki", "test_sparowany.csv"))
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.2), sharey=True)
    rh = [("oddech8", 8, "7.5 " + MIN1), ("oddech10", 10, "6 " + MIN1)]
    for k, (ax, (ses, name)) in enumerate(zip(axs, (("pokoj", "Indoor, seated"), ("ogrod", "Outdoor, seated")))):
        q = d[d.sesja == ses]

        def val(u, pat):
            r = q[(q.urz == u) & (q.porownanie == pat)]
            return (r.delta_snr.iloc[0], r.p.iloc[0]) if len(r) else (np.nan, np.nan)
        main = {u: [val(u, f"{o} @{f} vs kontrole @{f}") for o, f, _ in rh] for u in ("LC29H", "Pixel")}
        swap = {u: [val(u, f"{o2} @{f} vs kontrole @{f} (test cz.)")[0]
                    for (o, f, _), (o2, _, _) in zip(rh, rh[::-1])] for u in ("LC29H", "Pixel")}
        pres = {u: [val(u, f"obecnosc @{f} vs tla @{f} (kontrola)")[0] for _, f, _ in rh] for u in ("LC29H", "Pixel")}
        x, _ = bars(ax, [r[2] for r in rh], [[m[0] for m in main[u]] for u in ("LC29H", "Pixel")], [C_LC, C_PX],
                    width=0.6)
        for off, u in zip(offsets(2, 0.6), ("LC29H", "Pixel")):
            ax.plot(x + off, swap[u], ls="none", marker="x", color=ts.BLACK, ms=4.5, mew=0.9)
            ax.plot(x + off, pres[u], ls="none", marker="+", color=ts.BLACK, ms=5.5, mew=0.9)
            for xi, (v, p) in zip(x + off, main[u]):
                if p <= 0.05:
                    ax.text(xi, v + 0.15, "*", ha="center", va="bottom", fontsize=ts.FONT_PT + 1)
        ax.axhline(0, color=ts.BLACK, lw=0.6)
        ax.set_ylim(-1.5, 5.5)
        title(ax, k, name)
    axs[0].set_ylabel("$\\Delta$SNR at breathing\nfrequency (dB)")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_mark("Frequency test"),
                     h_mark("Presence vs background", marker="+", ms=5.5)])
    return fig


@figure("breathing", "b2_gpsense",
        "Breathing, method (2) GPSense reproduced 1:1 (complex signal of 2 satellites, peak counting in "
        "windows of 60 s and 90 s): median absolute error of the breathing rate. Dots: control periods "
        "without breathing analysed with the same rhythm.",
        ["uzupelnienia_0811/wyniki/gpsense_oddech/podsumowanie.csv (wariant 'GPSense 1:1 (2 satelity, amp+faza)')"])
def b2_gpsense():
    d = read(P("uzupelnienia_0811", "wyniki", "gpsense_oddech", "podsumowanie.csv"))
    d = d[d.wariant.str.startswith("GPSense 1:1")]
    fig, axs = plt.subplots(2, 1, figsize=ts.size(W, 10.5), sharex=True)
    for k, (ax, win) in enumerate(zip(axs, (60, 90))):
        q = d[d.okno_s == win]
        ser, ctl = [], []
        for u in ("LC29H", "Pixel"):
            s, c = [], []
            for ses, et, f0, _ in BR_SESS:
                r = q[(q.sesja == ses) & (q.urz == u) & (q.rodzaj == "oddech") & (q.etap == et)]
                s.append(r.med_blad.iloc[0] if len(r) else np.nan)
                c.append(q[(q.sesja == ses) & (q.urz == u) & (q.rodzaj == "kontrola") & (q.f0_min == f0)].med_blad.values)
            ser.append(s)
            ctl.append(c)
        x, _ = bars(ax, [b[3] for b in BR_SESS], ser, [C_LC, C_PX], width=0.6)
        for off, cc in zip(offsets(2, 0.6), ctl):
            for xi, vals in zip(x + off, cc):
                ax.plot(np.full(len(vals), xi), vals, ls="none", marker="o", ms=2.6, color=ts.BLACK, mfc="none",
                        mew=0.6)
        ax.set_ylabel(f"Median |error| ({MIN1})")
        ax.set_ylim(0, None)
        title(ax, k, f"Window {win} s")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"),
                     Line2D([], [], ls="none", marker="o", ms=2.6, color=ts.BLACK, mfc="none", mew=0.6,
                            label="Controls")])
    return fig


@figure("breathing", "b3_best_detection",
        "Breathing, method (3) best method - detection of a known rhythm from C/N0 (coherent test 3 of "
        "breathing.py, both directions): strength of evidence -log10 p (the weaker of the two directions). "
        "Dashed line: decision threshold p = 0.01. Right: control periods without breathing.",
        ["oddech_zbiorczo.csv (obserwabla 'C/N0')"])
def b3_detection():
    d = read(P("oddech_zbiorczo.csv"))
    d = d[d.obserwabla == "C/N0"].copy()
    d["ev"] = -np.log10(d[["p_koh_AB_norm", "p_koh_BA_norm"]].max(axis=1).clip(lower=1e-30))
    cases = [("sw-d2", "oddech", 400, "Indoor\n17.10\n7.5 " + MIN1 + "\n400 s"),
             ("sw-d2", "oddech", 296, "Indoor\n17.10\n7.5 " + MIN1 + "\n296 s"),
             ("sw-dseria", "oddech/oddech8", 400, "Indoor\nseated\n7.5 " + MIN1),
             ("sw-dseria", "oddech/oddech10", 400, "Indoor\nseated\n6 " + MIN1),
             ("og-dseria", "oddech/oddech8", 400, "Outdoor\nseated\n7.5 " + MIN1),
             ("og-dseria", "oddech/oddech10", 400, "Outdoor\nseated\n6 " + MIN1)]
    ser = []
    for u in ("LC29H", "Pixel"):
        s = []
        for ses, tr, win, _ in cases:
            r = d[d.sesja.str.endswith(ses) & (d.tryb == tr) & (d.okno_s == win) & (d.urzadzenie == u)]
            s.append(r.ev.iloc[0] if len(r) else np.nan)
        ser.append(s)
    fig, ax = plt.subplots(figsize=ts.size(W, 7.0))
    labels = [c[3] for c in cases] + ["Controls"]
    x, _ = bars(ax, labels, [s + [np.nan] for s in ser], [C_LC, C_PX], values=True, fmt="{:.1f}")
    k = d[d.tryb == "kontrola"]
    rng = np.random.default_rng(0)
    for off, u in zip(offsets(2), ("LC29H", "Pixel")):
        v = k[k.urzadzenie == u].ev.values
        ax.plot(x[-1] + off + rng.uniform(-0.08, 0.08, len(v)), v, ls="none", marker="o", ms=2.6,
                color=DEVCOL[u], mfc="none", mew=0.8)
    ax.axhline(2, color=ts.BLACK, lw=0.9, ls="--")
    ax.set_ylim(0, max(10.0, np.nanmax(ser) * 1.15))
    ax.set_ylabel(r"$-\log_{10}\,p$")
    legend_below(fig, [h_patch(C_LC, "LC29H"), h_patch(C_PX, "Pixel 8 Pro"), h_line("Threshold p = 0.01")])
    return fig


@figure("breathing", "b4_rate_blind",
        "Breathing rate estimated blindly (400 s window, highest spectral peak) from the amplitude A and from "
        "the phase change F1: (a) absolute error of the rate (dashed: 0.5 " + "min^-1 tolerance), (b) peak "
        "prominence H relative to the highest H of the control periods (> 1 = above every control). Missing "
        "bars: phase not available (indoors) or no peak.",
        ["czestosc_faza/wyniki_v11/wyniki.csv (rodzaj 'oddech'; A = regression of breathing_rate.py)"])
def b4_rate():
    d = read(P("czestosc_faza", "wyniki_v11", "wyniki.csv"))
    d = d[d.rodzaj == "oddech"]
    combos = [("LC29H", "A", C_LC), ("Pixel", "A", C_PX), ("LC29H", "F1", C_LC2), ("Pixel", "F1", C_PX2)]

    def val(ses, et, u, w, col):
        r = d[(d.sesja == ses) & (d.okno == et) & (d.urz == u) & (d.wielkosc == w)]
        return float(r[col].iloc[0]) if len(r) and pd.notna(r[col].iloc[0]) else np.nan
    fig, axs = plt.subplots(2, 1, figsize=ts.size(W, 10.5), sharex=True)
    lab = [b[3] for b in BR_SESS]
    err = [[abs(val(s, e, u, w, "blad_min")) for s, e, _, _ in BR_SESS] for u, w, _ in combos]
    err = [[max(v, 1e-3) if np.isfinite(v) else np.nan for v in s] for s in err]
    bars(axs[0], lab, err, [c for _, _, c in combos])
    axs[0].set_yscale("log")
    axs[0].set_ylim(1e-3, 50)
    axs[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    axs[0].axhline(0.5, color=ts.BLACK, lw=0.9, ls="--")
    axs[0].set_ylabel(f"|Rate error| ({MIN1})")
    title(axs[0], 0)
    rat = [[val(s, e, u, w, "H") / val(s, e, u, w, "H_max_kontroli") for s, e, _, _ in BR_SESS] for u, w, _ in combos]
    bars(axs[1], lab, rat, [c for _, _, c in combos])
    axs[1].axhline(1, color=ts.BLACK, lw=0.9, ls="--")
    axs[1].set_ylim(0, 3.0)
    axs[1].set_ylabel(r"$H\,/\,H_\mathrm{max,\,controls}$")
    title(axs[1], 1)
    legend_below(fig, [h_patch(C_LC, "LC29H, A"), h_patch(C_PX, "Pixel, A"), h_patch(C_LC2, "LC29H, F1"),
                     h_patch(C_PX2, "Pixel, F1")])
    return fig


@figure("breathing", "b5_phase_finesat",
        "Breathing from the carrier phase (FineSat method: difference to a reference satellite of the highest "
        "elevation, polynomial detrending in 120 s windows), verdict of test 3 for three reference "
        "satellites. Decision rule: rhythm detected when at least 2 of 3 references agree. Controls: 0 false "
        "detections out of 188.",
        ["faza_finesat/wyniki_v2/wszystkie.csv"])
def b5_finesat():
    f = read(P("faza_finesat", "wyniki_v2", "wszystkie.csv"))
    f = f[(f.rodzaj == "oddech") & f.wariant.isin(["ref1", "ref2", "ref3"])]
    rows = [("ogrod", "oddech8", "Outdoor, seated, 7.5 " + MIN1), ("ogrod", "oddech10", "Outdoor, seated, 6 " + MIN1),
            ("pokoj", "oddech8", "Indoor, seated, 7.5 " + MIN1), ("pokoj", "oddech10", "Indoor, seated, 6 " + MIN1),
            ("d2", "oddech", "Indoor, seated (17.10), 7.5 " + MIN1)]
    cols = [(u, r) for u in ("LC29H", "Pixel") for r in ("ref1", "ref2", "ref3")]
    M = np.full((len(rows), len(cols)), np.nan)
    for i, (s, z, _) in enumerate(rows):
        for j, (u, r) in enumerate(cols):
            q = f[(f.sesja == s) & (f.zadanie == z) & (f.urzadzenie == u) & (f.wariant == r)]
            if len(q):
                M[i, j] = 1.0 if q.werdykt.iloc[0] == "TAK" else 0.0
    fig, ax = plt.subplots(figsize=ts.size(W, 5.6))
    ax.grid(False)
    rgb = np.ones(M.shape + (3,))
    rgb[M == 0] = matplotlib.colors.to_rgb("#E6E6E6")
    rgb[M == 1] = matplotlib.colors.to_rgb("#9FD8C2")
    ax.imshow(rgb, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, {1.0: "yes", 0.0: "no"}.get(M[i, j], "no phase"), ha="center", va="center",
                    fontsize=ts.FONT_PT - 1)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels([f"{DEVNAME[u]}\nref. {r[-1]}" for u, r in cols])
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[2] for r in rows])
    ax.tick_params(which="both", length=0, top=False, right=False)
    ax.set_xticks(np.arange(-0.5, len(cols)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(rows)), minor=True)
    ax.grid(which="minor", color="white", lw=1.5, ls="-")
    ax.axvline(2.5, color=ts.BLACK, lw=1.0)
    return fig


GROUP_TITLE = {"goal1": "Goal 1 - accuracy", "goal2": "Goal 2 - indoor reception",
               "presence": "Goal 3 - presence", "counting": "Goal 3 - people counting",
               "gestures": "Goal 3 - gestures", "breathing": "Goal 3 - breathing"}


def main():
    global ROOT
    ap = argparse.ArgumentParser(description="Final thesis figures (methods from zestaw_analiz_cel3.md + goals 1, 2).")
    ap.add_argument("--root", default=ROOT, help="project folder")
    ap.add_argument("--out", default=os.path.join(paths.wyniki("rysunki_pracy"), "figures"), help="output folder")
    ap.add_argument("--only", nargs="*", default=None, help="groups or figure names")
    ap.add_argument("--list", action="store_true", help="only list figures and sources")
    ap.add_argument("--format", choices=("both", "pdf", "png"), default="both",
                    help="output format: both (default), pdf (vector, LaTeX) or png (raster)")
    ap.add_argument("--dpi", type=int, default=300, help="PNG resolution (default 300; 600 for print)")
    a = ap.parse_args()
    fmts = ("pdf", "png") if a.format == "both" else (a.format,)
    ROOT = a.root
    if a.list:
        for f in FIGS:
            print(f"{f['group']:10s} {f['name']:26s} <- " + "; ".join(f["sources"]))
        return
    ts.apply()
    sel = [f for f in FIGS if not a.only or f["group"] in a.only or f["name"] in a.only]
    if not sel:
        print("Nothing selected. Groups: " + ", ".join(GROUP_TITLE))
        return
    cap = ["# Thesis figures - caption drafts and data sources", "",
           f"Generated by figures_thesis.py from `{ROOT}`. Captions are drafts (English) - adjust in LaTeX.", ""]
    ok, bad = 0, []
    last = None
    for f in sel:
        if f["group"] != last:
            cap += [f"## {GROUP_TITLE[f['group']]}", ""]
            last = f["group"]
        print(f"[{f['group']}] {f['name']}")
        try:
            fig = f["fn"]()
            ts.save(fig, os.path.join(a.out, f["group"], f["name"]), formats=fmts, dpi=a.dpi)
            ok += 1
            cap += [f"### `{f['group']}/{f['name']}.{fmts[0]}`", "", f["caption"], "",
                    "Sources: " + "; ".join(f"`{s}`" for s in f["sources"])]
            if f["note"]:
                cap.append(f"Note (PL): {f['note']}")
            cap.append("")
        except Exception as e:
            bad.append(f["name"])
            print("  ERROR:", repr(e))
            traceback.print_exc(limit=2)
            plt.close("all")
    name = "captions.md" if not a.only else "captions_" + "_".join(a.only) + ".md"
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, name), "w", encoding="utf-8") as h:
        h.write("\n".join(cap))
    print(f"\nDone: {ok} figures in {a.out}" + (f"; ERRORS: {', '.join(bad)}" if bad else ""))


if __name__ == "__main__":
    main()