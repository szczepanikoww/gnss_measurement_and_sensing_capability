import os
import unicodedata

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import thesis_style as ts

W = ts.TEXTWIDTH_CM
MIN1 = r"min$^{-1}$"
DEVNAME = {"LC29H": "LC29H", "Pixel": "Pixel 8 Pro"}
DEVCOL = {"LC29H": ts.BLUE, "Pixel": ts.VERMILLION}
FMTS = ("pdf", "png")


def _save(fig, png_path, dpi=300):
    ts.save(fig, os.path.splitext(png_path)[0], formats=FMTS, dpi=dpi)


def _legend(fig, handles, ncol):
    fig.legend(handles=handles, loc="outside lower center", ncol=ncol)


ORDER = ["Wave L", "Wave R", "Arm up", "Knee up", "Squat", "Stand up", "Turn", "Turn L", "Turn R", "Walk"]
_EN = {"machnij_lewa": "Wave L", "machnij_prawa": "Wave R", "podnies_reke": "Arm up", "podnies_noge": "Knee up",
       "kucnij": "Squat", "wstan": "Stand up", "obrot": "Turn", "obrot_w_lewo": "Turn L",
       "obrot_w_prawo": "Turn R", "idz": "Walk",
       "machniecie l": "Wave L", "machniecie p": "Wave R", "reka w gore": "Arm up", "kolano w gore": "Knee up",
       "przysiad": "Squat", "wstawanie": "Stand up", "obrot l": "Turn L", "obrot p": "Turn R",
       "chodzenie": "Walk"}
PLACE = {"pokoj": "Indoor", "ogrod": "Outdoor"}
_M = []


def _en(label):
    k = unicodedata.normalize("NFKD", str(label).replace("ł", "l")).encode("ascii", "ignore").decode().lower().strip()
    return _EN.get(k, str(label))


def _matrix_en(mod, r):
    R = mod.procenty(r["M"]).fillna(0.0).drop(columns=mod.NO_DEC, errors="ignore")
    R.index = [_en(c) for c in R.index]
    R.columns = [_en(c) for c in R.columns]
    rows = [c for c in ORDER if c in R.index] + [c for c in R.index if c not in ORDER]
    cols = [c for c in ORDER if c in R.columns] + [c for c in R.columns if c not in ORDER]
    return R.reindex(index=rows, columns=cols)


def _draw_matrix(ax, R, fs, ylabels=True):
    ax.imshow(R.values, cmap="Blues", vmin=0, vmax=100)
    for a in range(R.shape[0]):
        for b in range(R.shape[1]):
            v = R.values[a, b]
            ax.text(b, a, f"{v:.0f}", ha="center", va="center", fontsize=fs, color="white" if v > 50 else "black")
    ax.set_xticks(range(R.shape[1]))
    ax.set_xticklabels(R.columns, rotation=45, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(R.shape[0]))
    ax.set_yticklabels(R.index if ylabels else [])
    ax.grid(False)
    ax.tick_params(which="both", top=False, right=False, bottom=False, left=False)


def patch_macierze(mod):
    def rysuj(r, zestaw, teren, dev, m, jez, dpi):
        ts.apply()
        R = _matrix_en(mod, r)
        _M.append((zestaw, m, teren, dev, R, float(r["acc"]), float(r["n"]), r.get("dzien", "")))
        fig, ax = plt.subplots(figsize=ts.size(8.5, 8.0))
        _draw_matrix(ax, R, ts.FONT_PT - 2)
        ax.set_xlabel("Predicted gesture")
        ax.set_ylabel("True gesture")
        p = os.path.join(mod.WYN, f"macierz_{zestaw}_{m}_{teren}_{dev}.png")
        _save(fig, p, dpi)
        return p
    mod.rysuj = rysuj


