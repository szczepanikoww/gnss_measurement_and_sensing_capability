import argparse
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, ConnectionPatch, Rectangle
from matplotlib.legend_handler import HandlerTuple
from matplotlib.ticker import MaxNLocator

TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import thesis_style as ts

ROOT = paths.inz_root()
W = ts.TEXTWIDTH_CM
C_LC, C_PX = ts.BLUE, ts.VERMILLION
GT_KRK = (50.0803865, 19.9201733)
SESS = [("Krak\u00f3w, day 1", "20261005_081233_krk-6h-vrs-pixel", "0510", GT_KRK),
        ("Krak\u00f3w, day 2", "20261006_084129_krk-5h-vrs-pixel-2", "0610", GT_KRK),
        ("Open sky", "20261003_185554_rown-vrs-pixel-statyw", "0310", None)]


ZOOM_K = 3.0
PX_KEEP = 95.0
OUTER_CM = 10.0
INNER_PCT = 90.0
NICE = [0.02, 0.05, 0.10, 0.20, 0.25, 0.50, 1, 2, 5, 10, 20, 25, 50, 100]
R_EARTH = 6378137.0


def read_pos(f):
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
    if not w:
        raise ValueError(f"no epochs in {f}")
    return np.array(w)


def en(a, lat0, lon0):
    n = np.radians(a[:, 0] - lat0) * R_EARTH
    e = np.radians(a[:, 1] - lon0) * R_EARTH * np.cos(np.radians(lat0))
    return e, n


def nice_up(v):
    return next((x for x in NICE if x >= v), NICE[-1])


def load(root):
    S = os.path.join(root, "dane", "malina_0211", "sesje")
    out = []
    for name, d, day, ref in SESS:
        rtk = read_pos(os.path.join(S, d, f"rtk_{day}.pos"))
        fw = read_pos(os.path.join(S, d, "pixel", f"fw_{day}.pos"))
        fix = rtk[rtk[:, 2] == 1]
        if len(fix) < 10:
            raise ValueError(f"{name}: only {len(fix)} RTK Fix epochs")
        if ref is None:
            ref = (float(np.median(fix[:, 0])), float(np.median(fix[:, 1])))
        out.append(dict(name=name, rtk=rtk, fix=fix, fw=fw, ref=ref, gt=d != SESS[2][1]))
    return out


def fmt_len(m):
    if m < 1:
        return f"{m * 100:.1f} cm"
    return f"{m:.2f} m" if m < 10 else f"{m:.1f} m"


def square(ax, half, unit):
    ax.set_xlim(-half, half)
    ax.set_ylim(-half, half)
    ax.set_aspect("equal", adjustable="box")
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(MaxNLocator(nbins=5, symmetric=True, steps=[1, 2, 2.5, 5, 10]))
    ax.set_xlabel(f"East ({unit})")


def circles(ax, r50, r95):
    ax.add_patch(Circle((0, 0), r50, fill=False, ec=ts.BLACK, lw=0.8, ls="-", zorder=4))
    ax.add_patch(Circle((0, 0), r95, fill=False, ec=ts.BLACK, lw=0.8, ls="--", zorder=4))
    ax.plot(0, 0, marker="+", color=ts.BLACK, ms=7, mew=1.0, zorder=5)


def box(ax, text):
    t = ax.text(0.03, 0.97, text, transform=ax.transAxes, ha="left", va="top", fontsize=ts.FONT_PT - 2.5,
                linespacing=1.2, zorder=6,
                bbox=dict(boxstyle="square,pad=0.3", fc="white", ec=ts.BLACK, lw=0.5, alpha=0.85))
    t.set_in_layout(False)


def title(ax, k, text):
    ax.set_title(f"({'abc'[k]}) {text}", loc="left")


def dot(color, label, ms=3.5, alpha=1.0):
    return Line2D([], [], ls="none", marker="o", ms=ms, color=color, mec="none", alpha=alpha, label=label)


def legend_below(fig, items, ncol=None):
    hs = [i[0] for i in items]
    ls = [i[1] for i in items]
    fig.legend(hs, ls, loc="outside lower center", ncol=ncol or len(hs),
               handler_map={tuple: HandlerTuple(ndivide=None, pad=0.0)})


