import os
import paths
_K = "diagnoza_gesty/b1"
TU = paths.wyniki(_K); CACHE = paths.cache(_K)
import pickle, glob, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
DNI = ["1710","2410","1311","1411sw","1411og","1511sw","1511og"]
ET = {"1710":"pokój 17.10","2410":"ogród 24.10","1311":"pokój 13.11","1411sw":"pokój 14.11","1411og":"ogród 14.11","1511sw":"pokój 15.11","1511og":"ogród 15.11"}
C1, C2, INK, MUT, GRID = "#2a78d6", "#eb6834", "#0b0b0b", "#898781", "#e1e0d9"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#c3c2b7", "axes.labelcolor": "#52514e", "xtick.color": MUT, "ytick.color": MUT,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left"})
fig, ax = plt.subplots(2, 2, figsize=(12.5, 8.6))


K1 = pd.read_csv(os.path.join(TU, "K1_zegar.csv")); a = ax[0, 0]
a.axhspan(0, 1, color=GRID, alpha=0.6, lw=0, label="expected with consistent clocks (0–1 s)")
x = np.arange(len(K1)); a.plot(x, K1.koniec_minus_ostGGA, "o", color=C1, ms=6, mec="white", mew=1, label="gesture sessions (28)")
for i, dz in enumerate(DNI):
    a.axvline(i * 4 - 0.5, color=GRID, lw=1)
    a.text(i * 4 + 1.5, 3.55, ET[dz].replace(" ", "\n"), ha="center", va="top", fontsize=8, color="#52514e")
a.set_ylim(-2, 3.7); a.set_xlim(-0.5, len(K1) - 0.5); a.set_xticks([]); a.set_yticks([-2, -1, 0, 1, 2, 3])
a.set_ylabel("end of session by the Raspberry clock − last GGA [s]")
a.set_title("(a) K1: Raspberry clock relative to GNSS time"); a.legend(loc="lower left", frameon=False, fontsize=8)


a = ax[0, 1]
lc, px = [], []
for p in sorted(glob.glob(CACHE + "/1511sw_g*.pkl")):
    o = pickle.load(open(p, "rb")); v = o["cn_gsv"].to_numpy(float); lc.append(v[np.isfinite(v)])
    v = o["px"]["cn"].to_numpy(float); px.append(v[np.isfinite(v)])
lc, px = np.concatenate(lc), np.concatenate(px); b = np.arange(8, 32.05, 0.1)
h1, _ = np.histogram(lc, b); h2, _ = np.histogram(px, b)
a.step(b[:-1], h1 / h1.sum(), where="post", color=C1, lw=1.6, label="LC29H (GSV = MSM7): integer values only")
a.step(b[:-1], h2 / h2.sum(), where="post", color=C2, lw=1.6, ls=(0, (4, 2)), label="Pixel: 0.01 dB step, floor 10.51 / 11.01 dB-Hz")
a.set_xlabel("C/N0 [dB-Hz], przedziały 0,1 dB"); a.set_ylabel("share of samples"); a.set_xlim(8, 32)
a.set_title("(b) K2: actual C/N0 resolution (room 15.11)"); a.legend(frameon=False, fontsize=8, loc="upper right")
a.grid(axis="y", color=GRID, lw=1); a.set_axisbelow(True)


K3 = pd.read_csv(os.path.join(TU, "K3_gsv_vs_msm.csv")); a = ax[1, 0]; lags = [-2, -1, 0, 1, 2]
M = K3[[f"zm{l:+d}" for l in lags]].to_numpy()
a.fill_between(lags, M.min(0), M.max(0), color=C1, alpha=0.12, lw=0)
a.plot(lags, np.median(M, 0), "-o", color=C1, lw=2, ms=7, mec="white", mew=1.5)
a.text(0.12, 0.97, "shift 0 s: agreement 98.6–100%", fontsize=8, color="#52514e", va="top")
a.set_xticks(lags); a.set_xlabel("MSM7 shift relative to GSV [s]"); a.set_ylabel("odsetek zgodnych zmian C/N0"); a.set_ylim(0, 1.05)
a.set_title("(c) K3: C/N0 time from GSV relative to MSM7 (28 sessions; band = min–max)"); a.grid(axis="y", color=GRID, lw=1); a.set_axisbelow(True)


R = pd.read_csv(os.path.join(TU, "K4b_gest_vs_spokoj.csv")); a = ax[1, 1]; rng = np.random.default_rng(1)
a.axhline(1, color="#c3c2b7", lw=1); a.text(3.45, 1.0, "= spoczynek", fontsize=8, color=MUT, va="bottom", ha="right")
for dev, c, mk, dx in (("LC29H", C1, "o", -0.16), ("Pixel", C2, "s", 0.16)):
    for j, s in enumerate(("g1", "g2", "g3", "g4")):
        y = R[(R.urz == dev) & (R.sesja == s)].stosunek.to_numpy()
        a.plot(j + dx + rng.uniform(-0.07, 0.07, len(y)), y, mk, color=c, ms=6, mec="white", mew=1, label=dev if j == 0 else None)
        a.plot([j + dx - 0.11, j + dx + 0.11], [np.median(y)] * 2, color=INK, lw=1.5)
a.set_xticks(range(4)); a.set_xticklabels(["g1 machnięcie L / P", "g2 arm / knee", "g3 przysiad / wstawanie", "g4 turn / walking"], fontsize=8)
a.set_ylabel("RMS ΔC/N0 in the gesture window / at rest"); a.set_ylim(0.7, 2.2)
a.set_title("(d) K4: C/N0 change in the gesture window (point = session)"); a.legend(frameon=False, fontsize=8, loc="upper left")
a.grid(axis="y", color=GRID, lw=1); a.set_axisbelow(True)
fig.tight_layout(); fig.savefig(os.path.join(TU, "B1_tor_pomiarowy.png"), dpi=130); print("ok")