def koniec_macierze(mod):
    ts.apply()
    cap = ["# Confusion matrices - caption data (external_style.py)\n",
           "Cell = share of repetitions of the true gesture classified as the predicted one (%); a row can sum "
           "to less than 100 when some repetitions got no decision. Chance 12.5% (8 classes).\n"]
    for zestaw, m in dict.fromkeys((z, mm) for z, mm, *_ in _M):
        it = {(t, d): (R, acc, n, dz) for z, mm, t, d, R, acc, n, dz in _M if (z, mm) == (zestaw, m)}
        keys = [(t, d) for t in ("pokoj", "ogrod") for d in ("LC29H", "Pixel") if (t, d) in it]
        if len(keys) < 2:
            continue
        nr = int(np.ceil(len(keys) / 2))
        fig, axs = plt.subplots(nr, 2, figsize=ts.size(W, 7.4 * nr), squeeze=False)
        cap.append(f"\n## macierze_{zestaw}_{m} ({mod.ZESTAWY[zestaw]['en']}; method: {mod.METODY[m][2]})\n")
        for k, (ax, key) in enumerate(zip(axs.ravel(), keys)):
            R, acc, n, dz = it[key]
            _draw_matrix(ax, R, ts.FONT_PT - 3.5, ylabels=(k % 2 == 0))
            ax.set_title(f"({'abcd'[k]}) {PLACE[key[0]]}, {DEVNAME[key[1]]}", loc="left")
            if k % 2 == 0:
                ax.set_ylabel("True gesture")
            if k // 2 == nr - 1:
                ax.set_xlabel("Predicted gesture")
            else:
                ax.set_xticklabels([])
            cap.append(f"- ({'abcd'[k]}) {PLACE[key[0]]} {dz}, {DEVNAME[key[1]]}: accuracy {100 * acc:.1f}%, n = {n:.0f}")
        for ax in axs.ravel()[len(keys):]:
            ax.axis("off")
        _save(fig, os.path.join(mod.WYN, f"macierze_{zestaw}_{m}.png"))
    open(os.path.join(mod.WYN, "captions_matrices.md"), "w", encoding="utf-8").write("\n".join(cap) + "\n")


def _ses_en(opis):
    s = str(opis).split()
    nr = s[-1].lstrip("n") if s and s[-1].startswith("n") else ""
    return f"{PLACE.get(s[0], s[0])} {nr}".strip()


