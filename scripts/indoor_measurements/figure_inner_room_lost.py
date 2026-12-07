"""Attenuation per elevation band together with the share of observations lost indoors (series 03.10).
One figure per receiver (LC29H, Pixel 8 Pro). Panel (a): median attenuation of the signals still tracked.
Panel (b): share of observations per epoch lost relative to outdoors (LC29H: tracked; Pixel: code lock)."""
import bisect, os, sys, types
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))


class _Any(types.ModuleType):  # thesis_style is not in the repo; figures_goal2 only needs it for plotting
    def __getattr__(self, k):
        return 1.0


sys.modules.setdefault("thesis_style", _Any("thesis_style"))
import figures_goal2 as g

R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = f"{R}/results/indoor_measurements/attenuation"
OS = f"{R}/measurement_accuracy/open_sky_swietokrzyskie/2026-10-03"
TIMES = {"ref": ("19:01:13", "19:54:25"), "pok_zamk": ("20:52:15", "21:01:58"),
         "glab": ("21:29:06", "21:39:06"), "piw": ("21:53:23", "22:03:23")}
LC = {"ref": f"{OS}/lc29h/raw", "pok_zamk": f"{R}/indoor_measurements/room_1_2m_from_window/lc29h/raw",
      "glab": f"{R}/indoor_measurements/inner_room_5m_from_window/lc29h/raw",
      "piw": f"{R}/indoor_measurements/basement/lc29h/raw"}
PX = {"ref": f"{OS}/pixel/raw/gnss_log_2026_10_03_20_49_05.txt",
      "pok_zamk": f"{R}/indoor_measurements/room_1_2m_from_window/pixel/raw/gnss_log_2026_10_03_22_46_41.txt",
      "glab": f"{R}/indoor_measurements/inner_room_5m_from_window/pixel/raw/gnss_log_2026_10_03_23_23_22.txt",
      "piw": f"{R}/indoor_measurements/basement/pixel/raw/gnss_log_2026_10_03_23_45_09.txt"}
PX_KON = {1: "G", 3: "R", 5: "C", 6: "E"}
COLS = ["odc", "t", "sat", "sig", "cn0", "el", "lock"]
COLORS = {"lc29h": {"pok_zamk": "#56B4E9", "glab": "#0072B2", "piw": "#003B5C"},
          "pixel": {"pok_zamk": "#F2A86E", "glab": "#D55E00", "piw": "#7A3300"}}
NAME = {"lc29h": "LC29H", "pixel": "Pixel 8 Pro"}
NEG = "Negative loss = more observations than outdoors (outdoor reference recorded 1-3 h earlier, different satellite geometry)."
NOTE = {"lc29h": "Inner room: attenuation at 40-90 deg is 28 dB (room by the window: 16-22 dB) and 58-74% of signals there are lost; "
                 "the low overall median (8 dB) comes from 0-40 deg.\n" + NEG,
        "pixel": "Attenuation from observations with C/N0 > 0; loss counted as observations with code lock (STATE_CODE_LOCK).\n" + NEG}


def load_lc29h():
    rows = []
    for o, d in LC.items():
        el = g.gsv(f"{d}/raw.bin")
        a, b = (g.sek(x) for x in TIMES[o])
        for t, s, sg, c in g.rinex(f"{d}/raw_f3_251.obs"):
            if a <= t <= b:
                ea = g.find_el(el, s, t)
                if ea and ea[0] > 0:
                    rows.append((o, t, s, sg, c, ea[0], 1))
    return rows


def raw_lock(path, a, b):
    """Raw rows of the Pixel with C/N0 > 0: (t, sat, band, State bit 0 = code lock)."""
    rows, kr = [], None
    for line in open(path, errors="replace"):
        if line.startswith("# Raw,"):
            kr = {n: i for i, n in enumerate(line[2:].strip().split(","))}
        elif line.startswith("Raw,") and kr:
            f = line.split(",")
            try:
                k = PX_KON.get(int(f[kr["ConstellationType"]]))
                if not k or float(f[kr["Cn0DbHz"]]) <= 0:
                    continue
                t = (int(round(float(f[kr["utcTimeMillis"]]) / 1000.0)) + g.LEAP) % 86400
                pas = "5" if float(f[kr["CarrierFrequencyHz"]] or 1.575e9) < 1.3e9 else "1"
                if a <= t <= b:
                    rows.append((t, f"{k}{int(f[kr['Svid']]):02d}", k + pas, int(f[kr["State"]]) & 1))
            except (ValueError, IndexError, KeyError):
                continue
    return rows


