import argparse
import bisect
import os
import re
import sys
from collections import defaultdict

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Wedge

TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import thesis_style as ts

ROOT = paths.inz_root()
W = ts.TEXTWIDTH_CM
LEAP = 18
MIN_REF = 30
POZA_MAX = 20.0
DEVNAME = {"lc29h": "LC29H", "pixel": "Pixel 8 Pro"}


ODC = [("ref", "20261003_185554_rown-vrs-pixel-statyw", "gnss_log_2026_10_03_20_49_05", "19:01:13", "19:54:25"),
       ("pok_zamk", "20261003_204656_b1_pokoj_zamk-otw", "gnss_log_2026_10_03_22_46_41", "20:52:15", "21:01:58"),
       ("glab", "20261003_212346_b1_glab_domu", "gnss_log_2026_10_03_23_23_22", "21:29:06", "21:39:06"),
       ("piw", "20261003_214803_b1_piwnica", "gnss_log_2026_10_03_23_45_09", "21:53:23", "22:03:23")]
PLACES = ["pok_zamk", "glab", "piw"]
PLACE_NAME = {"ref": "Outdoor", "pok_zamk": "Room (1.2 m from window)", "glab": "Inner room (5 m from window)",
              "piw": "Basement"}
PLACE_SHORT = {"ref": "Outdoor", "pok_zamk": "Room", "glab": "Inner room", "piw": "Basement"}

SHADES = {"lc29h": {"pok_zamk": ts.SKY, "glab": ts.BLUE, "piw": "#003B5C"},
          "pixel": {"pok_zamk": "#F2A86E", "glab": ts.VERMILLION, "piw": "#7A3300"}}
C_REF = ts.GREY
WINDOW_AZ = {"pok_zamk": (225.0, "window SW"), "piw": (45.0, "window NE")}

SIG_ORDER = {"lc29h": ["G1C", "G5Q", "E1C", "E5Q", "C2I", "C5P", "R1C"],
             "pixel": ["G1", "G5", "E1", "E5", "C1", "C5", "R1"]}
SIG_NAME = {"G1C": "GPS\nL1", "G5Q": "GPS\nL5", "E1C": "Galileo\nE1", "E5Q": "Galileo\nE5a", "C2I": "BeiDou\nB1I",
            "C5P": "BeiDou\nB2a", "R1C": "GLONASS\nG1", "G1": "GPS\nL1", "G5": "GPS\nL5", "E1": "Galileo\nE1",
            "E5": "Galileo\nE5a", "C1": "BeiDou\nB1", "C5": "BeiDou\nB2a", "R1": "GLONASS\nG1"}
L1_BAND = {"lc29h": {"G1C", "E1C", "C2I", "R1C"}, "pixel": {"G1", "E1", "C1", "R1"}}
BANDS = [(0, 20), (20, 40), (40, 60), (60, 91)]
BAND_NAME = ["0-20\u00b0", "20-40\u00b0", "40-60\u00b0", "60-90\u00b0"]

KONST = {1: "G", 3: "R", 5: "C", 6: "E"}
TALKER = {"GP": "G", "GL": "R", "GA": "E", "GB": "C"}
NMEA_RE = re.compile(rb"\$(G[A-Z])(GGA|GSV),([^*\r\n$]*)\*([0-9A-Fa-f]{2})")


def sek(t):
    h, m, s = map(int, t.split(":"))
    return h * 3600 + m * 60 + s