def patch_czestosc(mod):
    TOL = mod.TOL

    def rysunek_etapu(E, pasmo, path):
        ts.apply()
        f0 = E["f0"]
        fig, axs = plt.subplots(len(mod.URZ), 1, figsize=ts.size(W, 9.5), sharex=True)
        for k, (ax, dev) in enumerate(zip(axs, mod.URZ)):
            d = E["dev"].get(dev)
            ax.set_title(f"({'ab'[k]}) {DEVNAME[dev]}", loc="left")
            if not d or d["widma"] is None:
                ax.text(0.5, 0.5, "no data", transform=ax.transAxes, ha="center", va="center", color=ts.GREY)
                continue
            wd, sz = d["widma"], d["sz"]
            x = 60.0 * wd["f"]
            vis = (x >= 1.5) & (x <= 30)
            ax2 = ax.twinx()
            hit = [s for s, (fp, _) in sz.items() if abs(fp - f0) <= TOL]
            for s, w in wd["syg"].items():
                if s not in hit:
                    ax2.plot(x[vis], w[vis], color=ts.LIGHTGREY, lw=0.4, alpha=0.6)
            for s in hit:
                ax2.plot(x[vis], wd["syg"][s][vis], color=ts.ORANGE, lw=0.5, alpha=0.6)
            ax2.set_ylabel("Single signal")
            ax2.grid(False)
            ax2.set_ylim(bottom=0)
            ax.set_zorder(ax2.get_zorder() + 1)
            ax.patch.set_visible(False)
            ax.axvspan(60 * pasmo[0], 60 * pasmo[1], color=ts.GREY, alpha=0.07, lw=0)
            ax.plot(x[vis], wd["laczne"][vis], color=ts.BLACK, lw=1.2)
            ax.axvline(f0, color=ts.GREEN, ls="--", lw=1.0)
            ymax = float(np.nanmax(wd["laczne"][vis]))
            ax.plot([d["fl"]], [ymax * 1.08], marker="v", color=ts.BLACK, ms=4.5, ls="none", clip_on=False)
            ax.set_ylim(0, ymax * 1.18)
            ax.text(0.985, 0.94, f"estimate {d['fl']:.2f} {MIN1}\n{len(hit)} of {len(sz)} signals",
                    transform=ax.transAxes, ha="right", va="top", fontsize=ts.FONT_PT - 1,
                    bbox=dict(fc="white", ec="none", pad=1.5))
            ax.set_ylabel("Combined spectrum")
        axs[-1].set_xlabel(f"Frequency ({MIN1})")
        axs[-1].set_xlim(1.5, 30)
        _legend(fig, [Line2D([], [], color=ts.BLACK, lw=1.2, label="Combined spectrum (whitened)"),
                      Line2D([], [], color=ts.GREEN, ls="--", lw=1.0, label=f"Paced rate {f0:.1f} {MIN1}"),
                      Line2D([], [], color=ts.BLACK, marker="v", ms=4.5, ls="none", label="Estimated rate"),
                      Line2D([], [], color=ts.ORANGE, lw=0.9, label=f"Signal with peak within {TOL:.0f} {MIN1} of it"),
                      Line2D([], [], color=ts.LIGHTGREY, lw=0.9, label="Other signals"),
                      Patch(facecolor=ts.GREY, alpha=0.12, edgecolor="none", label="Search band")], ncol=2)
        _save(fig, path)

    def rysunek_podsumowania(P, K, path, pasmo):
        ts.apply()
        los = 100 * 2 * TOL / (60 * (pasmo[1] - pasmo[0]))
        col = {0: (ts.GREEN, "#A6DCCB"), 1: (ts.PURPLE, "#EBCBDD")}
        fig, axs = plt.subplots(1, 2, figsize=ts.size(W, 6.6), sharey=True)
        hs = []
        for k, (ax, dev) in enumerate(zip(axs, mod.URZ)):
            p = P[P.urz == dev]
            ses = list(dict.fromkeys(p.sesja))
            x = np.arange(len(ses))
            f0s = sorted(p.f0.unique(), reverse=True)
            n = 2 * len(f0s)
            w = 0.8 * ts.BAR_SCALE / n
            for j, f0 in enumerate(f0s):
                r = [p[(p.sesja == s) & (p.f0 == f0)].udzial.mean() * 100 for s in ses]
                c = [K[(K.urz == dev) & (K.sesja == s) & (K.f0 == f0)].udzial.mean() * 100 if len(K) else np.nan
                     for s in ses]
                for i, (v, fc) in enumerate(((r, col[j % 2][0]), (c, col[j % 2][1]))):
                    ax.bar(x + (2 * j + i - (n - 1) / 2) * w, v, w * ts.BAR_FILL, facecolor=fc, edgecolor="none")
                if k == 0:
                    hs += [Patch(facecolor=col[j % 2][0], edgecolor="none", label=f"Paced {f0:.1f} {MIN1}"),
                           Patch(facecolor=col[j % 2][1], edgecolor="none", label=f"No rhythm, vs {f0:.1f} {MIN1}")]
            ax.axhline(los, color=ts.BLACK, ls="--", lw=0.9)
            ax.set_xticks(x)
            ax.set_xticklabels([_ses_en(s).replace(" ", "\n") for s in ses])
            ax.tick_params(axis="x", which="both", top=False, bottom=False)
            ax.grid(axis="x", visible=False)
            ax.set_title(f"({'ab'[k]}) {DEVNAME[dev]}", loc="left")
        axs[0].set_ylabel(f"Signals with peak within\n{TOL:.0f} {MIN1} of the rate (%)")
        _legend(fig, hs + [Line2D([], [], color=ts.BLACK, ls="--", lw=0.9, label=f"Random peak ({los:.0f}%)")], ncol=3)
        _save(fig, path)

    mod.rysunek_etapu = rysunek_etapu
    mod.rysunek_podsumowania = rysunek_podsumowania