def fig_lc29h(data, stats):
    fig, axs = plt.subplots(1, 3, figsize=ts.size(W, 7.0))
    for k, (ax, s) in enumerate(zip(axs, data)):
        e, n = en(s["fix"], *s["ref"])
        h = np.hypot(e, n)
        h50, h95 = np.percentile(h, [50, 95])
        half = nice_up(ZOOM_K * h50)
        ins = (np.abs(e) <= half) & (np.abs(n) <= half)
        out_pct = 100 * (1 - ins.mean())
        r50, r95 = np.percentile(h[ins], [50, 95])
        ax.scatter(e[ins] * 100, n[ins] * 100, s=2.0, color=C_LC, alpha=0.35, lw=0, rasterized=True, zorder=3)
        circles(ax, r50 * 100, r95 * 100)
        square(ax, half * 100, "cm")
        fix_pct = 100 * len(s["fix"]) / len(s["rtk"])
        box(ax, f"Fix: {len(s['fix'])} epochs ({fix_pct:.0f}%)\n"
                f"All Fix: H50 {fmt_len(h50)}\n"
                f"All Fix: H95 {fmt_len(h95)}\n"
                f"Outside the frame: {out_pct:.1f}%")
        title(ax, k, s["name"])
        stats.append(dict(fig="lc29h", panel=s["name"], n=len(s["fix"]), fix_pct=fix_pct, h50=h50, h95=h95,
                          half=half, out_pct=out_pct, r50=r50, r95=r95))
    axs[0].set_ylabel("North (cm)")
    legend_below(fig, [(dot(C_LC, "", alpha=0.6), "LC29H RTK Fix epoch"),
                       (Line2D([], [], color=ts.BLACK, lw=0.8), "H50 of drawn epochs"),
                       (Line2D([], [], color=ts.BLACK, lw=0.8, ls="--"), "H95 of drawn epochs"),
                       (Line2D([], [], ls="none", marker="+", color=ts.BLACK, ms=7, mew=1.0), "Reference")])
    return fig


def fig_pixel(data, stats):
    fig, axs = plt.subplots(1, 3, figsize=ts.size(W, 7.0))
    for k, (ax, s) in enumerate(zip(axs, data)):
        e, n = en(s["fw"], *s["ref"])
        h = np.hypot(e, n)
        h50, h95 = np.percentile(h, [50, 95])
        cut = np.percentile(h, PX_KEEP)
        keep = h <= cut
        half = nice_up(cut)
        r50, r95 = np.percentile(h[keep], [50, 95])
        ax.scatter(e[keep], n[keep], s=2.0, color=C_PX, alpha=0.35, lw=0, rasterized=True, zorder=3)
        circles(ax, r50, r95)

        el, nl = en(s["fix"], *s["ref"])
        lc50 = float(np.percentile(np.hypot(el, nl), 50))
        square(ax, half, "m")
        under10 = 100 * np.mean(h < 0.10)
        box(ax, f"Epochs: {len(h)}\n"
                f"All: H50 {fmt_len(h50)}, H95 {fmt_len(h95)}\n"
                f"Below 10 cm: {under10:.1f}%\n"
                f"Not drawn (> H95): {int((~keep).sum())}\n"
                f"LC29H Fix H50: {fmt_len(lc50)}")
        title(ax, k, s["name"])
        stats.append(dict(fig="pixel", panel=s["name"], n=len(h), h50=h50, h95=h95, half=half,
                          not_drawn=int((~keep).sum()), under10=under10, r50=r50, r95=r95, lc50=lc50))
    axs[0].set_ylabel("North (m)")
    legend_below(fig, [(dot(C_PX, "", alpha=0.6), "Pixel 8 Pro chipset fix"),
                       (Line2D([], [], color=ts.BLACK, lw=0.8), "H50 of drawn epochs"),
                       (Line2D([], [], color=ts.BLACK, lw=0.8, ls="--"), "H95 of drawn epochs"),
                       (Line2D([], [], ls="none", marker="+", color=ts.BLACK, ms=7, mew=1.0), "Reference")])
    return fig


