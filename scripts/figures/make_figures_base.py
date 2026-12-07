import argparse
import importlib.util
import os
import subprocess
import sys
import time
import traceback

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Circle

TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import thesis_style as ts

VERSION = "2.4"
W = ts.TEXTWIDTH_CM
C_LC, C_PX, C_CTRL = ts.BLUE, ts.VERMILLION, ts.GREY
DEVCOL = {"LC29H": C_LC, "Pixel": C_PX}
DEVNAME = {"LC29H": "LC29H", "Pixel": "Pixel 8 Pro"}
MIN1 = r"min$^{-1}$"
ROOT = paths.inz_root()
OUT = None
H_HI = 90
LOG, CAPS = [], []


def log(s=""):
    print(s, flush=True)
    LOG.append(s)


def cap(group, name, text, sources):
    CAPS.append((group, name, text, sources))


class _PathProxy:
    def __getattr__(self, n):
        return getattr(os.path, n)

    @staticmethod
    def join(*a):
        p = os.path.join(*a)
        if len(a) > 1 and os.path.normcase(os.path.normpath(str(a[0]))) == os.path.normcase(os.path.normpath(ROOT)) \
                and not os.path.exists(p):
            for sub in ("skrypty", "dane", "wyniki"):
                q = os.path.join(a[0], sub, *a[1:])
                if os.path.exists(q):
                    return q
        return p


class _OsProxy:
    path = _PathProxy()

    def __getattr__(self, n):
        return getattr(os, n)


def patch(mod):
    mod.os = _OsProxy()
    if hasattr(mod, "ROOT"):
        mod.ROOT = ROOT
    return mod


def load_module(name, path):
    d = os.path.dirname(path)
    sys.path.insert(0, d)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def save(fig, group, name):
    ts.save(fig, os.path.join(OUT, group, name), formats=FMTS, dpi=DPI)


def _ft():
    m = sys.modules.get("ft_thesis") or load_module("ft_thesis", os.path.join(TU, "figures_thesis.py"))
    return patch(m)


def _fs():
    m = sys.modules.get("fs_signals") or load_module("fs_signals", os.path.join(TU, "figures_signals.py"))
    return patch(m)


def _fsc():
    m = sys.modules.get("m_figures_scatter") or load_module("m_figures_scatter", os.path.join(TU, "figures_scatter.py"))
    return patch(m)


def run_registry(mod, names):
    reg = {f["name"]: f for f in mod.FIGS}
    for n in names:
        f = reg[n]
        log(f"  [{f['group']}] {n}")
        try:
            save(f["fn"](), f["group"], n)
            cap(f["group"], n, f["caption"], f["sources"])
        except Exception:
            log(f"  ERROR {n}:\n" + traceback.format_exc(limit=3))
            plt.close("all")


def run_main(script, extra=()):
    mod = patch(load_module("m_" + script[:-3], os.path.join(TU, script)))
    argv = sys.argv
    sys.argv = [script, "--root", ROOT, "--out", OUT, "--format", FORMAT, "--dpi", str(DPI), *extra]
    try:
        mod.main()
    finally:
        sys.argv = argv


