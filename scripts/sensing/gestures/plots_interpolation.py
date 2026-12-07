import os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import paths
_K = 'gpsense_gesty'
TU = paths.wyniki(_K)
WYN = os.path.join(TU, "wyniki")
KOL = {"1 Hz": "#2a78d6", "liniowa 25 Hz": "#eb6834", "spline 25 Hz": "#1baf7a"}
MARK = {"1 Hz": "o", "liniowa 25 Hz": "s", "spline 25 Hz": "D"}
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})


def trafnosc(T, plik="A9_trafnosc.png"):
    fig, axs = plt.subplots(1, 2, figsize=(11, 0.32 * T.groupby(["dzien", "urz", "zadanie"]).ngroups / 1 + 1.6), sharey=True)
    klucze = T[T.tryb == "wszystkie"].drop_duplicates(["dzien", "urz", "zadanie"])[["dzien", "urz", "zadanie", "szansa"]]
    etyk = [f"{r.dzien} | {r.urz} | {r.zadanie}" for r in klucze.itertuples()][::-1]
    y = np.arange(len(etyk))
    for ax, tryb in zip(axs, ("wszystkie", "1 szablon")):
        for yi, r in zip(y, list(klucze.itertuples())[::-1]):
            x = T[(T.dzien == r.dzien) & (T.urz == r.urz) & (T.zadanie == r.zadanie) & (T.tryb == tryb)].set_index("wariant").trafnosc
            if x.empty:
                continue
            ax.plot([x.min() * 100, x.max() * 100], [yi, yi], color=GRID, lw=2, zorder=1)
            ax.plot([r.szansa * 100] * 2, [yi - 0.35, yi + 0.35], color=INK2, lw=1, zorder=1)
            for m in KOL:
                if m in x:
                    ax.scatter(x[m] * 100, yi, s=34, marker=MARK[m], color=KOL[m], edgecolor=SURF, lw=1, zorder=3,
                               label=m if yi == y[-1] else None)
        ax.set_title("all templates" if tryb == "wszystkie" else "1 template per class (as in GPSense)", color=INK, fontsize=10)
        ax.set_xlim(0, 101); ax.set_xlabel("accuracy [%] (vertical line = chance)")
        ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axs[0].set_yticks(y); axs[0].set_yticklabels(etyk, fontsize=8)
    axs[0].legend(loc="lower left", bbox_to_anchor=(0, 1.04), ncol=3, frameon=False)
    fig.suptitle("A9: DTW 1-NN on gestures - 1 Hz vs interpolation to 25 Hz", x=0.01, ha="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(WYN, plik), dpi=160); plt.close(fig)


def przyklad(WSZ, plik="A9_przyklad.png"):
    import gestures_interpolation as I
    d = WSZ["2410"][("LC29H", "g3")]
    sel = I.para_v(d, d["X"], "r1->r2")["sel"][:2]
    j = [d["syg"].index(s) for s in sel]
    nr = int(np.flatnonzero((d["y"] == "przysiad") & (d["rnd"] == "r2"))[3])
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.5), sharey=False)
    t1 = 1 + np.arange(I.G.L); tq = 1 + np.arange((I.G.L - 1) * I.FS + 1) / I.FS
    for ax, jj, s in zip(axs, j, sel):
        ax.plot(tq, d["Xv"]["liniowa 25 Hz"][nr][:, jj], color=KOL["liniowa 25 Hz"], lw=2, label="linear 25 Hz")
        ax.plot(tq, d["Xv"]["spline 25 Hz"][nr][:, jj], color=KOL["spline 25 Hz"], lw=2, label="spline 25 Hz")
        ax.scatter(t1, d["X"][nr][:, jj], s=40, color=KOL["1 Hz"], edgecolor=SURF, lw=1.2, zorder=3, label="1 Hz samples")
        ax.set_title(s, color=INK, fontsize=10); ax.set_xlabel("time from cue [s]")
        ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axs[0].set_ylabel("delta C/N0 [dB]"); axs[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Example: one squat repetition (round 2, garden 24.10, LC29H, 2 signals chosen on r1).\n"
                 "Interpolation adds samples, not information; the spline draws ripples between the 1 dB levels",
                 x=0.01, ha="left", color=INK, fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(WYN, plik), dpi=160); plt.close(fig)


def rysuj(WSZ, T):
    trafnosc(T)
    przyklad(WSZ)
    print("Plots: wyniki\\A9_trafnosc.png, wyniki\\A9_przyklad.png")


if __name__ == "__main__":
    trafnosc(pd.read_csv(os.path.join(WYN, "wyniki.csv")))
    print("Plot: wyniki\\A9_trafnosc.png")