def gsv(path):
    out, t = defaultdict(list), None
    for m in NMEA_RE.finditer(open(path, "rb").read()):
        c = 0
        for b in m.group(1) + m.group(2) + b"," + m.group(3):
            c ^= b
        if c != int(m.group(4), 16):
            continue
        f = m.group(3).decode("ascii", "replace").split(",")
        if m.group(2) == b"GGA":
            try:
                t = (int(f[0][:2]) * 3600 + int(f[0][2:4]) * 60 + int(float(f[0][4:])) + LEAP) % 86400
            except (ValueError, IndexError):
                pass
            continue
        sid = TALKER.get(m.group(1).decode())
        if sid is None or t is None:
            continue
        g = f[3:]
        if len(g) % 4 == 1:
            g = g[:-1]
        for i in range(0, len(g) - 3, 4):
            if not g[i] or not g[i + 1]:
                continue
            try:
                n, e = int(g[i]), float(g[i + 1])
                az = float(g[i + 2]) if g[i + 2] else np.nan
            except ValueError:
                continue
            if sid == "R":
                n -= 64
            out[f"{sid}{n:02d}"].append((t, e, az))
    res = {}
    for s, v in out.items():
        v.sort(key=lambda x: x[0])
        res[s] = ([a for a, _, _ in v], [(b, c) for _, b, c in v])
    return res


def find_el(el, sat, t):
    if sat not in el:
        return None
    ts_, es = el[sat]
    i = bisect.bisect_left(ts_, t)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(ts_) and abs(ts_[j] - t) <= 30:
            if best is None or abs(ts_[j] - t) < abs(ts_[best] - t):
                best = j
    return None if best is None else es[best]


def rinex(path):
    typy, obs, sys_, t = {}, [], None, None
    with open(path) as fh:
        for line in fh:
            if "SYS / # / OBS TYPES" in line:
                if line[0] != " ":
                    sys_ = line[0]
                    typy[sys_] = line[7:58].split()
                else:
                    typy[sys_] += line[7:58].split()
            if "END OF HEADER" in line:
                break
        for line in fh:
            if line.startswith(">"):
                p = line[1:].split()
                t = int(p[3]) * 3600 + int(p[4]) * 60 + int(round(float(p[5])))
                continue
            if t is None or len(line) < 4:
                continue
            sat = line[0:3].replace(" ", "0")
            for i, k in enumerate(typy.get(sat[0], [])):
                if not k.startswith("S"):
                    continue
                pole = line[3 + 16 * i: 3 + 16 * i + 14]
                if pole.strip():
                    try:
                        v = float(pole)
                    except ValueError:
                        continue
                    if v > 0:
                        obs.append((t, sat, sat[0] + k[1:], v))
    return obs


def status(path):
    kr = ks = None
    t = None
    out = []
    for line in open(path, errors="replace"):
        if line.startswith("#"):
            s = line.lstrip("#").strip()
            if s.startswith("Raw,"):
                kr = {n: i for i, n in enumerate(s.split(","))}
            elif s.startswith("Status,"):
                ks = {n: i for i, n in enumerate(s.split(","))}
            continue
        if line.startswith("Raw,") and kr:
            f = line.split(",")
            try:
                t = int(round((int(f[kr["TimeNanos"]]) - int(f[kr["FullBiasNanos"]])
                               - float(f[kr["BiasNanos"]] or 0)) / 1e9)) % 86400
            except (ValueError, IndexError):
                pass
        elif line.startswith("Status,") and ks and t is not None:
            f = line.rstrip("\r\n").split(",")
            try:
                kon = KONST.get(int(f[ks["ConstellationType"]]))
                cn0, e = float(f[ks["Cn0DbHz"]]), float(f[ks["ElevationDegrees"]])
                if not kon or cn0 <= 0 or e <= 0:
                    continue
                az = float(f[ks["AzimuthDegrees"]])
                pasmo = "5" if float(f[ks["CarrierFrequencyHz"]]) < 1.3e9 else "1"
                out.append((t, f"{kon}{int(f[ks['Svid']]):02d}", kon + pasmo, cn0, e, az))
            except (ValueError, IndexError, KeyError):
                continue
    return out


