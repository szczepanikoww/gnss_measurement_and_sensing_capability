import os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import paths
_K = 'gpsense_gesty'
TU = paths.wyniki(_K)
WYN = os.path.join(TU, "wyniki")
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
MET = [
    ("DTW-8 (oryginal), wszystkie szablony", "DTW-8 (original), all templates", "#2a78d6", "o", True),
    ("DTW-8 (oryginal), 1 szablon", "DTW-8 (original), 1 template", "#2a78d6", "o", False),
    ("GPSense 1:1 (szablon nr 1)", "GPSense 1:1 (1 template)", "#eb6834", "s", True),
    ("NAJLEPSZY", "BEST by design (class centre, sectors, weights)", "#1baf7a", "D", True),
    ("ablacja: bez sektorow (kazdy sygnal)", "class centre on each signal separately (best AFTER the results)", "#0b0b0b", "^", True),
]
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})


def rysuj(T, plik="GG_trafnosc.png"):
    klucze = T.drop_duplicates(["dzien", "urz", "zadanie"])[["dzien", "urz", "zadanie", "szansa"]]
    rows = list(klucze.itertuples())[::-1]
    fig, ax = plt.subplots(figsize=(10, 0.36 * len(rows) + 1.8))
    for yi, r in enumerate(rows):
        x = T[(T.dzien == r.dzien) & (T.urz == r.urz) & (T.zadanie == r.zadanie)].set_index("metoda").trafnosc * 100
        vals = [x[m] for m, *_ in MET if m in x]
        ax.plot([min(vals), max(vals)], [yi, yi], color=GRID, lw=2, zorder=1)
        ax.plot([r.szansa * 100] * 2, [yi - 0.38, yi + 0.38], color=INK2, lw=1, zorder=1)
        for m, lab, col, mk, fill in MET:
            if m in x:
                ax.scatter(x[m], yi, s=38, marker=mk, color=col if fill else SURF, edgecolor=col if not fill else SURF,
                           lw=1.4 if not fill else 1, zorder=3, label=lab if yi == 0 else None)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{r.dzien} | {r.urz} | {r.zadanie}" for r in rows], fontsize=8)
    ax.set_xlim(0, 101); ax.set_xlabel("accuracy [%] (vertical line = chance)")
    ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.01), ncol=2, frameon=False, fontsize=8)
    fig.suptitle("Gestures g1-g4: original DTW-8 vs GPSense 1:1 vs the BEST variant and the class centre per signal", x=0.01, ha="left",
                 color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(WYN, plik), dpi=160); plt.close(fig)
    print("Plot: wyniki\\" + plik)


if __name__ == "__main__":
    rysuj(pd.read_csv(os.path.join(WYN, "wyniki.csv")))
