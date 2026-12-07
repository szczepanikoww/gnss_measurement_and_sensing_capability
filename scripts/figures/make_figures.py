import os
import subprocess
import sys

TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import make_figures_base as V
import thesis_style as ts
import numpy as np
import matplotlib.pyplot as plt

V.VERSION = "3.3 (v2 2.4 + corrections + missing figures + CI)"
V.H_HI = 95
log, cap = V.log, V.cap


def run_external(rel, attr, out_dir, argv=(), patch=None, after=None):
    path = os.path.join(paths.CODE, os.path.basename(rel))
    if not os.path.isfile(path):
        log(f"  ERROR: {path} not found - step skipped")
        return False
    d, mod = os.path.dirname(path), os.path.splitext(os.path.basename(path))[0]
    os.makedirs(out_dir, exist_ok=True)
    code = (f"import sys; sys.path.insert(0, {d!r}); sys.path.append({TU!r}); import {mod} as m; "
            f"m.{attr} = {out_dir!r}; import external_style as Z; "
            + (f"Z.{patch}(m); " if patch else "")
            + f"sys.argv = {[os.path.basename(path), *argv]!r}; m.main(); "
            + (f"Z.{after}(m)" if after else ""))
    env = dict(os.environ, PYTHONIOENCODING="utf-8", OPENBLAS_NUM_THREADS="1", MPLBACKEND="Agg")
    log(f"  running {rel} {' '.join(argv)} (thesis style: {patch}) -> {out_dir}")
    p = subprocess.Popen([sys.executable, "-c", code], cwd=d, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
    for line in p.stdout:
        log("    | " + line.rstrip())
    rc = p.wait()
    if rc:
        log(f"  ERROR: {rel} ended with code {rc} (see the lines above)")
    n = len([f for f in os.listdir(out_dir) if f.lower().endswith(".pdf")])
    log(f"  {rel}: {n} PDF in {out_dir}")
    return rc == 0


def step_goal2():
    FT = V._ft()

    def c2_attenuation():
        t = FT.read(FT.P(*FT.C2, "tlumienie.csv"))
        t = t[t.sygnal == "RAZEM"].drop_duplicates(["odcinek", "urzadzenie"]).set_index(["odcinek", "urzadzenie"])
        fig, ax = plt.subplots(figsize=ts.size(9.0, 6.4))
        ser = [[t.loc[(m, u), "tl_med"] for m, _ in FT.PLACES] for u in ("lc29h", "pixel")]
        FT.bars(ax, [m[1] for m in FT.PLACES], ser, [V.C_LC, V.C_PX], values=True)
        ax.set_ylabel("Attenuation (dB)")
        ax.set_ylim(0, 25)
        FT.legend_below(fig, [FT.h_patch(V.C_LC, "LC29H"), FT.h_patch(V.C_PX, "Pixel 8 Pro")])
        return fig

    for f in FT.FIGS:
        if f["name"] == "c2_attenuation":
            f["fn"] = c2_attenuation
            f["caption"] = ("Median attenuation of the GNSS signals inside building 1 relative to the outdoor "
                            "curve of C/N0 versus elevation. Room: 1.2 m from the window; inner room: 5 m from "
                            "the window. The median mixes signals of different paths: LC29H in the inner "
                            "room 0 dB below 20 deg of elevation and 28 dB above 40 deg "
                            "(c2_attenuation_elevation_lc29h); signals attenuated below the tracking "
                            "threshold are lost, not measured.")
    V.step_goal2()


def step_matrices():
    out = os.path.join(V.OUT, "gestures", "confusion_matrices")
    run_external("gesty_nowy_dzien/confusion_matrices_percent.py", "WYN", out,
                 ["--zestawy", "pierwsze", "1511", "--metody", "podnosna", "gpsense", "--ang", "--dpi", str(V.DPI)],
                 patch="patch_macierze", after="koniec_macierze")
    cap("gestures", "confusion_matrices/macierze_<set>_<method> (2 x 2) and macierz_<set>_<method>_<place>_<device>",
        "Confusion matrices of 8 gestures. Cell: share of repetitions of the true gesture classified as the "
        "predicted one (%); a row can sum to less than 100 when some repetitions got no decision. Set 'pierwsze': "
        "indoor 17.10 and outdoor 24.10, trained and tested within the day; set '1511': test on 15.11, trained on "
        "all other sessions (the tested session never in training). Method 'podnosna' = signal = subcarrier; "
        "'gpsense' = GPSense 1:1. Chance 12.5%. Accuracy and n of every panel: captions_matrices.md.",
        ["skrypty/gesty_nowy_dzien/confusion_matrices_percent.py v1.3 (numbers unchanged); look: external_style.py"])


def step_breathing_rate():
    out = os.path.join(V.OUT, "breathing", "rate_1511")
    run_external("oddech_nowy_dzien/breathing_rate_per_satellite.py", "OUT", out, patch="patch_czestosc")
    cap("breathing", "rate_1511/widmo_<session>_<stage>",
        "Breathing rate without training, test day 15.11 (person seated 0.5 m from the antennas), one figure "
        "per paced stage of about 90 s: (a) LC29H, (b) Pixel 8 Pro. Black: whitened combined spectrum of all "
        "signals (left axis); triangle: estimated rate; green dashed: paced rate; thin lines (right axis): "
        "whitened spectra of single signals (satellite x band), orange when the peak lies within 1 min^-1 of the "
        "paced rate; shaded: search band. podsumowanie: share of signals whose peak lies within 1 min^-1 of the "
        "rate, paced stages versus stages without a paced rhythm (mean of 2 stages); dashed: random peak.",
        ["skrypty/oddech_nowy_dzien/breathing_rate_per_satellite.py v1.1 (numbers unchanged); look: external_style.py"])


def step_breathing_gpsense():
    out = os.path.join(V.OUT, "breathing", "gpsense_1511")
    run_external("oddech_nowy_dzien/gpsense_breathing_spectrum.py", "OUT", out, patch="patch_gpsense")
    cap("breathing", "gpsense_1511/gpsense_<session>_<stage>",
        "Reproduced GPSense breathing chain (amplitude only) on the same stages of 15.11. (a), (c) waveform of "
        "the two sectors chosen by variance (spline 25 Hz, band 0.08-0.45 Hz), detected peaks and the inhale cues "
        "of the metronome; (b), (d) spectrum of the waveform, paced rate, rate counted from the peaks, and for "
        "comparison the combined spectrum of the blind-rate method (rescaled).",
        ["skrypty/oddech_nowy_dzien/gpsense_breathing_spectrum.py v1 (numbers unchanged); look: external_style.py"])


def step_setup():
    FS = V.load_module("m_figures_setup", os.path.join(TU, "figures_setup.py"))
    ts.apply()
    plt.rcParams["axes.grid"] = False
    out = os.path.join(V.OUT, "setup")
    for n in FS.FIGS:
        try:
            ts.save(FS.FIGS[n](), os.path.join(out, n), formats=V.FMTS, dpi=V.DPI)
            log(f"  [setup] {n} (width {ts.TEXTWIDTH_CM:g} cm)")
        except Exception as e:
            log(f"  ERROR {n}: {type(e).__name__}: {e}")
            plt.close("all")
    open(os.path.join(out, "captions_setup.md"), "w", encoding="utf-8").write(FS.CAPTIONS)


def _whisk(ax, x, v, lo, hi):
    if np.isfinite(lo) and np.isfinite(hi):
        ax.plot([x, x], [lo, hi], color=ts.BLACK, lw=0.8, zorder=5)


def _ci():
    import ci_sensing as CI
    return CI


def step_presence_counting():
    FT, CI = V._ft(), _ci()
    P = {(r["device"], r["key"]): r for r in CI.presence(FT, V.ROOT)}
    C = {(r["key"], r["device"], r["item"]): r for r in CI.counting(FT, V.ROOT)}

    def p3_best():
        fig, ax = plt.subplots(figsize=ts.size(V.W, 6.4))
        ser = [[P[(u, e)]["value"] for e in FT.STAGES] for u in ("LC29H", "Pixel")]
        x, _ = FT.bars(ax, [FT.STAGE[e] for e in FT.STAGES], ser, [V.C_LC, V.C_PX])
        for off, u in zip(FT.offsets(2), ("LC29H", "Pixel")):
            for xi, e in zip(x, FT.STAGES):
                r = P[(u, e)]
                _whisk(ax, xi + off, r["value"], r["lo"], r["hi"])
        ax.axhline(0.5, color=ts.BLACK, lw=0.9, ls="--")
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("AUC")
        FT.legend_below(fig, [FT.h_patch(V.C_LC, "LC29H"), FT.h_patch(V.C_PX, "Pixel 8 Pro"),
                              FT.h_line("Chance (AUC 0.5)"), FT.h_line("95% confidence interval", ls="-", lw=0.8)])
        return fig

    def n1_wifi():
        fig, axs = plt.subplots(1, 2, figsize=ts.size(V.W, 6.4), sharey=True)
        items = ("number of persons", "time control")
        for k, (ax, (ses, name, ch)) in enumerate(zip(axs, (("b", "Indoor, 1 / 2 / 3 persons (blocks)", 100 / 3),
                                                             ("b2", "Outdoor, 1 / 2 persons (random)", 50)))):
            ser = [[100 * C[(ses, u, it)]["value"] for it in items] for u in ("LC29H", "Pixel")]
            x, _ = FT.bars(ax, ["Number of\npersons", "Time control"], ser, [V.C_LC, V.C_PX], width=0.6)
            for off, u in zip(FT.offsets(2, 0.6), ("LC29H", "Pixel")):
                for xi, it in zip(x, items):
                    r = C[(ses, u, it)]
                    _whisk(ax, xi + off, 100 * r["value"], 100 * r["lo"], 100 * r["hi"])
            FT.chance(ax, x, ch, half=0.36)
            FT.pct_axis(ax)
            FT.title(ax, k, name)
        axs[0].set_ylabel("Accuracy (%)")
        FT.legend_below(fig, [FT.h_patch(V.C_LC, "LC29H"), FT.h_patch(V.C_PX, "Pixel 8 Pro"), FT.h_line("Chance level"),
                              FT.h_line("95% confidence interval", ls="-", lw=0.8)])
        return fig

    add = (" Whiskers: 95% confidence interval ({}); numbers and the numbers of trials in tables/t3_sensing_ci.md.")
    for f in FT.FIGS:
        if f["name"] == "p3_best_method":
            f["fn"] = p3_best
            f["caption"] = f["caption"].replace(", numbers above the bars = detected / repetitions", "") + add.format(
                "Hanley-McNeil; 6 events per stage")
        if f["name"] == "n1_wifi_sensing":
            f["fn"] = n1_wifi
            f["caption"] = f["caption"] + add.format("Wilson; 15 events indoors, 10 outdoors")
    V.run_registry(FT, ["p3_best_method", "n1_wifi_sensing"])


def step_ci():
    FT, CI = V._ft(), _ci()
    T = CI.build(FT, V.ROOT, V.OUT)
    log(f"  [ci] {len(T)} rows -> tables/t3_sensing_ci.(csv|md)")
    for sec, g in T.groupby("section", sort=False):
        inside = int(((g.lo <= g.chance) & (g.hi >= g.chance)).sum())
        log(f"    {sec}: {len(g)} rows, CI contains the chance level in {inside}")
    q = T[T.section == "gestures, 8 classes, another day"]
    days = [d for d in ("Indoor 13.11", "Indoor 14.11", "Indoor 15.11", "Outdoor 14.11", "Outdoor 15.11") if d in set(q.place)]
    fig, axs = plt.subplots(1, 2, figsize=ts.size(V.W, 6.6), sharey=True)
    for k, (ax, met) in enumerate(zip(axs, ("signal = subcarrier", "GPSense 1:1"))):
        get = lambda u, d: q[(q.device == u) & (q.place == d) & (q["item"] == met)]
        ser = [[100 * get(u, d).value.iloc[0] if len(get(u, d)) else np.nan for d in days] for u in ("LC29H", "Pixel")]
        x, _ = FT.bars(ax, [d.replace(" ", "\n") for d in days], ser, [V.C_LC, V.C_PX])
        for off, u in zip(FT.offsets(2), ("LC29H", "Pixel")):
            for xi, d in zip(x, days):
                r = get(u, d)
                if len(r):
                    _whisk(ax, xi + off, 100 * r.value.iloc[0], 100 * r.lo.iloc[0], 100 * r.hi.iloc[0])
        ax.axhline(12.5, color=ts.BLACK, lw=0.9, ls="--")
        ax.set_ylim(0, 65)
        FT.title(ax, k, "Signal = subcarrier" if k == 0 else "GPSense 1:1")
    axs[0].set_ylabel("Accuracy (%)")
    FT.legend_below(fig, [FT.h_patch(V.C_LC, "LC29H"), FT.h_patch(V.C_PX, "Pixel 8 Pro"), FT.h_line("Chance (12.5%)"),
                          FT.h_line("95% confidence interval", ls="-", lw=0.8)])
    V.save(fig, "gestures", "g6_transfer_accuracy")
    cap("gestures", "g6_transfer_accuracy",
        "Recognition of 8 gestures on a day that was not used for training (training: all other sessions): "
        "(a) signal = subcarrier, (b) reproduced GPSense. Whiskers: 95% Wilson interval (n = 80 on 13.11, 120 "
        "otherwise; repetitions of a session treated as independent). GPSense: mean over 10 templates.",
        ["gesty_nowy_dzien/wyniki_3metody (13.11, training B), wyniki_1411, wyniki_1511 (training S3) / wyniki.csv"])


G1_CDF = [("rtk", "LC29H live RTK, Fix epochs", ts.BLUE), ("rtk_all", "LC29H live RTK, all epochs", ts.SKY),
          ("lc_ppk_all", "LC29H PPK (RTKLIB), all epochs", ts.GREEN), ("fw", "Pixel 8 Pro chipset fix", ts.VERMILLION),
          ("px_ppk35", "Pixel 8 Pro PPK (RTKLIB), mask 35", ts.ORANGE),
          ("px_spp35", "Pixel 8 Pro SPP (RTKLIB), mask 35", ts.PURPLE)]
G1_TAB = ["rtk", "rtk_all", "lc_ppk_fix", "lc_ppk_all", "fw", "px_ppk35", "px_ppk40", "px_spp35", "px_spp40"]


def _block_ci(h, fun, block=60, n=500, seed=1):
    rng = np.random.default_rng(seed)
    nb = max(len(h) // block, 1)
    if len(h) <= block:
        return np.nan, np.nan
    v = []
    for _ in range(n):
        st = rng.integers(0, len(h) - block + 1, nb)
        v.append(fun(np.concatenate([h[a:a + block] for a in st])))
    return tuple(np.percentile(v, [2.5, 97.5]))


def step_goal1_cdf():
    FS = V._fsc()
    V.G1_SOL.setdefault("rtk_all", ("rtk_{day}.pos", "all", "lc29h", "LC29H, live RTK, all epochs"))
    data = V._g1_load(FS)
    H = {}
    for s in data:
        for key in dict.fromkeys(G1_TAB + [k for k, _, _ in G1_CDF]):
            pts, path, info = V._g1_points(FS, s, key)
            if pts is None or len(pts) < 10:
                log(f"  [goal1_cdf] {key} {s['name']}: MISSING {path}")
                continue
            e, n = FS.en(pts, *s["ref"])
            H[(s["name"], key)] = (np.hypot(e, n), info[0])
    fig, axs = plt.subplots(1, len(data), figsize=ts.size(V.W, 7.6), sharey=True)
    for k, (ax, s) in enumerate(zip(axs, data)):
        for key, lab, col in G1_CDF:
            if (s["name"], key) in H:
                h = np.sort(H[(s["name"], key)][0])
                ax.plot(np.maximum(h, 1e-3), 100 * np.arange(1, len(h) + 1) / len(h), color=col, lw=1.2)
        ax.axvline(0.1, color=ts.GREY, lw=0.7, ls="--")
        ax.set_xscale("log")
        ax.set_xlim(0.003, 200)
        ax.set_xticks([0.01, 0.1, 1, 10, 100])
        ax.set_xticklabels(["0.01", "0.1", "1", "10", "100"])
        ax.set_ylim(0, 100)
        ax.set_xlabel("Horizontal error (m)")
        FS.title(ax, k, s["name"])
    axs[0].set_ylabel("Epochs with error below (%)")
    fig.legend(handles=[V.Line2D([], [], color=c, lw=1.2, label=lab) for _, lab, c in G1_CDF]
               + [V.Line2D([], [], color=ts.GREY, lw=0.7, ls="--", label="10 cm")], loc="outside lower center", ncol=2)
    V.save(fig, "goal1", "c1_cdf")
    cap("goal1", "c1_cdf",
        "Cumulative distribution of the horizontal error of all position solutions: (a) urban area (06.10, "
        "reference = ground truth), (b) open sky (03.10, reference = median of the live RTK Fix of the session, "
        "i.e. precision for the LC29H). Numbers with confidence intervals: tables/t1_accuracy.md.",
        ["dane/malina_0211/sesje/<session>/*.pos (the same files as c1_scatter_*)"])
    rows = []
    for (place, key), (h, share) in H.items():
        r = dict(place=place, solution=V.G1_SOL[key][3], n=len(h), share_of_epochs=round(100 * share, 1))
        for name, fun in (("H50_m", np.median), ("H95_m", lambda x: np.percentile(x, 95)), ("mean_m", np.mean),
                          ("below_10cm_pct", lambda x: 100 * np.mean(x < 0.1))):
            lo, hi = _block_ci(h, fun)
            r[name], r[name + "_lo"], r[name + "_hi"] = float(fun(h)), lo, hi
        rows.append(r)
    T = V.pd.DataFrame(rows)
    out = os.path.join(V.OUT, "tables")
    os.makedirs(out, exist_ok=True)
    T.to_csv(os.path.join(out, "t1_accuracy.csv"), index=False, encoding="utf-8-sig")
    f = lambda v: FS.fmt_len(v) if np.isfinite(v) else "-"
    L = ["# Table: horizontal error (make_figures.py, step goal1_cdf)\n",
         "95% confidence intervals in brackets: moving-block bootstrap, 60 s blocks, 500 resamples. The mean is "
         "given because the guidelines ask for it; it is dominated by outliers, the percentiles are the result.\n",
         "| Place | Solution | Epochs (share) | H50 | H95 | Mean | < 10 cm |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['place']} | {r['solution']} | {r['n']} ({r['share_of_epochs']:.0f}%) | "
                 f"{f(r['H50_m'])} ({f(r['H50_m_lo'])}-{f(r['H50_m_hi'])}) | "
                 f"{f(r['H95_m'])} ({f(r['H95_m_lo'])}-{f(r['H95_m_hi'])}) | "
                 f"{f(r['mean_m'])} ({f(r['mean_m_lo'])}-{f(r['mean_m_hi'])}) | "
                 f"{r['below_10cm_pct']:.1f}% ({r['below_10cm_pct_lo']:.1f}-{r['below_10cm_pct_hi']:.1f}) |")
    open(os.path.join(out, "t1_accuracy.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    for line in L[2:]:
        log("  " + line)


def step_dataflow():
    from matplotlib.patches import FancyBboxPatch
    ts.apply()
    fig = plt.figure(figsize=ts.size(V.W, 8.4), layout="none")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8.4)
    ax.axis("off")
    LC, PX, EXT, PROC = "#DCEBF6", "#FBE3D3", "#E6E6E6", "#FFFFFF"
    fs = ts.FONT_PT - 2
    bw, bh = 3.1, 1.4
    box = {"ntrip": (5.15, 7.55, EXT, "ASG-EUPOS NTRIP\nVRS, RTCM 3"),
           "lc": (1.65, 5.35, LC, "LC29H(DA)\nUART, 1 Hz"),
           "rpi": (5.15, 5.35, LC, "Raspberry Pi 3B+\nrtk_watch.py,\nsession_lc29h.py, pilot.py"),
           "raw": (8.65, 5.35, LC, "raw.bin, gga.csv,\ncue timestamps"),
           "base": (5.15, 3.15, EXT, "ASG-EUPOS POZGEO D\nvirtual base (RINEX)"),
           "rtklib": (8.65, 3.15, PROC, "RTKLIB\nconvbin, rnx2rtkp\n(SPP, PPK)"),
           "py": (12.35, 3.15, PROC, "Python analysis\nposition statistics,\nC/N0, carrier phase"),
           "px": (5.15, 0.95, PX, "Pixel 8 Pro\nGnssLogger"),
           "pxlog": (8.65, 0.95, PX, "raw measurements,\nRINEX, NMEA")}
    for cx, cy, fc, txt in box.values():
        ax.add_patch(FancyBboxPatch((cx - bw / 2, cy - bh / 2), bw, bh, boxstyle="round,pad=0,rounding_size=0.12",
                                    fc=fc, ec=ts.BLACK, lw=0.6))
        ax.text(cx, cy, txt, ha="center", va="center", fontsize=fs, linespacing=1.15)

    def edge(a, b, label="", both=False, dx=0.0, dy=0.0, ha="center"):
        (x0, y0), (x1, y1) = box[a][:2], box[b][:2]
        if abs(x1 - x0) < 0.1:
            p0, p1 = (x0, y0 - np.sign(y0 - y1) * bh / 2), (x1, y1 + np.sign(y0 - y1) * bh / 2)
        elif abs(y1 - y0) < 0.1:
            p0, p1 = (x0 + np.sign(x1 - x0) * bw / 2, y0), (x1 - np.sign(x1 - x0) * bw / 2, y1)
        else:
            p0, p1 = (x0 + np.sign(x1 - x0) * bw / 2, y0), (x1, y1 + np.sign(y0 - y1) * bh / 2)
        ax.annotate("", xy=p1, xytext=p0, arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=ts.BLACK,
                                                           lw=0.7, mutation_scale=7, shrinkA=0, shrinkB=0))
        if label:
            ax.text((p0[0] + p1[0]) / 2 + dx, (p0[1] + p1[1]) / 2 + dy, label, fontsize=fs - 1, ha=ha, va="center",
                    color=ts.GREY)

    edge("ntrip", "rpi", "corrections", dx=0.12, ha="left")
    edge("lc", "rpi", "", both=True)
    ax.text(1.65, 6.5, "to the Pi: NMEA, RTCM 3 MSM7\nto the module: corrections", fontsize=fs - 1, ha="center",
            va="center", color=ts.GREY)
    edge("rpi", "raw")
    edge("raw", "rtklib")
    edge("raw", "py")
    edge("base", "rtklib")
    edge("rtklib", "py", ".pos", dy=0.18)
    edge("px", "pxlog")
    edge("pxlog", "rtklib", "adb", dx=0.12, ha="left")
    edge("pxlog", "py")
    ax.text(1.65, 4.25, "position on board:\nSPP, SBAS, RTK", fontsize=fs - 1, ha="center", va="center", color=ts.GREY)
    ax.text(1.65, 0.95, "position on board\n(chipset fix)", fontsize=fs - 1, ha="center", va="center", color=ts.GREY)
    V.save(fig, "setup", "s0_data_flow")
    cap("setup", "s0_data_flow",
        "Measurement chain. LC29H(DA) on a Raspberry Pi 3B+: one process owns the serial port, sends the NTRIP "
        "corrections of ASG-EUPOS (mountpoint RTN4G_VRS_RTCM32) to the module (rtk_watch.py, client built into the "
        "script) and logs the whole output stream (NMEA and RTCM 3 MSM7 raw observations) to raw.bin; without RTK "
        "the stream is logged by session_lc29h.py; pilot.py prompts the gestures and stores the cue times. Pixel 8 "
        "Pro: GnssLogger, files copied with adb. Post-processing on a laptop: RTKLIB (convbin, rnx2rtkp) for SPP "
        "and PPK against the virtual base ordered from POZGEO D, and Python scripts for everything else.",
        ["rtk_watch.py, session_lc29h.py, pilot.py; session.log of 03.10 / 06.10 (port, mountpoint)"])


SESS = [
    ("malina_0211/sesje", ("20261003_185554", "20261004_085038", "20261005_081233", "20261006_084129"), "1 accuracy", None),
    ("malina_0211/sesje", ("20261003_204656", "20261003_212346", "20261003_214803"), "2 indoor reception", "building 1"),
    ("1710/malina", None, "3 sensing", None), ("2410/malina", None, "3 sensing", None),
    ("0111/malina", None, "3 sensing", None), ("1311/malina", None, "3 sensing", None),
    ("1411/malina", None, "3 sensing", None), ("1511/malina", None, "3 sensing", None)]
PROTO = {"a": "presence", "b": "counting 1/2/3", "b2": "counting 1/2", "e1": "sky survey", "d": "breathing",
         "d2": "breathing", "dseria": "breathing", "dseria90": "breathing", "g1": "gestures: wave L / R",
         "g2": "gestures: arm / knee up", "g3": "gestures: squat / stand up", "g4": "gestures: turn / walk"}


def step_sessions():
    import re
    rows = []
    for sub, only, goal, place in SESS:
        d = os.path.join(V.ROOT, "dane", *sub.split("/"))
        if not os.path.isdir(d):
            log(f"  [sessions] missing folder {d}")
            continue
        for name in sorted(os.listdir(d)):
            lg = os.path.join(d, name, "session.log")
            if not os.path.isfile(lg) or (only and not name.startswith(only)) or name.endswith("_test"):
                continue
            if not os.path.isfile(os.path.join(d, name, "raw.bin")):
                continue
            t = open(lg, encoding="utf-8", errors="replace").read()
            g = lambda pat: (re.search(pat, t) or [None, ""])[1].strip()
            dur = g(r"trwanie\s*:\s*([\d.]+)") or g(r"czas\s*:\s*(\d+)")
            ses = name.split("_", 2)[2]
            pl = place or ("room" if ses.startswith("sw-") else "garden" if ses.startswith("og-") else
                           "urban (Kraków)" if ses.startswith("krk") else "open sky")
            key = re.sub(r"^(sw|og)-", "", ses).split("_")[0]
            rows.append(dict(date=f"{name[6:8]}.{name[4:6]}.{name[:4]}", start_utc=g(r"start UTC\s*:\s*\S+\s+(\S+)"),
                             duration_min=round(float(dur) / 60, 1) if dur else np.nan, session=ses, place=pl,
                             goal=goal, protocol=PROTO.get(key, ""), rtk="VRS" if "korekty" in t else "-",
                             fix_share=g(r"udzial epok Fixed\s*:\s*([\d.]+%)"), note=g(r"uwaga\s*:\s*(.*)")))
    T = V.pd.DataFrame(rows)
    out = os.path.join(V.OUT, "tables")
    os.makedirs(out, exist_ok=True)
    T.to_csv(os.path.join(out, "t0_sessions.csv"), index=False, encoding="utf-8-sig")
    L = ["# Table: recording sessions used in the thesis (from session.log of the LC29H; step sessions)\n",
         "The Pixel 8 Pro was recorded in parallel in every session. Notes (column `note` of the CSV) are the "
         "author's remarks in Polish. Sessions without raw.bin and test sessions are left out.\n",
         "| Date | Start (UTC) | Min | Session | Place | Goal | Protocol | Corrections | RTK Fix |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['date']} | {r['start_utc']} | {r['duration_min']} | `{r['session']}` | {r['place']} | {r['goal']} | "
                 f"{r['protocol']} | {r['rtk']} | {r['fix_share'] or '-'} |")
    open(os.path.join(out, "t0_sessions.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    log(f"  [sessions] {len(rows)} sessions -> tables/t0_sessions.(csv|md)")


def step_gestures():
    FT = V._ft()
    GC = {"MACHNIJ_LEWA": "Wave L", "MACHNIJ_PRAWA": "Wave R", "PODNIES_REKE": "Arm up", "PODNIES_NOGE": "Knee up",
          "KUCNIJ": "Squat", "WSTAN": "Stand up", "OBROT": "Turn", "IDZ": "Walk"}

    A = {(r["place"].split()[0], r["device"], r["key"]): r for r in _ci().gestures_auc(V.ROOT)}

    def g1_wifi():
        d = FT.read(FT.P("gesty_podnosne", "wyniki_obrot", "wyniki_klasy.csv"))
        fig, axs = plt.subplots(2, 1, figsize=ts.size(V.W, 10.5), sharex=True)
        for k, (ax, (day, name)) in enumerate(zip(axs, ((2410, "Outdoor (random class order)"),
                                                         (1710, "Indoor (classes recorded in blocks)")))):
            q = d[d.dzien == day].set_index(["urz", "klasa"])
            g = lambda u, c, col: q.loc[(u, c), col] if (u, c) in q.index else np.nan
            x, _ = FT.bars(ax, list(GC.values()), [[g(u, c, "auc_in") for c in GC] for u in ("LC29H", "Pixel")],
                           [V.C_LC, V.C_PX])
            for off, u in zip(FT.offsets(2), ("LC29H", "Pixel")):
                ax.plot(x + off, [g(u, c, "auc_lv") for c in GC], ls="none", marker="x", color=ts.BLACK, ms=4.5,
                        mew=0.9)
            for off, u in zip(FT.offsets(2), ("LC29H", "Pixel")):
                for xi, c in zip(x, GC):
                    r = A.get((name.split()[0], u, c + "|auc_in"))
                    if r:
                        _whisk(ax, xi + off - 0.035, r["value"], r["lo"], r["hi"])
            ax.axhline(0.5, color=ts.BLACK, lw=0.9, ls="--")
            ax.set_ylim(0, 1.05)
            ax.set_ylabel("AUC")
            FT.title(ax, k, name)
        FT.legend_below(fig, [FT.h_patch(V.C_LC, "LC29H"), FT.h_patch(V.C_PX, "Pixel 8 Pro"),
                              FT.h_line("Chance (AUC 0.5)"), FT.h_mark("Level control"),
                              FT.h_line("95% CI", ls="-", lw=0.8)])
        return fig

    for f in FT.FIGS:
        if f["name"] == "g1_wifi_sensing":
            f["fn"] = g1_wifi
            f["sources"] = ["gesty_podnosne/wyniki_obrot/wyniki_klasy.csv (gestures_csi_rotation.py; auc_in, auc_lv)"]
            f["caption"] = f["caption"] + (" Eight classes: turns to the left and to the right form one class "
                                           "(Turn), as in the other gesture analyses. Whiskers: 95% confidence interval "
                                           "of the AUC (Hanley-McNeil).")
    V.step_gestures()


NEW = {"goal2": step_goal2, "gestures": step_gestures, "matrices": step_matrices, "breathing_rate": step_breathing_rate,
       "breathing_gpsense": step_breathing_gpsense}
V.STEPS = ([(k, NEW.get(k, f)) for k, f in V.STEPS]
           + [("setup", step_setup), ("goal1_cdf", step_goal1_cdf), ("presence_counting", step_presence_counting),
              ("dataflow", step_dataflow), ("sessions", step_sessions), ("ci", step_ci)])

if __name__ == "__main__":
    V.main()