def load(root):
    S = os.path.join(root, "dane", "malina_0211", "sesje")
    rows, cache = [], {}
    for o, kat, pix, t0, t1 in ODC:
        a, b = sek(t0), sek(t1)
        k = os.path.join(S, kat)
        if ("lc29h", kat) not in cache:
            print(f"  reading LC29H {kat}")
            el = gsv(os.path.join(k, "raw.bin"))
            lst = []
            for t, s, g, c in rinex(os.path.join(k, "raw_f3_251.obs")):
                ea = find_el(el, s, t)
                lst.append((t, s, g, c, ea[0] if ea else None, ea[1] if ea else np.nan))
            cache[("lc29h", kat)] = lst
        if ("pixel", kat) not in cache:
            print(f"  reading Pixel {kat}")
            cache[("pixel", kat)] = status(os.path.join(k, "pixel", pix + ".txt"))
        for d in ("lc29h", "pixel"):
            for t, s, g, c, e, az in cache[(d, kat)]:
                if a <= t <= b and e is not None and e > 0:
                    rows.append((d, o, t, s, g, c, e, az))
    return pd.DataFrame(rows, columns=["dev", "odc", "t", "sat", "sig", "cn0", "el", "az"])


def attenuation(D):
    D["bin"] = (D.el // 10).astype(int)
    r = D[D.odc == "ref"].groupby(["dev", "sig", "bin"]).cn0
    curve = r.median()[r.size() >= MIN_REF]
    D["ref_cn0"] = [curve.get((d, g, b), np.nan) for d, g, b in zip(D.dev, D.sig, D["bin"])]
    D["tl"] = D.ref_cn0 - D.cn0
    return curve


def kwantyl(x, q):
    x = sorted(x)
    return x[int(q * (len(x) - 1))]


def table_signals(D):
    rows = []
    for (o, d), q in D.groupby(["odc", "dev"]):
        for g in sorted(q.sig.unique()) + ["RAZEM"]:
            xs = q if g == "RAZEM" else q[q.sig == g]
            tl = xs.tl.dropna().to_numpy()
            ep = xs.t.nunique()
            rows.append(dict(odcinek=o, urzadzenie=d, sygnal=g, obs=len(xs),
                             sv_ep=len(xs[["t", "sat"]].drop_duplicates()) / ep,
                             tl_med=float(np.median(tl)) if len(tl) else np.nan,
                             tl_p25=kwantyl(tl, 0.25) if len(tl) else np.nan,
                             tl_p75=kwantyl(tl, 0.75) if len(tl) else np.nan,
                             poza=100 * (len(xs) - len(tl)) / len(xs)))
    return pd.DataFrame(rows)


def regression(T, root):
    f = os.path.join(paths.stary("wyniki", "cel2_wewnatrz", "cel2_spp"), "tlumienie.csv")
    if not os.path.isfile(f):
        return "tlumienie.csv not found - regression skipped"
    R = pd.read_csv(f)
    m = T.merge(R, on=["odcinek", "urzadzenie", "sygnal"], suffixes=("", "_13_10"))
    ok = (np.isclose(m.tl_med, m.tl_med_13_10, atol=0.051, equal_nan=True)
          & (m.obs == m.obs_13_10))
    bad = m[~ok][["odcinek", "urzadzenie", "sygnal", "obs", "obs_13_10", "tl_med", "tl_med_13_10"]]
    txt = f"regression vs tlumienie.csv (13.10): {int(ok.sum())}/{len(m)} rows identical (obs, median)"
    if len(bad):
        txt += "  <-- CHECK:\n" + bad.to_string(index=False)
    return txt


def legend_below(fig, handles, ncol=None):
    fig.legend(handles=handles, loc="outside lower center", ncol=ncol or len(handles))


def h_patch(c, lab):
    return Patch(facecolor=c, edgecolor="none", label=lab)


def fig_signal(D, T, dev):
    sigs = [g for g in SIG_ORDER[dev] if g in set(D[D.dev == dev].sig)]
    fig, ax = plt.subplots(figsize=ts.size(W, 6.6))
    n = len(PLACES)
    w = 0.8 * ts.BAR_SCALE / n
    x = np.arange(len(sigs))
    ni = []
    for i, o in enumerate(PLACES):
        q = T[(T.urzadzenie == dev) & (T.odcinek == o)].set_index("sygnal")
        xs = x + (i - (n - 1) / 2) * w
        for xi, g in zip(xs, sigs):
            if g not in q.index:
                continue
            r = q.loc[g]
            if r.poza > POZA_MAX or not np.isfinite(r.tl_med):
                ax.text(xi, 0.5, "n/i", ha="center", va="bottom", fontsize=ts.FONT_PT - 3, rotation=90,
                        color=ts.GREY)
                ni.append((o, g, r.poza))
                continue
            ax.bar(xi, r.tl_med, w * ts.BAR_FILL, color=SHADES[dev][o], edgecolor="none")
            ax.errorbar(xi, r.tl_med, yerr=[[r.tl_med - r.tl_p25], [r.tl_p75 - r.tl_med]], fmt="none",
                        ecolor=ts.BLACK, elinewidth=0.6, capsize=1.5, capthick=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels([SIG_NAME[g] for g in sigs])
    ax.tick_params(axis="x", which="both", top=False, bottom=False)
    ax.grid(axis="x", visible=False)
    ax.axhline(0, color=ts.BLACK, lw=0.6)
    ax.set_ylim(min(-2, ax.get_ylim()[0]), 35)
    ax.set_ylabel("Attenuation (dB)")
    legend_below(fig, [h_patch(SHADES[dev][o], PLACE_NAME[o]) for o in PLACES]
                 + [Line2D([], [], color=ts.BLACK, lw=0.6, label="Interquartile range")], ncol=4)
    return fig, ni


def fig_elevation_atten(D, dev):
    fig, ax = plt.subplots(figsize=ts.size(W, 6.4))
    n = len(PLACES)
    w = 0.8 * ts.BAR_SCALE / n
    x = np.arange(len(BANDS))
    out = []
    for i, o in enumerate(PLACES):
        q = D[(D.dev == dev) & (D.odc == o)].dropna(subset=["tl"])
        xs = x + (i - (n - 1) / 2) * w
        for xi, (a, b), bn in zip(xs, BANDS, BAND_NAME):
            v = q.tl[(q.el >= a) & (q.el < b)].to_numpy()
            if len(v) < MIN_REF:
                continue
            m, p25, p75 = np.median(v), np.percentile(v, 25), np.percentile(v, 75)
            ax.bar(xi, m, w * ts.BAR_FILL, color=SHADES[dev][o], edgecolor="none")
            ax.errorbar(xi, m, yerr=[[m - p25], [p75 - m]], fmt="none", ecolor=ts.BLACK, elinewidth=0.6,
                        capsize=1.5, capthick=0.6)
            ax.text(xi, max(p75, m) + 0.6, f"{m:.0f}", ha="center", va="bottom", fontsize=ts.FONT_PT - 2.5)
            out.append(dict(dev=dev, odc=o, band=bn, med=m, n=len(v)))
    ax.set_xticks(x)
    ax.set_xticklabels(BAND_NAME)
    ax.tick_params(axis="x", which="both", top=False, bottom=False)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Elevation of the satellite")
    ax.set_ylabel("Attenuation (dB)")
    ax.set_ylim(0, 40)
    legend_below(fig, [h_patch(SHADES[dev][o], PLACE_NAME[o]) for o in PLACES]
                 + [Line2D([], [], color=ts.BLACK, lw=0.6, label="Interquartile range")], ncol=4)
    return fig, out


def fig_elevation_share(D, T, dev):
    fig, ax = plt.subplots(figsize=ts.size(W, 6.4))
    odcs = ["ref"] + PLACES
    n = len(odcs)
    w = 0.8 * ts.BAR_SCALE / n
    x = np.arange(len(BANDS))
    hs = []
    for i, o in enumerate(odcs):
        q = D[(D.dev == dev) & (D.odc == o)].drop_duplicates(["t", "sat"])
        sh = [100 * ((q.el >= a) & (q.el < b)).mean() for a, b in BANDS]
        col = C_REF if o == "ref" else SHADES[dev][o]
        ax.bar(x + (i - (n - 1) / 2) * w, sh, w * ts.BAR_FILL, color=col, edgecolor="none")
        sv = T[(T.urzadzenie == dev) & (T.odcinek == o) & (T.sygnal == "RAZEM")].sv_ep.iloc[0]
        hs.append(h_patch(col, f"{PLACE_SHORT[o]} ({sv:.0f} sat./epoch)"))
    ax.set_xticks(x)
    ax.set_xticklabels(BAND_NAME)
    ax.tick_params(axis="x", which="both", top=False, bottom=False)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Elevation of the satellite")
    ax.set_ylabel("Share of tracked satellites (%)")
    ax.set_ylim(0, 60)
    legend_below(fig, hs, ncol=2)
    return fig


def _band_curve(q, step=5):
    b = (q.el // step) * step + step / 2
    g = q.groupby(b).cn0
    s = g.size()
    keep = s[s >= MIN_REF].index
    return keep.to_numpy(), g.median()[keep].to_numpy(), g.quantile(0.25)[keep].to_numpy(), \
        g.quantile(0.75)[keep].to_numpy()


def fig_cn0_elev(D, dev):
    q0 = D[(D.dev == dev) & D.sig.isin(L1_BAND[dev])]
    fig, axs = plt.subplots(1, 3, figsize=ts.size(W, 6.2), sharey=True)
    xr, mr, lr, hr = _band_curve(q0[q0.odc == "ref"])
    rng = np.random.default_rng(0)
    for k, (ax, o) in enumerate(zip(axs, PLACES)):
        q = q0[q0.odc == o]
        sub = q.sample(min(len(q), 4000), random_state=1) if len(q) else q
        ax.scatter(sub.el + rng.uniform(-0.4, 0.4, len(sub)), sub.cn0 + rng.uniform(-0.4, 0.4, len(sub)),
                   s=1.2, color=SHADES[dev][o], alpha=0.25, lw=0, rasterized=True)
        ax.fill_between(xr, lr, hr, color=C_REF, alpha=0.25, lw=0)
        ax.plot(xr, mr, color=C_REF, lw=1.2)
        xi, mi, li, hi = _band_curve(q)
        ax.plot(xi, mi, color=SHADES[dev][o] if o != "pok_zamk" else ts.BLUE if dev == "lc29h" else ts.VERMILLION,
                lw=1.4)
        ax.set_xlim(0, 90)
        ax.set_xticks(range(0, 91, 30))
        ax.set_ylim(5, 55)
        ax.set_xlabel("Elevation (\u00b0)")
        ax.set_title(f"({'abc'[k]}) {PLACE_SHORT[o]}", loc="left")
    axs[0].set_ylabel(r"C/N$_0$ (dB-Hz)")
    dc = ts.BLUE if dev == "lc29h" else ts.VERMILLION
    legend_below(fig, [Line2D([], [], color=C_REF, lw=1.2, label="Outdoor: median"),
                       Patch(facecolor=C_REF, alpha=0.25, edgecolor="none", label="Outdoor: interquartile range"),
                       Line2D([], [], color=dc, lw=1.4, label="Indoor: median"),
                       Line2D([], [], ls="none", marker="o", ms=2.5, color=dc, alpha=0.5, mec="none",
                              label="Indoor: observations")], ncol=4)
    return fig


def fig_skyplot(D, dev):
    fig = plt.figure(figsize=ts.size(W, 7.0))
    gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 0.06])
    norm = Normalize(0, 35)
    cmap = plt.get_cmap("viridis_r")
    for k, o in enumerate(PLACES):
        ax = fig.add_subplot(gs[0, k], projection="polar")
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)
        ax.set_rlim(90, 0)
        ax.set_rticks([60, 30])
        ax.set_yticklabels([])
        ax.set_xticks(np.radians(range(0, 360, 90)))
        ax.set_xticklabels(["N", "E", "S", "W"])
        ax.tick_params(pad=1)
        ax.grid(True, color="#D0D0D0", lw=0.4, ls=":")
        q = D[(D.dev == dev) & (D.odc == o)].dropna(subset=["tl", "az"])
        g = q.groupby("sat").agg(el=("el", "median"), az=("az", "median"), tl=("tl", "median"), n=("tl", "size"))
        g = g[g.n >= 30]
        if o in WINDOW_AZ:
            az, lab = WINDOW_AZ[o]
            ax.bar(np.radians(az), 90, width=np.radians(60), bottom=0, color=ts.YELLOW, alpha=0.25,
                   edgecolor="none", zorder=0)
            ax.text(np.radians(az + 30), 12, lab, ha="center", va="center", fontsize=ts.FONT_PT - 2.5,
                    bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.8), zorder=4)
        sc = ax.scatter(np.radians(g.az), g.el, c=g.tl, cmap=cmap, norm=norm, s=16, edgecolors=ts.BLACK,
                        linewidths=0.3, zorder=3)
        ax.set_title(f"({'abc'[k]}) {PLACE_SHORT[o]}", loc="left", pad=12)
    cax = fig.add_subplot(gs[0, 3])
    cb = fig.colorbar(sc, cax=cax)
    cb.set_label("Median attenuation (dB)")
    cb.outline.set_linewidth(0.6)
    return fig