def load_pixel():
    """Attenuation rows (Status, C/N0 > 0, as in the thesis) and code-lock rows (Raw State)."""
    att, lock = [], []
    for o, path in PX.items():
        a, b = (g.sek(x) for x in TIMES[o])
        els = {}
        for t, s, sg, c, e, az in g.status(path):
            els.setdefault(s, []).append((t, e))
            if a <= t <= b:
                att.append((o, t, s, sg, c, e, 1))
        for s in els:
            els[s].sort()
        for t, s, sg, lk in raw_lock(path, a, b):
            v = els.get(s)
            if not v:
                continue
            ts_ = [x[0] for x in v]
            i = bisect.bisect_left(ts_, t)
            j = min((k for k in (i - 1, i) if 0 <= k < len(v)), key=lambda k: abs(ts_[k] - t))
            if abs(ts_[j] - t) <= 30 and v[j][1] > 0:
                lock.append((o, t, s, sg, np.nan, v[j][1], lk))
    return att, lock


def make(dev, A, L, fname):
    A = pd.DataFrame(A, columns=COLS)
    A["bin"] = (A.el // 10).astype(int)
    r = A[A.odc == "ref"].groupby(["sig", "bin"]).cn0
    curve = r.median()[r.size() >= g.MIN_REF]
    A["tl"] = [curve.get((s, b), np.nan) - c for s, b, c in zip(A.sig, A["bin"], A.cn0)]
    epochs = A.groupby("odc").t.nunique()
    if dev == "pixel":
        L = pd.DataFrame(L, columns=COLS)
        L = L[L.lock == 1].drop_duplicates(["odc", "t", "sat", "sig"])
    else:
        L = A
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2), sharex=True)
    w = 0.26
    for i, o in enumerate(g.PLACES):
        q, ql, qr = A[A.odc == o], L[L.odc == o], L[L.odc == "ref"]
        xs = np.arange(4) + (i - 1) * w
        med, lost = [], []
        for lo, hi in g.BANDS:
            v = q.tl[(q.el >= lo) & (q.el < hi)].dropna()
            med.append(v.median() if len(v) >= 30 else np.nan)
            n_in = ((ql.el >= lo) & (ql.el < hi)).sum() / epochs[o]
            n_out = ((qr.el >= lo) & (qr.el < hi)).sum() / epochs["ref"]
            lost.append(100 * (1 - n_in / n_out))
        a1.bar(xs, med, w * 0.95, color=COLORS[dev][o], label=g.PLACE_NAME[o])
        a2.bar(xs, lost, w * 0.95, color=COLORS[dev][o], label=g.PLACE_NAME[o])
        print(dev, o, [round(m, 1) for m in med], [round(x) for x in lost])
        for x, m, l in zip(xs, med, lost):
            if not np.isnan(m):
                a1.text(x, m + 0.5, f"{m:.0f}", ha="center", fontsize=8)
            a2.text(x, max(l, 0) + 1, f"{l:.0f}%", ha="center", fontsize=8)
    a1.set_title("(a) Attenuation of the signals that are still tracked", loc="left", fontsize=10)
    a1.set_ylabel("Median attenuation (dB)")
    a2.set_title("(b) Signals no longer " + ("tracked" if dev == "lc29h" else "code-locked") + " vs outdoor",
                 loc="left", fontsize=10)
    a2.set_ylabel("Lost observations per epoch (%)")
    a2.set_ylim(-45, 100)
    a2.axhline(0, color="k", lw=0.6)
    for ax in (a1, a2):
        ax.set_xticks(range(4))
        ax.set_xticklabels(g.BAND_NAME)
        ax.set_xlabel("Satellite elevation")
        ax.grid(axis="y", alpha=0.3)
    a1.legend(frameon=False, fontsize=8)
    fig.suptitle(f"{NAME[dev]}, series 03.10: attenuation of tracked signals (a) and signals lost relative to outdoors (b), by elevation",
                 fontsize=10)
    fig.text(0.5, 0.01, NOTE[dev], ha="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.savefig(fname, dpi=200)
    print(fname)


if __name__ == "__main__":
    make("lc29h", load_lc29h(), None, f"{OUT}/lc29h/c2_attenuation_vs_lost_by_elevation.png")
    A, L = load_pixel()
    make("pixel", A, L, f"{OUT}/pixel/c2_attenuation_vs_lost_by_elevation.png")
