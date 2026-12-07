import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import paths
import presence_tables as TA
from event_analysis import czytaj_zdarzenia, czytaj_lc29h, czytaj_pixel

TAU = np.arange(-20, 51)
OKNO = (TAU >= 3) & (TAU <= 27)
GLOWNY = "odl15"
ETAPY = [("kontrola", "PRZED 0.2–0.3 m (control)", "#0072B2", "--"),
         ("odl10", "O10 1,0 m", "#009E73", "--"),
         ("odl15", "O15 1,5 m", "#D55E00", "-"),
         ("negatyw", "BOK10 (negatyw)", "#7f7f7f", ":")]
OPIS = {e: o for e, o, _, _ in ETAPY}
KOLE = {e: k for e, _, k, _ in ETAPY}
rng = np.random.default_rng(1911)


def baza(y, idx, t0, t1, sas, marg):
    b = []
    for s0, s1 in sas:
        if s1 <= t0 + 0.5:
            s0 = max(s0, t0 - 30)
        else:
            s1 = min(s1, t1 + 30)
        b.append(TA.okno(y, idx, s0 + marg, s1 - marg))
    b = np.concatenate(b) if b else np.array([])
    return float(np.median(b)) if len(b) >= 5 else None


def przebieg(y, idx, t0, mb):
    out = np.full(len(TAU), np.nan)
    if mb is None:
        return out
    for i, t in enumerate(TAU):
        w = TA.okno(y, idx, t0 + t - 0.5, t0 + t + 0.5)
        if len(w):
            out[i] = np.clip(np.median(w) - mb, -TA.CLIP, TA.CLIP)
    return out


def widocznosc(med, lo, hi):
    pod = (med < lo) & OKNO
    nad = (med > hi) & OKNO
    if np.any(pod[:-1] & pod[1:]):
        return "spadek", int(pod.sum()), int(nad.sum())
    if np.any(nad[:-1] & nad[1:]):
        return "WZROST", int(pod.sum()), int(nad.sum())
    return "niewidoczna", int(pod.sum()), int(nad.sum())


def dane_urz(U, klucze, zd, a):
    tl = TA.pseudo(zd, 30, 30, 30.0)
    idx = U["idx"]
    out = {}
    for k in klucze:
        y = U["syg"][k]["y"]
        d = {}
        for etap, *_ in ETAPY:
            ev = [e for e in U["zda"] if e[0] == etap]
            d[etap] = np.array([przebieg(y, idx, e[1], baza(y, idx, e[1], e[2], e[3], a.margines)) for e in ev]
                               ).reshape(-1, len(TAU))
        d["tlo"] = np.array([przebieg(y, idx, q[0], baza(y, idx, q[0], q[1], q[2], a.margines)) for q in tl]
                            ).reshape(-1, len(TAU))
        out[k] = d
    sr = {}
    for e in [x[0] for x in ETAPY] + ["tlo"]:
        st = np.stack([out[k][e] for k in klucze])
        sr[e] = np.nanmean(st, 0) if st.size else st.reshape(0, len(TAU))
    out["SREDNIA"] = sr
    return out


def panel(ax, d, tytul, p, nazwa):
    tlo = d["tlo"]
    ok = np.isfinite(tlo).sum(0) >= 5
    lo = np.where(ok, np.nanpercentile(tlo, 5, 0), np.nan)
    hi = np.where(ok, np.nanpercentile(tlo, 95, 0), np.nan)
    ax.axvspan(0, 30, color="#fbe3d4", zorder=0)
    ax.fill_between(TAU, lo, hi, color="0.78", lw=0, zorder=1)
    ev = d[GLOWNY]
    for x in ev:
        ax.plot(TAU, x, color=KOLE[GLOWNY], lw=0.6, alpha=0.45, zorder=2)
    meds = {}
    for e, _, kol, ls in ETAPY:
        if len(d[e]) and np.isfinite(d[e]).any():
            meds[e] = np.nanmedian(d[e], 0)
            ax.plot(TAU, meds[e], color=kol, lw=2.4 if e == GLOWNY else 1.4, ls=ls, zorder=4 if e == GLOWNY else 3)
    ax.axhline(0, color="0.35", lw=0.7)
    ax.set_xlim(TAU[0], TAU[-1])
    ax.set_title(tytul, fontsize=8.5)
    txt = []
    if GLOWNY in meds:
        v, n_pod, n_nad = widocznosc(meds[GLOWNY], lo, hi)
        m_ok = np.nanmedian(meds[GLOWNY][OKNO])
        brak = float(np.mean(~np.isfinite(ev[:, OKNO]))) if len(ev) else np.nan
        dod = int(np.sum(np.nanmedian(ev[:, OKNO], 1) > 0)) if len(ev) else 0
        txt.append(f"O15: {v} (s below / above the band: {n_pod} / {n_nad})")
        txt.append(f"window median {m_ok:+.1f} dB; events with median > 0: {dod}/{len(ev)}; missing samples {brak:.0%}")
        p(f"    {nazwa:28s} O15 {v:11s} (below/above the band {n_pod}/{n_nad} s), window median {m_ok:+.1f} dB, "
          f"events > 0: {dod}/{len(ev)}, missing {brak:.0%}; background band in the window "
          f"{np.nanmedian(lo[OKNO]):+.1f}..{np.nanmedian(hi[OKNO]):+.1f} dB (n tla {len(tlo)})"
          + "".join(f"; {e} {np.nanmedian(meds[e][OKNO]):+.1f}" for e in meds if e != GLOWNY))
    ax.text(0.01, 0.03, "\n".join(txt), transform=ax.transAxes, fontsize=7, va="bottom",
            bbox=dict(fc="white", ec="none", alpha=0.8))