def run_external(rel, attr, out_dir, argv=()):
    path = os.path.join(paths.CODE, os.path.basename(rel))
    if not os.path.isfile(path):
        log(f"  ERROR: {path} not found - step skipped")
        return False
    d, mod = os.path.dirname(path), os.path.splitext(os.path.basename(path))[0]
    os.makedirs(out_dir, exist_ok=True)
    code = (f"import sys; sys.path.insert(0, {d!r}); import {mod} as m; m.{attr} = {out_dir!r}; "
            f"sys.argv = {[os.path.basename(path), *argv]!r}; m.main()")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", OPENBLAS_NUM_THREADS="1", MPLBACKEND="Agg")
    log(f"  running {rel} {' '.join(argv)} -> {out_dir}")
    p = subprocess.Popen([sys.executable, "-c", code], cwd=d, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
    for line in p.stdout:
        log("    | " + line.rstrip())
    rc = p.wait()
    if rc:
        log(f"  ERROR: {rel} ended with code {rc} (see the lines above)")
    n = len([f for f in os.listdir(out_dir) if f.lower().endswith(".png")])
    log(f"  {rel}: {n} PNG in {out_dir}")
    return rc == 0


G1_SESS = [("Urban area", "20261006_084129_krk-5h-vrs-pixel-2", "0610", "krk"),
           ("Open sky", "20261003_185554_rown-vrs-pixel-statyw", "0310", None)]
# Frame half-width [m] set by hand instead of the 3 x H50 rule: (solution key, session day) -> half-width
G1_FRAME = {("fw", "0310"): 2.0}


G1_SOL = {
    "rtk":        ("rtk_{day}.pos",              "fix", "lc29h", "LC29H, live RTK (firmware, ASG-EUPOS VRS), Fix epochs"),
    "lc_ppk_fix": ("diag/ppk_f9p_251.pos",       "fix", "lc29h", "LC29H, PPK in RTKLIB (VRS base), Fix epochs"),
    "lc_ppk_all": ("diag/ppk_f9p_251.pos",       "all", "lc29h", "LC29H, PPK in RTKLIB (VRS base), all epochs"),
    "fw":         ("pixel/fw_{day}.pos",         "all", "pixel", "Pixel 8 Pro, chipset fix"),
    "px_ppk35":   ("pixel/ppk_px35_{day}.pos",   "all", "pixel", "Pixel 8 Pro, PPK in RTKLIB, C/N0 mask 35 dB-Hz"),
    "px_ppk40":   ("pixel/ppk_px40_{day}.pos",   "all", "pixel", "Pixel 8 Pro, PPK in RTKLIB, C/N0 mask 40 dB-Hz"),
    "px_spp35":   ("pixel/spp35_{day}.pos",      "all", "pixel", "Pixel 8 Pro, SPP in RTKLIB, C/N0 mask 35 dB-Hz"),
    "px_spp40":   ("pixel/spp40_{day}.pos",      "all", "pixel", "Pixel 8 Pro, SPP in RTKLIB, C/N0 mask 40 dB-Hz"),
}
G1_FIGS = [
    ("c1_scatter_lc29h", "rtk"), ("c1_scatter_pixel", "fw"),
    ("c1_scatter_lc29h_rtklib_ppk_fix", "lc_ppk_fix"), ("c1_scatter_lc29h_rtklib_ppk_all", "lc_ppk_all"),
    ("c1_scatter_pixel_rtklib_ppk35", "px_ppk35"), ("c1_scatter_pixel_rtklib_ppk40", "px_ppk40"),
    ("c1_scatter_pixel_rtklib_spp35", "px_spp35"), ("c1_scatter_pixel_rtklib_spp40", "px_spp40"),
]
G1_LEG = {"rtk": "LC29H live RTK, Fix epoch", "lc_ppk_fix": "LC29H PPK (RTKLIB), Fix epoch",
          "lc_ppk_all": "LC29H PPK (RTKLIB), epoch", "fw": "Pixel 8 Pro chipset fix",
          "px_ppk35": "Pixel 8 Pro PPK (RTKLIB), mask 35", "px_ppk40": "Pixel 8 Pro PPK (RTKLIB), mask 40",
          "px_spp35": "Pixel 8 Pro SPP (RTKLIB), mask 35", "px_spp40": "Pixel 8 Pro SPP (RTKLIB), mask 40"}
G1_QNAME = {1: "Fix", 2: "Float", 3: "SBAS", 4: "DGPS", 5: "Single", 6: "PPP"}


def _g1_load(FS):
    S = _PathProxy.join(ROOT, "malina_0211", "sesje")
    out = []
    for name, d, day, ref in G1_SESS:
        rtk = FS.read_pos(os.path.join(S, d, f"rtk_{day}.pos"))
        fix = rtk[rtk[:, 2] == 1]
        if len(fix) < 10:
            raise ValueError(f"{name}: only {len(fix)} RTK Fix epochs")
        ref = FS.GT_KRK if ref == "krk" else (float(np.median(fix[:, 0])), float(np.median(fix[:, 1])))
        out.append(dict(name=name, dir=os.path.join(S, d), ref=ref, day=day))
    return out


def _g1_points(FS, s, key):
    rel, ep, _, _ = G1_SOL[key]
    path = os.path.join(s["dir"], *rel.format(day=s["day"]).split("/"))
    if not os.path.isfile(path):
        return None, path, None
    a = FS.read_pos(path)
    if not len(a):
        return None, path, None
    sel = a[a[:, 2] == 1] if ep == "fix" else a
    return sel, path, (len(sel) / len(a), {int(q): float(np.mean(a[:, 2] == q)) for q in np.unique(a[:, 2])})


def _g1_fig(FS, data, key):
    rel, ep, dev, desc = G1_SOL[key]
    col = C_LC if dev == "lc29h" else C_PX
    fig, axs = plt.subplots(1, len(data), figsize=ts.size(W, 9.0))
    units = []
    for k, (ax, s) in enumerate(zip(axs, data)):
        pts, path, info = _g1_points(FS, s, key)
        FS.title(ax, k, s["name"])
        if pts is None or len(pts) < 10:
            ax.text(0.5, 0.5, "RTKLIB solution\nnot computed yet",
                    transform=ax.transAxes, ha="center", va="center", fontsize=ts.FONT_PT - 1, color=ts.GREY)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_aspect("equal", adjustable="box")
            log(f"  [goal1] {key} {s['name']} ({s['day']}): MISSING {path}")
            units.append(None)
            continue
        e, n = FS.en(pts, *s["ref"])
        h = np.hypot(e, n)
        h50, hhi = np.percentile(h, [50, H_HI])
        half = G1_FRAME.get((key, s["day"]), FS.nice_up(FS.ZOOM_K * h50))
        sc, unit = (100.0, "cm") if half < 1.0 else (1.0, "m")
        units.append(unit)
        keep = (np.abs(e) <= half) & (np.abs(n) <= half)
        ax.scatter(e[keep] * sc, n[keep] * sc, s=2.0, color=col, alpha=0.35, lw=0, rasterized=True, zorder=3)

        ax.add_patch(Circle((0, 0), h50 * sc, fill=False, ec=ts.BLACK, lw=0.8, ls="-", zorder=4))
        ax.plot(0, 0, marker="+", color=ts.BLACK, ms=7, mew=1.0, zorder=5)
        FS.square(ax, half * sc, unit)
        ax.set_xlabel(f"East ({unit})\nH50 {FS.fmt_len(h50)}, H{H_HI:g} {FS.fmt_len(hhi)}")
        ax.set_ylabel(f"North ({unit})")
        share, qs = info
        log(f"  [goal1] {key} {s['name']} ({s['day']}): {os.path.basename(path)}; n {len(h)} "
            f"({100 * share:.1f}% of the file; Q: " + ", ".join(f"{G1_QNAME.get(q, q)} {100 * v:.1f}%" for q, v in qs.items())
            + f"); H50 {FS.fmt_len(h50)}, H{H_HI:g} {FS.fmt_len(hhi)}, H95 {FS.fmt_len(np.percentile(h, 95))}, "
            f"< 10 cm {100 * np.mean(h < 0.1):.1f}%; frame +-{FS.fmt_len(half)}, not drawn {int((~keep).sum())} "
            f"({100 * (1 - keep.mean()):.1f}%)")
    lab = G1_LEG[key]
    FS.legend_below(fig, [(FS.dot(col, "", alpha=0.6), lab),
                          (Line2D([], [], color=ts.BLACK, lw=0.8), "H50"),
                          (Line2D([], [], ls="none", marker="+", color=ts.BLACK, ms=7, mew=1.0), "Reference")])
    return fig


def step_goal1():
    FS = _fsc()
    data = _g1_load(FS)
    ref_txt = ("(a) urban area (Kraków, next to an apartment block; 06.10), reference = ground truth; (b) open "
               "sky (03.10), reference = median of the live RTK Fix of the session (precision)")
    rule = (f"Zoom on H50: frame half-width = 3 x H50 of the set; epochs outside the frame are not drawn but are "
            f"included in the statistics. Circle: H50 of all epochs of the set (Fix-only sets: of all Fix epochs); "
            f"H50 and H{H_HI:g} given under each panel.")
    for name, key in G1_FIGS:
        rel, ep, dev, desc = G1_SOL[key]
        save(_g1_fig(FS, data, key), "goal1", name)
        extra = ""
        if key == "fw" or dev == "pixel":
            extra = " Pixel - LC29H antenna offset of about 0.3 m not applied."
        if key.startswith("lc_ppk") or key.startswith("px_ppk"):
            extra += (" PPK: rnx2rtkp (RTKLIB EX 2.5.1), kinematic, combined, fix-and-hold, elevation mask 15 deg, "
                      "base = ASG-EUPOS VRS from POZGEO D.")
        if key.startswith("px_spp"):
            extra += " SPP: rnx2rtkp (RTKLIB EX 2.5.1), single point, broadcast ephemerides."
        cap("goal1", name, f"Horizontal scatter - {desc}: {ref_txt}. {rule}{extra}",
            [f"dane/malina_0211/sesje/<session>/{rel}"])


def step_goal2():
    run_registry(_ft(), ["c2_attenuation"])
    run_main("figures_goal2.py")
    cap("goal2", "c2_*_<dev>", "see captions_goal2.md", ["figures_goal2.py"])


SYS_NAME = {"G": "GPS", "E": "Galileo", "C": "BeiDou", "R": "GLONASS"}
PX_KON = {1: "G", 3: "R", 5: "C", 6: "E"}


def _pixel_raw_counts(path, a, b):
    rows, kr = [], None
    for line in open(path, errors="replace"):
        if line.startswith("# Raw,"):
            kr = {n: i for i, n in enumerate(line[2:].strip().split(","))}
            continue
        if line.startswith("Raw,") and kr:
            f = line.split(",")
            try:
                k = PX_KON.get(int(f[kr["ConstellationType"]]))
                if not k or float(f[kr["Cn0DbHz"]]) <= 0:
                    continue
                t = (int(round(float(f[kr["utcTimeMillis"]]) / 1000.0)) + 18) % 86400
                rows.append((t, f"{k}{int(f[kr['Svid']]):02d}", int(f[kr["State"]]) & 1))
            except (ValueError, IndexError, KeyError):
                continue
    d = pd.DataFrame(rows, columns=["t", "sat", "lock"])
    return d[(d.t >= a) & (d.t <= b)]


def step_goal2_sats():
    G2 = patch(sys.modules.get("m_figures_goal2") or load_module("m_figures_goal2", os.path.join(TU, "figures_goal2.py")))
    log("  [goal2] reading raw data of series 03.10 (tracked satellites) ...")
    D = G2.load(ROOT)
    D = D[(D.dev == "lc29h") & D.sat.str[0].isin(list(SYS_NAME))]
    seg = {o: (G2.sek(a), G2.sek(b)) for o, _, _, a, b in G2.ODC}
    pix = {o: os.path.join(ROOT, "dane", "malina_0211", "sesje", kat, "pixel", p + ".txt") for o, kat, p, _, _ in G2.ODC}
    places = ["ref"] + G2.PLACES
    pname = {"ref": "Outdoor", "pok_zamk": "Room,\n1.2 m", "glab": "Inner\nroom, 5 m", "piw": "Basement"}
    reg = None
    f = os.path.join(ROOT, "wyniki", "cel2_wewnatrz", "cel2_spp", "tlumienie.csv")
    if os.path.isfile(f):
        reg = pd.read_csv(f)
        reg = reg[reg.sygnal == "RAZEM"].drop_duplicates(["odcinek", "urzadzenie"]).set_index(["odcinek", "urzadzenie"]).sv_ep
    count, bysys = {}, {}
    for o in places:
        a, b = seg[o]
        q = D[D.odc == o]
        p = _pixel_raw_counts(pix[o], a, b)
        for key, dd in (("LC29H", q), ("Pixel", p), ("Pixel_lock", p[p.lock == 1])):
            n = dd.groupby("t").sat.nunique()
            count[(key, o)] = n
            sy = dd.groupby(["t", dd.sat.str[0]]).sat.nunique().unstack(fill_value=0)
            bysys[(key, o)] = sy.reindex(index=n.index, columns=list(SYS_NAME), fill_value=0).mean()
            msg = (f"  {key} {o}: mean {n.mean():.2f}, median {n.median():.0f}, min {n.min()}, max {n.max()} "
                   f"({len(n)} epochs in {b - a + 1} s); " + ", ".join(f"{SYS_NAME[k]} {v:.1f}" for k, v in bysys[(key, o)].items()))
            d_ = {"LC29H": "lc29h", "Pixel": "pixel"}.get(key)
            if reg is not None and d_ and (o, d_) in reg.index:
                msg += f"; tlumienie.csv sv_ep {reg.loc[(o, d_)]:.2f}"
            log(msg)

    FT = _ft()
    series = [("LC29H", C_LC, "LC29H"), ("Pixel", C_PX, "Pixel 8 Pro, C/N0 > 0"),
              ("Pixel_lock", ts.ORANGE, "Pixel 8 Pro, code lock")]
    fig = plt.figure(figsize=ts.size(W, 12.0))
    gs = fig.add_gridspec(2, 4, height_ratios=[1.2, 1])
    ax = fig.add_subplot(gs[0, :])
    ser = [[count[(k, o)].mean() for o in places] for k, _, _ in series]
    x, w = FT.bars(ax, [pname[o] for o in places], ser, [c for _, c, _ in series])
    top = 0
    for off, (k, _, _) in zip(FT.offsets(len(series)), series):
        for xi, o in zip(x, places):
            n = count[(k, o)]
            lo, hi = n.quantile(0.05), n.quantile(0.95)
            ax.plot([xi + off] * 2, [lo, hi], color=ts.BLACK, lw=0.8)
            ax.text(xi + off, max(hi, n.mean()) + 0.6, f"{n.mean():.0f}", ha="center", va="bottom",
                    fontsize=ts.FONT_PT - 2.5)
            top = max(top, hi)
    ax.set_ylabel("Tracked satellites\nper epoch")
    ax.set_ylim(0, top * 1.18)
    ax.set_title("(a)", loc="left")
    axs = [fig.add_subplot(gs[1, k]) for k in range(4)]
    ymax = max(count[k].max() for k in count) + 2
    for k, (a_, o) in enumerate(zip(axs, places)):
        a0, b0 = seg[o]
        if o == "ref":
            a0 = b0 - 600
        for key, c, _ in series:
            n = count[(key, o)].reindex(np.arange(a0, b0 + 1))
            a_.plot((n.index - a0) / 60, n.values, color=c, lw=0.8)
        a_.set_xlim(0, 10)
        a_.set_xticks([0, 5, 10])
        a_.set_ylim(0, ymax)
        a_.set_xlabel("Minute of segment")
        a_.set_title(f"({'bcde'[k]}) {pname[o].replace(chr(10), ' ')}", loc="left", fontsize=ts.FONT_PT - 1)
        if k:
            a_.tick_params(labelleft=False)
    axs[0].set_ylabel("Tracked satellites")
    FT.legend_below(fig, [FT.h_patch(c, lab) for _, c, lab in series]
                    + [FT.h_line("5th-95th percentile of epochs", ls="-", lw=0.8)], ncol=2)
    save(fig, "goal2", "c2_tracked_satellites")
    cap("goal2", "c2_tracked_satellites",
        "Number of satellites tracked outdoors and in three places inside building 1 (series 03.10; room: 1.2 m "
        "from the window, inner room: 5 m from the window). (a) Mean number per 1 s epoch (whisker: 5th-95th "
        "percentile of epochs); (b)-(e) the number over 10 min of each segment (outdoor: last 10 min of the "
        "reference). LC29H: satellites with an observation in the RINEX file; Pixel 8 Pro: satellites with a raw "
        "measurement with C/N0 > 0, and those of them with code lock (STATE_CODE_LOCK). GPS, Galileo, BeiDou and "
        "GLONASS only. Indoors the Pixel keeps reporting weak satellites (C/N0 > 0) of which only a part has code "
        "lock - in the basement 31 versus about 10.",
        ["dane/malina_0211/sesje/<series 03.10>: raw_f3_251.obs + raw.bin (LC29H), pixel/*.txt Raw records",
         "means regressed against wyniki/cel2_wewnatrz/cel2_spp/tlumienie.csv (sv_ep)"])

    pcol = {"LC29H": {"ref": C_CTRL, **G2.SHADES["lc29h"]}, "Pixel": {"ref": C_CTRL, **G2.SHADES["pixel"]}}
    fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.4), sharey=True)
    for k, (ax, u) in enumerate(zip(axs, ("LC29H", "Pixel"))):
        ser = [[bysys[(u, o)][s_] for s_ in SYS_NAME] for o in places]
        FT.bars(ax, list(SYS_NAME.values()), ser, [pcol[u][o] for o in places], values=True, fmt="{:.0f}")
        ax.set_title(f"({'ab'[k]}) {DEVNAME[u]}" + (" (C/N0 > 0)" if u == "Pixel" else ""), loc="left")
    axs[0].set_ylabel("Tracked satellites per epoch")
    axs[0].set_ylim(0, max(bysys[(u, o)].max() for u in ("LC29H", "Pixel") for o in places) * 1.2)
    hs = [((FT.h_patch(pcol["LC29H"][o], ""), FT.h_patch(pcol["Pixel"][o], "")), pname[o].replace("\n", " "))
          for o in places]
    FT.legend_below(fig, hs, ncol=4)
    save(fig, "goal2", "c2_tracked_by_system")
    cap("goal2", "c2_tracked_by_system",
        "Mean number of tracked satellites per 1 s epoch per constellation, outdoors and in three places inside "
        "building 1 (series 03.10): (a) LC29H, (b) Pixel 8 Pro (C/N0 > 0). Bar colours: outdoor grey, room - inner "
        "room - basement from light to dark.",
        ["dane/malina_0211/sesje/<series 03.10> (as c2_tracked_satellites)"])