def patch_gpsense(mod):
    CS = mod.CS

    def rysuj(E, pasmo, path):
        ts.apply()
        f0 = E["f0"]
        fig, axs = plt.subplots(len(CS.URZ), 2, figsize=ts.size(W, 9.5), gridspec_kw=dict(width_ratios=[1.15, 1]))
        for row, dev in enumerate(CS.URZ):
            axt, axf = axs[row]
            d = E["dev"].get(dev)
            axt.set_title(f"({'ac'[row]}) {DEVNAME[dev]}, waveform", loc="left")
            axf.set_title(f"({'bd'[row]}) {DEVNAME[dev]}, spectrum", loc="left")
            if d is None or "brak" in d:
                for ax in (axt, axf):
                    ax.text(0.5, 0.5, "no GPSense waveform", transform=ax.transAxes, ha="center", va="center",
                            color=ts.GREY)
                continue
            t, x = d["t"], d["x"]
            for tw in E["wdech"] - E["t0"]:
                axt.axvline(tw, color=ts.GREEN, lw=0.6, alpha=0.8)
            axt.plot(t, x, color=DEVCOL[dev], lw=0.8)
            if len(d["pk"]):
                axt.plot(t[d["pk"]], x[d["pk"]], "v", color=ts.BLACK, ms=3.5, ls="none")
            axt.set_xlim(0, E["t1"] - E["t0"])
            axt.set_ylabel("Waveform (a.u.)")
            vis = (d["fw"] >= 1.5) & (d["fw"] <= 30)
            axf.axvspan(60 * pasmo[0], 60 * pasmo[1], color=ts.GREY, alpha=0.07, lw=0)
            wd = d["wd"]
            if wd is not None:
                xx = 60 * wd["f"]
                v2 = (xx >= 1.5) & (xx <= 30)
                lz = wd["laczne"] / np.nanmedian(wd["laczne"][wd["m"]])
                axf.plot(xx[v2], lz[v2] * np.nanmax(d["P"][vis]) / max(np.nanmax(lz[v2]), 1e-9),
                         color=ts.GREY, lw=0.8, ls="--")
            axf.plot(d["fw"][vis], d["P"][vis], color=DEVCOL[dev], lw=1.1)
            axf.axvline(f0, color=ts.GREEN, ls="--", lw=1.0)
            txt = f"{len(d['pk'])} peaks"
            if np.isfinite(d["fpk"]):
                axf.axvline(d["fpk"], color=ts.BLACK, lw=0.9)
                txt += f": {d['fpk']:.2f} {MIN1}"
            axf.text(0.97, 0.94, txt, transform=axf.transAxes, ha="right", va="top", fontsize=ts.FONT_PT - 1,
                     bbox=dict(fc="white", ec="none", pad=1.5))
            axf.set_ylabel("Power / band median")
            axf.set_xlim(1.5, 30)
            axf.set_ylim(0, 1.15 * np.nanmax(d["P"][vis]))
        axs[-1, 0].set_xlabel("Time in stage (s)")
        axs[-1, 1].set_xlabel(f"Frequency ({MIN1})")
        _legend(fig, [(Line2D([], [], color=ts.BLUE, lw=1.1, label="GPSense, LC29H")),
                      Line2D([], [], color=ts.VERMILLION, lw=1.1, label="GPSense, Pixel 8 Pro"),
                      Line2D([], [], color=ts.BLACK, marker="v", ms=3.5, ls="none", label="Detected peak"),
                      Line2D([], [], color=ts.GREEN, lw=0.6, label="Inhale cue"),
                      Line2D([], [], color=ts.GREEN, ls="--", lw=1.0, label=f"Paced rate {f0:.1f} {MIN1}"),
                      Line2D([], [], color=ts.BLACK, lw=0.9, label="Rate from peaks"),
                      Line2D([], [], color=ts.GREY, ls="--", lw=0.8, label="Combined spectrum (rescaled)")], ncol=3)
        _save(fig, path)

    mod.rysuj = rysuj