def main():
    ap = argparse.ArgumentParser(description="Rysunki: dlaczego AUC obecnosci 1,5 m < 0,5")
    ap.add_argument("katalog")
    ap.add_argument("--pixel")
    ap.add_argument("--m", type=int, default=3)
    ap.add_argument("--obecnosc", type=float, default=0.9)
    ap.add_argument("--margines", type=float, default=3.0)
    ap.add_argument("--krok", type=float, default=5.0)
    a = ap.parse_args()
    k = a.katalog
    out_dir = os.path.join(k, "auc_rysunki")
    os.makedirs(out_dir, exist_ok=True)
    ses = os.path.basename(os.path.normpath(k))
    zd = czytaj_zdarzenia(os.path.join(k, "zdarzenia.csv"))
    data = dt.datetime.fromtimestamp(zd[0]["t0"], dt.timezone.utc)
    print("LC29H: reading raw.bin ...")
    U = {TA.LC: TA.przygotuj(TA.LC, czytaj_lc29h(os.path.join(k, "raw.bin"), data), zd, a)}
    if a.pixel:
        print("Pixel: reading log ...")
        U[TA.PX] = TA.przygotuj(TA.PX, czytaj_pixel(a.pixel), zd, a)
    wyb, _ = TA.wybory(U, a)
    buf = []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)

    p(f"auc_presence_figures.py v1 - session {ses}; own variant, M = {a.m}, presence {a.obecnosc:.0%}, "
      f"margin {a.margines:g} s; waveform evaluation window +3..+27 s; non-overlapping background 30 s")
    urz = list(U)
    D, RES, KL = {}, {}, {}
    for n in urz:
        KL[n] = wyb["wlasny"][n][:a.m]
        RES[n] = TA.ocen(U[n], KL[n], zd, a)
        D[n] = dane_urz(U[n], KL[n], zd, a)
        p(f"\n{n}: sygnaly " + ", ".join(f"{TA.nazwa_k(x)} (kontrola {U[n]['syg'][x]['d']:+.1f} dB)" for x in KL[n]))
        p("  REGRESJA AUC (tabela_a_v3, Pixel odl15 0,31, LC29H 0,61): " + ", ".join(
            f"{e} {m['auc']:.2f}" for e, m in RES[n].items() if m))
        for x in KL[n]:
            panel(plt.figure().add_subplot(), D[n][x], "", p, TA.nazwa_k(x))
            plt.close("all")
        panel(plt.figure().add_subplot(), D[n]["SREDNIA"], "", p, "mean of 3 signals")
        plt.close("all")


    nr = a.m + 1
    fig, axes = plt.subplots(nr, len(urz), figsize=(7.2 * len(urz), 2.75 * nr + 1.4), squeeze=False, sharex=True)
    for c, n in enumerate(urz):
        wiersze = KL[n] + ["SREDNIA"]
        for r in range(nr):
            ax = axes[r, c]
            if r >= len(wiersze):
                ax.axis("off")
                continue
            x = wiersze[r]
            if x == "SREDNIA":
                t = f"{n}: mean of 3 signals = result in tabela_a (AUC O15 " \
                    f"{RES[n][GLOWNY]['auc']:.2f})" if RES[n].get(GLOWNY) else f"{n}: mean of 3 signals"
            else:
                t = f"{n}: {TA.nazwa_k(x)} (na kontroli {U[n]['syg'][x]['d']:+.1f} dB)"
            panel(ax, D[n][x], t, lambda *_: None, "")
            if c == 0:
                ax.set_ylabel("C/N0 − event baseline [dB]")
        axes[-1, c].set_xlabel("s from the start of the event (the person steps onto the marker)")
    h = [Line2D([], [], color=k_, lw=2.4 if e == GLOWNY else 1.4, ls=ls, label=o + (" — mediana" if e != GLOWNY else
                                                                                     " — median (thin = events)"))
         for e, o, k_, ls in ETAPY] + [Patch(color="0.78", label="background (empty room) 5–95%"),
                                        Patch(color="#fbe3d4", label="zdarzenie 30 s")]
    fig.legend(handles=h, loc="upper center", ncol=3, fontsize=8.5, frameon=False,
               bbox_to_anchor=(0.5, 1 - 0.35 / (2.75 * nr + 1.4)))
    fig.suptitle(f"Presence of a person at 1.5 m (O15) on the signals that see the person best in the control — {ses}\n"
                 "phase not shown: tabela_a reads only C/N0; the Pixel loses ADR in the room next to the person",
                 fontsize=11, fontweight="bold", y=0.998)
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.95 / (2.75 * nr + 1.4)))
    fig.savefig(os.path.join(out_dir, f"przebiegi_{ses}.png"), dpi=120)
    plt.close(fig)


    fig, axes = plt.subplots(2, len(urz), figsize=(7.2 * len(urz), 8.2), squeeze=False)
    for c, n in enumerate(urz):
        ax = axes[0, c]
        etapy = [e for e, *_ in ETAPY if RES[n].get(e)]
        tl = np.array(RES[n][GLOWNY]["tl"]) if RES[n].get(GLOWNY) else np.array([])
        if len(tl):
            ax.axhspan(np.percentile(tl, 5), np.percentile(tl, 95), color="0.85", zorder=0)
            ax.axhline(np.median(tl), color="0.5", lw=1, ls="--", zorder=1)
        for i, e in enumerate(etapy):
            m = RES[n][e]
            ze = np.array(m["ze"])
            ax.scatter(i + rng.uniform(-0.15, 0.15, len(ze)), ze, s=34, color=KOLE[e], edgecolor="k", lw=0.4, zorder=3)
            ax.plot([i - 0.25, i + 0.25], [np.median(ze)] * 2, color="k", lw=2, zorder=4)
            ax.text(i, 1.02, f"AUC {m['auc']:.2f}", transform=ax.get_xaxis_transform(), ha="center", fontsize=8)
        ax.set_xticks(range(len(etapy)), [OPIS[e] for e in etapy], fontsize=7.5)
        ax.axhline(0, color="0.35", lw=0.7)
        ax.set_ylabel("event score = mean delta of 3 signals [dB]\n(lower = detection)")
        ax.set_title(f"{n}: score of each event; grey = background 5–95% (30 s events), line = background median",
                     fontsize=8.5, pad=16)
        ax = axes[1, c]
        ev = [e for e in U[n]["zda"] if e[0] == GLOWNY]
        tlq = TA.pseudo(zd, 30, 30, a.krok)
        for j, x in enumerate(KL[n]):
            y = U[n]["syg"][x]["y"]
            dt_ = [TA.delta(y, U[n]["idx"], q[0], q[1], q[2], a.margines) for q in tlq]
            dt_ = [v for v in dt_ if v is not None]
            de = [TA.delta(y, U[n]["idx"], e[1], e[2], e[3], a.margines) for e in ev]
            de = [v for v in de if v is not None]
            if dt_:
                bp = ax.boxplot([dt_], positions=[j], widths=0.5, showfliers=False, patch_artist=True)
                bp["boxes"][0].set(facecolor="0.85")
            ax.scatter(j + rng.uniform(-0.12, 0.12, len(de)), de, s=36, color=KOLE[GLOWNY], edgecolor="k", lw=0.4,
                       zorder=3)
            dod = sum(1 for v in de if v > 0)
            ax.text(j, 1.02, f"> 0: {dod}/{len(de)}", transform=ax.get_xaxis_transform(), ha="center", fontsize=8)
            p(f"  {n} {TA.nazwa_k(x)}: delty O15 " + ", ".join(f"{v:+.1f}" for v in de)
              + f"; background median {np.median(dt_) if dt_ else np.nan:+.1f}, 5-95% "
              f"{np.percentile(dt_, 5) if dt_ else np.nan:+.1f}..{np.percentile(dt_, 95) if dt_ else np.nan:+.1f} dB")
        ax.axhline(0, color="0.35", lw=0.7)
        ax.set_xticks(range(len(KL[n])), [TA.nazwa_k(x) for x in KL[n]], fontsize=8)
        ax.set_ylabel("signal delta [dB]")
        ax.set_title(f"{n}: O15 — delta of each signal in each event (dots) vs the background of that signal (box)",
                     fontsize=8.5, pad=16)
    fig.suptitle(f"Why the 1.5 m presence AUC < 0.5 — {ses} (values from tabela_a v3.1, unchanged)", fontsize=11,
                 fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"wyniki_{ses}.png"), dpi=120)
    plt.close(fig)

    p("\nHOW TO READ (criteria fixed before the results):\n"
      " - 'O15 invisible': the O15 median within the background band (fig. 1) and the O15 dots in the grey band (fig. 2) -> AUC < 0.5\n"
      "   with 6 events = chance (compare H1 in auc_presence.py).\n"
      " - 'O15 inverted': the O15 median ABOVE the background band (INCREASE) on most of the 3 signals, while PRZED and O10 are below\n"
      "   -> the person at 1.5 m does not block these satellites but changes the interference (reflection from the body).\n"
      " - Increase on a single signal only -> AUC < 0.5 comes from one signal (H2 in auc_presence.py, AUC per signal).\n"
      " - Many missing samples in O15 -> check H3 (fades of -15 dB).")
    open(os.path.join(out_dir, "raport.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")
    print("\nzapisano: " + out_dir)


if __name__ == "__main__":
    main()