def step_gestures():
    run_registry(_fs(), [f"sc_gestures_g{i}" for i in range(1, 5)])
    run_registry(_ft(), ["g1_wifi_sensing"])


def step_matrices():
    out = os.path.join(OUT, "gestures", "confusion_matrices")
    run_external("gesty_nowy_dzien/confusion_matrices_percent.py", "WYN", out,
                 ["--zestawy", "pierwsze", "1511", "--metody", "podnosna", "gpsense", "--ang", "--dpi", str(DPI)])
    cap("gestures", "confusion_matrices/macierz_<set>_<method>_<place>_<device>",
        "Confusion matrices of 8 gestures (one figure per method, place and device; title: device and accuracy). "
        "Cell: share of repetitions of the true gesture classified as the predicted one (%); a row can sum to "
        "less than 100% when some repetitions got no decision. Set 'pierwsze': first sessions, indoor 17.10 and "
        "outdoor 24.10, trained and tested within the day (round 1 -> round 2 and back); set '1511': test on "
        "15.11, trained on all other sessions (scenario S3, the tested session never in training). Method "
        "'podnosna' = (1) WiFi sensing ('satellite x band = subcarrier'); 'gpsense' = (2) GPSense 1:1 (17.10 / "
        "24.10: template no. 1; 15.11: mean over K = 10 templates). Chance 12.5%. Indoors 17.10 the classes were "
        "recorded in blocks - the diagonal can be an artefact of the blocks; Pixel 17.10 g1 / g2 tracked only 4-9 "
        "signals.",
        ["skrypty/gesty_nowy_dzien/confusion_matrices_percent.py v1.3 (--zestawy pierwsze 1511 --metody podnosna gpsense --ang)",
         "wyniki_1511/macierze_8x8.csv; regression of GPSense 17.10 / 24.10 vs gpsense_gesty/wyniki/decyzje.csv"])