def fig_time(D, dev):
    q0 = D[(D.dev == dev) & D.sig.isin(L1_BAND[dev])].copy()
    t_ref_end = sek(ODC[0][4])
    seg = {"ref": (t_ref_end - 600, t_ref_end)}
    for o, _, _, a, b in ODC[1:]:
        seg[o] = (sek(a), sek(b))
    q0 = q0[[seg[o][0] <= t <= seg[o][1] for o, t in zip(q0.odc, q0.t)]]
    odcs = ["ref"] + PLACES
    common = set.intersection(*[set(q0[q0.odc == o].sat) for o in odcs])
    q0 = q0[q0.sat.isin(common)]

    q0["min"] = (q0.t - [seg[o][0] for o in q0.odc]) // 60
    m = q0.groupby(["odc", "sat", "min"]).agg(cn0=("cn0", "median"), el=("el", "median")).reset_index()
    elsat = m.groupby("sat").el.median()
    norm = Normalize(0, 90)
    cmap = plt.get_cmap("viridis")
    fig, axs = plt.subplots(1, 4, figsize=ts.size(W, 6.6), sharey=True)
    for k, (ax, o) in enumerate(zip(axs, odcs)):
        qq = m[m.odc == o]
        for s in sorted(common):
            r = qq[qq.sat == s].sort_values("min")
            ax.plot(r["min"] + 0.5, r.cn0, color=cmap(norm(elsat[s])), lw=0.9, marker="o", ms=2.0)
        med = qq.groupby("min").cn0.median()
        ax.plot(med.index + 0.5, med.values, color=ts.BLACK, lw=1.8)
        ax.set_xlim(0, 10)
        ax.set_xticks([0, 5, 10])
        ax.set_xlabel("Minute of segment")
        ax.set_title(f"({'abcd'[k]}) {PLACE_SHORT[o]}", loc="left")
    axs[0].set_ylabel(r"C/N$_0$ (dB-Hz)")
    axs[0].set_ylim(5, 55)
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=axs, fraction=0.03, pad=0.02)
    cb.set_label("Median elevation (\u00b0)")
    cb.outline.set_linewidth(0.6)
    legend_below(fig, [Line2D([], [], color=ts.BLACK, lw=1.8, label="Median of the satellites"),
                       Line2D([], [], color=cmap(0.6), lw=0.9, marker="o", ms=2.0,
                              label=f"One satellite ({len(common)} tracked in all segments)")])
    return fig, len(common)


