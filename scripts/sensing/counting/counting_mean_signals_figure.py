"""Approximate English re-drawing of results/sensing/counting_mean_signals/{lc29h,pixel}/detection_by_number_of_persons.png

Indoor session b (17.10), mean delta C/N0 of 3 signals for 1/2/3 persons vs. the empty-room background.

This is NOT the figure stored in results/. The stored PNG files are the original figures made from the
recordings with counting_mean_signals_room.py (raw data: sensing/room_session_1/people_counting_1_2_3_persons). This script
does not read any data:
- the per-event values (5 per group) were read off the original figure by eye; they agree with results.txt
  (medians, detections k/5, thresholds), single points may differ by about 0.1-0.2 dB;
- the 86 background points are NOT measured values: they are generated from the background median and the
  5%-false-alarm threshold, so their distribution differs from the real background.
Output goes to results/script_outputs/counting_mean_signals/, so the original figures are never overwritten.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from statistics import NormalDist

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(REPO, "results", "script_outputs", "counting_mean_signals")

BLUE, VERMILLION, GREY = "#2A78D6", "#E8622C", "#9a9a94"

DEVICES = [
    dict(key="lc29h", name="LC29H", color=BLUE, rho="+0.23", p="0.42", thr=-2.75, bg_med=-0.3,
         auc=[0.93, 0.78, 0.72],
         pts=[[-8.5, -4.15, -4.0, -3.35, -0.85],
              [1.15, -1.0, -3.0, -5.5, -6.3],
              [1.5, -0.65, -1.5, -4.85, -5.7]]),
    dict(key="pixel", name="Pixel 8 Pro", color=VERMILLION, rho="-0.42", p="0.12", thr=-2.9, bg_med=0.3,
         auc=[0.86, 0.93, 0.96],
         pts=[[-0.32, -1.4, -2.2, -2.4, -3.8],
              [-1.55, -1.3, -3.1, -5.2, -6.9],
              [-1.95, -2.2, -4.2, -5.7, -6.85]]),
]
N_BG = 86
XLABELS = ["background\n(empty room)", "1 person", "2 persons", "3 persons"]


def background(med, thr, rng):
    z = np.array([NormalDist().inv_cdf((i + 0.5) / N_BG) for i in range(N_BG)])
    sd = (med - thr) / 1.645
    v = med + sd * z
    return rng.permutation(v)


def main():
    rng = np.random.default_rng(0)
    plt.rcParams.update({"font.size": 7.5, "axes.edgecolor": "#cccccc", "axes.labelcolor": "#444444",
                         "xtick.color": "#444444", "ytick.color": "#444444"})
    fig, axes = plt.subplots(1, 2, figsize=(7.35, 2.85), sharey=True, dpi=200)
    fig.suptitle("Protocol b: C/N0 drop with 1/2/3 persons — does not grow with the number of persons",
                 x=0.01, ha="left", fontsize=7.5, fontweight="bold")
    for ax, d in zip(axes, DEVICES):
        bg = background(d["bg_med"], d["thr"], rng)
        ax.scatter(rng.uniform(-0.25, 0.25, N_BG), bg, s=4.5, color=GREY, alpha=0.55, linewidths=0, zorder=2)
        ax.hlines(np.median(bg), -0.3, 0.3, color="black", lw=1.4, zorder=4)
        for i, vals in enumerate(d["pts"], start=1):
            ax.scatter(i + rng.uniform(-0.12, 0.12, len(vals)), vals, s=13, color=d["color"], zorder=3, linewidths=0)
            ax.hlines(np.median(vals), i - 0.3, i + 0.3, color="black", lw=1.4, zorder=4)
            ax.text(i, 2.65, f"AUC {d['auc'][i - 1]:.2f}", ha="center", va="center", fontsize=5.5, color="#555555")
        ax.axhline(d["thr"], color="#555555", lw=0.9, ls=":", zorder=1)
        ax.text(3.55, d["thr"], "threshold\n(FA 5%)", ha="left", va="center", fontsize=5.5, color="#555555")
        ax.set_title(f"{d['name']} — Spearman ρ = {d['rho']} (p {d['p']})", loc="left",
                     fontsize=7.5, fontweight="bold")
        ax.set_xticks(range(4))
        ax.set_xticklabels(XLABELS)
        ax.set_yticks(range(-8, 3, 2))
        ax.set_xlim(-0.6, 3.6)
        ax.grid(axis="y", color="#e6e6e6", lw=0.8, zorder=0)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(length=2)
    axes[0].set_ylim(-9, 3.7)
    axes[0].set_ylabel("mean C/N0 change of 3 signals [dB]")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    path_pairs = [os.path.join(OUT, d["key"], "detection_by_number_of_persons.png") for d in DEVICES]
    for p in path_pairs:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        fig.savefig(p, dpi=200, metadata={"Software": None})
        print("wrote", p)


if __name__ == "__main__":
    main()