def step_breathing():
    run_registry(_fs(), ["sb_spectrum_ogrod", "sb_spectrum_pokoj"])


def step_breathing_rate():
    out = os.path.join(OUT, "breathing", "rate_1511")
    run_external("oddech_nowy_dzien/breathing_rate_per_satellite.py", "OUT", out)
    cap("breathing", "rate_1511/widmo_<session>_<stage>",
        "Breathing rate detection without training ('blind rate', breathing_rate.py), test day 15.11 (4 sessions "
        "dseria90, person seated 0.5 m from the antennas; outdoor / indoor x 2), one figure per paced stage. "
        "Upper LC29H, lower Pixel 8 Pro: whitened combined spectrum of all signals (dark blue), search band (grey), "
        "paced rate f0 (green dashed), estimated rate with its peak-to-median H (red); in the background (right "
        "axis) whitened spectra of single signals (satellite x band), orange when their peak lies within f0 +- 1 "
        "breath/min; box: the 5 strongest of them. podsumowanie.png: share of signals hitting the rate vs the "
        "control stages without a paced rhythm. Labels in Polish (source script).",
        ["skrypty/oddech_nowy_dzien/breathing_rate_per_satellite.py v1.1 (same_satellite.py, breathing_rate.py)"])


def step_breathing_gpsense():
    out = os.path.join(OUT, "breathing", "gpsense_1511")
    run_external("oddech_nowy_dzien/gpsense_breathing_spectrum.py", "OUT", out)
    cap("breathing", "gpsense_1511/gpsense_<session>_<stage>",
        "GPSense 1:1 (amplitude) for breathing on the same stages of 15.11, one figure per paced stage, rows "
        "LC29H / Pixel 8 Pro. Left: GPSense waveform (2 sectors chosen blindly by variance, spline 25 Hz, band "
        "0.08-0.45 Hz), detected peaks (red) and the inhale cues of the metronome (green). Right: spectrum of the "
        "waveform (/ median in the band), paced rate (green dashed), GPSense rate from the peaks (red), combined "
        "spectrum of the blind-rate method for comparison (dashed); background: whitened spectra of the two chosen "
        "signals (orange when their peak is within f0 +- 1 breath/min). Labels in Polish (source script).",
        ["skrypty/oddech_nowy_dzien/gpsense_breathing_spectrum.py v1 (GPSense track of ta_sama_satelita / oddech_1411)"])