def main():
    ap = argparse.ArgumentParser(description="Goal 2: C/N0 drop indoors (series 03.10), thesis style.")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--out", default=os.path.join(paths.wyniki("rysunki_pracy"), "figures"))
    ap.add_argument("--format", choices=("both", "pdf", "png"), default="both")
    ap.add_argument("--dpi", type=int, default=300)
    a = ap.parse_args()
    fmts = ("pdf", "png") if a.format == "both" else (a.format,)
    ts.apply()
    print("reading raw data of series 03.10 ...")
    D = load(a.root)
    attenuation(D)
    T = table_signals(D)
    reg = regression(T, a.root)
    print(reg)
    out = os.path.join(a.out, "goal2")
    lines = ["# Goal 2 - C/N0 indoors (figures_goal2.py)", "", reg, ""]
    for dev in ("lc29h", "pixel"):
        print(f"[{DEVNAME[dev]}]")
        fig, ni = fig_signal(D, T, dev)
        ts.save(fig, os.path.join(out, f"c2_attenuation_signal_{dev}"), formats=fmts, dpi=a.dpi)
        fig, eb = fig_elevation_atten(D, dev)
        ts.save(fig, os.path.join(out, f"c2_attenuation_elevation_{dev}"), formats=fmts, dpi=a.dpi)
        ts.save(fig_elevation_share(D, T, dev), os.path.join(out, f"c2_elevation_share_{dev}"), formats=fmts,
                dpi=a.dpi)
        ts.save(fig_cn0_elev(D, dev), os.path.join(out, f"c2_cn0_elevation_{dev}"), formats=fmts, dpi=a.dpi)
        ts.save(fig_skyplot(D, dev), os.path.join(out, f"c2_skyplot_{dev}"), formats=fmts, dpi=a.dpi)
        fig, ncom = fig_time(D, dev)
        ts.save(fig, os.path.join(out, f"c2_cn0_time_{dev}"), formats=fmts, dpi=a.dpi)
        nm = DEVNAME[dev]
        lines += [f"## {nm}", "",
                  f"- `goal2/c2_attenuation_signal_{dev}`: Attenuation of the GNSS signals inside building 1 "
                  f"({nm}), per system and frequency band: median (bar) and interquartile range. Attenuation = "
                  f"outdoor reference curve of C/N0 versus elevation minus C/N0 indoors. n/i - not interpreted "
                  f"(more than {POZA_MAX:.0f}% of observations outside the reference curve): "
                  + (", ".join(f"{PLACE_SHORT[o]} {g} ({p:.0f}%)" for o, g, p in ni) or "none") + ".",
                  f"- `goal2/c2_attenuation_elevation_{dev}`: Attenuation versus elevation of the satellite ({nm}). "
                  "Low bands are truncated by the tracking threshold (strongly attenuated low satellites are lost, "
                  "not measured); compare 40-60 vs 60-90 deg. Medians: "
                  + "; ".join(f"{PLACE_SHORT[r['odc']]} {r['band']} {r['med']:.0f} dB (n {r['n']})" for r in eb) + ".",
                  f"- `goal2/c2_elevation_share_{dev}`: Elevation distribution of the satellites tracked outdoors and "
                  f"indoors ({nm}); legend: mean number of satellites per epoch.",
                  f"- `goal2/c2_cn0_elevation_{dev}`: C/N0 versus elevation of the L1-band signals ({nm}): outdoor "
                  "reference (grey, median and interquartile range, 5 deg bins) and observations indoors.",
                  f"- `goal2/c2_skyplot_{dev}`: Sky plot of the satellites tracked indoors ({nm}), one dot per "
                  "satellite at its median position in the 10 min segment, colour = median attenuation. Shaded: "
                  "direction of the window (room SW, basement NE; inner room - direction not recorded).",
                  f"- `goal2/c2_cn0_time_{dev}`: C/N0 (L1 band, 1 min medians) of the {ncom} satellites tracked in "
                  f"all segments ({nm}); outdoor = last 10 min of the reference (19:44-19:54 GPS), then room "
                  "(20:52), inner room (21:29), basement (21:53). Colour = median elevation over the series; the "
                  "satellites move between segments, so part of the change is geometry.", ""]
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "captions_goal2.md"), "w", encoding="utf-8") as h:
        h.write("\n".join(lines) + "\n")
    print(f"\nDone: {out}")


if __name__ == "__main__":
    main()