def fig_lc29h_zoom(s, stats, outer_m, inner_pct):
    e, n = en(s["fix"], *s["ref"])
    h = np.hypot(e, n)
    h50, h95 = np.percentile(h, [50, 95])
    cheb = np.maximum(np.abs(e), np.abs(n))
    ina = cheb <= outer_m
    q = float(np.percentile(cheb[ina], inner_pct))
    step = 0.001 if q <= 0.02 else 0.005
    half = min(np.ceil(q / step - 1e-9) * step, outer_m)
    inb = cheb <= half
    pa_all = 100 * ina.mean()
    pb_a = 100 * inb.sum() / ina.sum()
    pb_all = 100 * inb.mean()
    fix_pct = 100 * len(s["fix"]) / len(s["rtk"])
    kb, ub = (1000, "mm") if half <= 0.02 + 1e-9 else (100, "cm")

    fig, (a0, a1) = plt.subplots(1, 2, figsize=ts.size(W, 8.6))

    a0.scatter(e[ina] * 100, n[ina] * 100, s=2.0, color=C_LC, alpha=0.35, lw=0, rasterized=True, zorder=3)
    a0.add_patch(Circle((0, 0), h50 * 100, fill=False, ec=ts.BLACK, lw=0.8, zorder=4))
    a0.plot(0, 0, marker="+", color=ts.BLACK, ms=7, mew=1.0, zorder=5)
    a0.add_patch(Rectangle((-half * 100, -half * 100), 2 * half * 100, 2 * half * 100, fill=False,
                           ec=ts.BLACK, lw=0.8, ls="--", zorder=6))
    square(a0, outer_m * 100, "cm")
    a0.set_ylabel("North (cm)")
    box(a0, f"Fix: {len(s['fix'])} epochs ({fix_pct:.0f}%)\n"
            f"All Fix: H50 {fmt_len(h50)}, H95 {fmt_len(h95)}\n"
            f"In this frame: {pa_all:.1f}% of Fix")
    title(a0, 0, f"{s['name']}, \u00b1{outer_m * 100:g} cm")

    a1.scatter(e[inb] * kb, n[inb] * kb, s=3.0, color=C_LC, alpha=0.4, lw=0, rasterized=True, zorder=3)
    a1.add_patch(Circle((0, 0), h50 * kb, fill=False, ec=ts.BLACK, lw=0.8, zorder=4))
    a1.plot(0, 0, marker="+", color=ts.BLACK, ms=7, mew=1.0, zorder=5)
    square(a1, half * kb, ub)
    a1.set_ylabel(f"North ({ub})")
    box(a1, f"{pb_a:.1f}% of epochs in (a)\n"
            f"{pb_all:.1f}% of all Fix")
    title(a1, 1, f"Zoom \u00b1{half * kb:g} {ub}")
    for ya, yb in ((half * 100, 1.0), (-half * 100, 0.0)):
        con = ConnectionPatch(xyA=(half * 100, ya), coordsA=a0.transData, xyB=(0.0, yb), coordsB=a1.transAxes,
                              color=ts.GREY, lw=0.6, ls="-", zorder=1)
        fig.add_artist(con)
    legend_below(fig, [(dot(C_LC, "", alpha=0.6), "LC29H RTK Fix epoch"),
                       (Line2D([], [], color=ts.BLACK, lw=0.8), "H50 of all Fix epochs"),
                       (Line2D([], [], color=ts.BLACK, lw=0.8, ls="--"), f"Frame of (b): {inner_pct:g}% of (a)"),
                       (Line2D([], [], ls="none", marker="+", color=ts.BLACK, ms=7, mew=1.0), "Reference")])
    r50, r95 = np.percentile(h[inb], [50, 95])
    stats.append(dict(fig="lc29h_zoom", panel=s["name"], n=len(s["fix"]), fix_pct=fix_pct, h50=h50, h95=h95,
                      half=half, out_pct=100 - pb_all, r50=r50, r95=r95, pa_all=pa_all, pb_a=pb_a))
    return fig


CAP_ZOOM = ("Horizontal scatter of the LC29H position, live RTK with ASG-EUPOS VRS corrections, RTK Fix epochs "
            "of one session at two scales: (a) frame of +-{outer}, share of all Fix epochs inside given in the "
            "panel (the rest are mainly wrong fixes several metres away); (b) zoom on the square holding {inner} "
            "of the epochs of (a) (dashed square in (a)). Circle: H50 of all Fix epochs. Reference: "
            "Krak\u00f3w = ground truth; open sky = median of RTK Fix of the session.")