STEPS = [("goal1", step_goal1), ("goal2", step_goal2), ("goal2_sats", step_goal2_sats),
         ("gestures", step_gestures), ("matrices", step_matrices),
         ("breathing", step_breathing), ("breathing_rate", step_breathing_rate),
         ("breathing_gpsense", step_breathing_gpsense)]


def main():
    global ROOT, OUT, FMTS, FORMAT, DPI, H_HI
    ap = argparse.ArgumentParser(description="Final thesis figures (v2) in one folder.")
    ap.add_argument("--out", required=False, help="output folder (created)")
    ap.add_argument("--root", default=ROOT, help=f"project folder (default {ROOT})")
    ap.add_argument("--only", nargs="*", default=None, help="steps: " + " ".join(s[0] for s in STEPS))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--format", choices=("both", "pdf", "png"), default="both")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--h-hi", type=float, default=H_HI, help=f"goal 1: upper percentile under the panels (default {H_HI})")
    a = ap.parse_args()
    if a.list:
        print("Figures of the thesis: goal1, goal2, matrices, breathing, setup, ... (see --only); nothing is computed with --list.")
        return
    if not a.out:
        ap.error("--out is required (folder for all figures)")
    if a.only:
        bad = [s for s in a.only if s not in dict(STEPS)]
        if bad:
            ap.error(f"unknown step(s) {bad}; choose from: " + " ".join(s[0] for s in STEPS))
    ROOT, OUT, FORMAT, DPI, H_HI = os.path.abspath(a.root), os.path.abspath(a.out), a.format, a.dpi, a.h_hi
    FMTS = ("pdf", "png") if a.format == "both" else (a.format,)
    os.environ["INZ_ROOT"] = ROOT.replace("\\", "/")
    os.makedirs(OUT, exist_ok=True)
    ts.apply()
    t0 = time.time()
    log(f"make_figures_base.py v{VERSION} - {time.strftime('%Y-%m-%d %H:%M')} - root {ROOT} -> {OUT}")
    for key, fn in STEPS:
        if a.only and key not in a.only:
            continue
        log(f"\n== {key}")
        t1 = time.time()
        try:
            fn()
            ts.apply()
        except Exception:
            log(f"ERROR in step {key}:\n" + traceback.format_exc(limit=4))
            plt.close("all")
        log(f"   ({time.time() - t1:.0f} s)")
    suf = "" if not a.only else "_" + "_".join(a.only)
    with open(os.path.join(OUT, f"captions{suf}.md"), "w", encoding="utf-8") as h:
        h.write(f"# Thesis figures (make_figures_base.py v{VERSION}) - caption drafts and sources\n\n")
        for g, n, t, s in CAPS:
            h.write(f"### `{g}/{n}`\n\n{t}\n\nSources: " + "; ".join(f"`{x}`" for x in s) + "\n\n")
    n_err = sum("ERROR" in s for s in LOG)
    log(f"\nDone in {time.time() - t0:.0f} s: {OUT}; lines with ERROR: {n_err}")
    with open(os.path.join(OUT, f"raport_rysunki{suf}.txt"), "w", encoding="utf-8") as h:
        h.write("\n".join(LOG) + "\n")


FMTS, FORMAT, DPI = ("pdf", "png"), "both", 300

if __name__ == "__main__":
    main()