CAP_LC = ("Horizontal scatter of the LC29H position, live RTK with ASG-EUPOS VRS corrections, RTK Fix epochs "
          "only: (a), (b) Krak\u00f3w next to an apartment block, reference = ground truth; (c) open sky, "
          "reference = median of RTK Fix of the session (precision). Frame half-width = 3 x H50 of all Fix "
          "epochs; epochs outside the frame (mainly wrong fixes several metres away) are counted in the "
          "statistics in each panel. Circles: H50 and H95 of the drawn epochs.")
CAP_PX = ("Horizontal scatter of the Pixel 8 Pro chipset position in the same sessions (note the scale in "
          "metres): (a), (b) Krak\u00f3w, reference = ground truth; (c) open sky, reference = median of LC29H RTK "
          "Fix (antenna offset of about 0.3 m not applied). Epochs above the 95th percentile are not drawn. "
          "Each panel also gives H50 of LC29H RTK Fix in the same session.")


def main():
    ap = argparse.ArgumentParser(description="Goal 1: horizontal scatter LC29H (cm) and Pixel (m).")
    ap.add_argument("--root", default=ROOT, help="project folder")
    ap.add_argument("--out", default=os.path.join(paths.wyniki("rysunki_pracy"), "figures"), help="output folder")
    ap.add_argument("--format", choices=("both", "pdf", "png"), default="both")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--outer-cm", type=float, default=OUTER_CM,
                    help=f"two-scale LC29H figure: half-width of panel (a) in cm (default {OUTER_CM:g})")
    ap.add_argument("--inner-pct", type=float, default=INNER_PCT,
                    help=f"two-scale LC29H figure: panel (b) holds this %% of the epochs of (a) (default {INNER_PCT:g})")
    a = ap.parse_args()
    fmts = ("pdf", "png") if a.format == "both" else (a.format,)
    ts.apply()
    data = load(a.root)
    stats = []
    for name, fn in (("c1_scatter_lc29h", fig_lc29h), ("c1_scatter_pixel", fig_pixel)):
        print(f"[goal1] {name}")
        ts.save(fn(data, stats), os.path.join(a.out, "goal1", name), formats=fmts, dpi=a.dpi)
    zoom_names = []
    for s, (_, _, day, _) in zip(data, SESS):
        name = f"c1_scatter_lc29h_zoom_{day}"
        zoom_names.append(f"`goal1/{name}` ({s['name']})")
        print(f"[goal1] {name}")
        ts.save(fig_lc29h_zoom(s, stats, a.outer_cm / 100, a.inner_pct), os.path.join(a.out, "goal1", name),
                formats=fmts, dpi=a.dpi)

    lines = ["# Goal 1 - scatter figures (figures_scatter.py)", "",
             f"Data: `{a.root}\\malina_0211\\sesje`. Rules: ZOOM_K = {ZOOM_K}, outer {a.outer_cm:g} cm, inner {a.inner_pct:g}%, "
             f"PX_KEEP = {PX_KEEP}.", "",
             "### `goal1/c1_scatter_lc29h`", "", CAP_LC, "",
             "### `goal1/c1_scatter_pixel`", "", CAP_PX, "",
             "### Two scales, one session: " + ", ".join(zoom_names), "", CAP_ZOOM.format(outer=f"{a.outer_cm:g} cm", inner=f"{a.inner_pct:g}%"), "",
             "## Numbers (all epochs of each set)", "",
             "| Figure | Panel | Epochs | H50 | H95 | Frame half-width | Not drawn | r50 / r95 drawn |",
             "|---|---|---|---|---|---|---|---|"]
    print()
    for s in stats:
        nd = f"{s['out_pct']:.1f}%" if s["fig"].startswith("lc29h") else f"{s['not_drawn']} epochs"
        row = (f"| {s['fig']} | {s['panel']} | {s['n']} | {fmt_len(s['h50'])} | {fmt_len(s['h95'])} | "
               f"{fmt_len(s['half'])} | {nd} | {fmt_len(s['r50'])} / {fmt_len(s['r95'])} |")
        lines.append(row)
        print(row)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "captions_scatter.md"), "w", encoding="utf-8") as h:
        h.write("\n".join(lines) + "\n")
    print(f"\nDone: {a.out}")


if __name__ == "__main__":
    main()
