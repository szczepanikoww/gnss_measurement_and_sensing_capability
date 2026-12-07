import os, sys, io
import numpy as np, pandas as pd
import matplotlib
import paths
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
import data_counting as D

_K = 'zliczanie_podnosne'
TU = paths.wyniki(_K)
OUT = os.path.join(TU, "wyniki"); os.makedirs(OUT, exist_ok=True)
MARG, CLIP, OBEC = 3, 15.0, 0.9
N_PERM_Z, N_PERM_P = 2000, 500
rng = np.random.default_rng(0)

KOL = {0: "#9a9893", 1: "#2a78d6", 2: "#eb6834", 3: "#1baf7a"}
ETY = {0: "tło", 1: "1 osoba", 2: "2 osoby", 3: "3 osoby"}
INK, INK2 = "#0b0b0b", "#52514e"
plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": "#c9c7c1", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": "#ecebe7",
                     "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": "white", "axes.facecolor": "white", "legend.frameon": False,
                     "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left"})
DIV = LinearSegmentedColormap.from_list("d", ["#b8451a", "#eb6834", "#f2f1ee", "#2a78d6", "#184f95"])


def lin(d_db):
    return 10 ** (np.asarray(d_db, float) / 20.0)


def okno(mat, a, b):
    return mat.loc[int(np.ceil(a + MARG)): int(np.floor(b - MARG))]


def zdarzenie(mat, ev, bazy):
    w = okno(mat, *ev)
    mb = pd.concat([okno(mat, a, b) for a, b in bazy]).median()
    d = (w.median() - mb).clip(-CLIP, CLIP)
    zanik = (w.notna().mean() < 0.2) & mb.notna()
    d[zanik] = -CLIP
    p = (w - mb).clip(-CLIP, CLIP)
    p = p.fillna(d)
    return d, p


def przygotuj(sesja, dev):
    z = D.zdarzenia(sesja).reset_index(drop=True)
    cn, geo = D.urzadzenie(sesja, dev)
    tlo = [(r.t0, r.t1) for r in z[z.stan == "PUSTY_POKOJ"].itertuples()]
    obec = pd.concat([cn.loc[int(a):int(b)] for a, b in tlo]).notna().mean()
    sig = sorted(obec[obec >= OBEC].index)
    sat = lambda k: k.rsplit(" ", 1)[0]
    az = pd.Series({k: geo.az.get(sat(k), np.nan) for k in sig})
    el = pd.Series({k: geo.el.get(sat(k), np.nan) for k in sig})
    sig = list(az.sort_values(kind="stable").index)
    az, el = az[sig], el[sig]
    mat = cn[sig]

    def sasiedzi(i, stan="SPOCZYNEK", krok=1):
        return [(z.t0[j], z.t1[j]) for j in (i - krok, i + krok) if 0 <= j < len(z) and z.stan[j] == stan]

    ev, kon = [], []
    for i, r in z.iterrows():
        if r.stan in ("N1", "N2", "N3"):
            d, p = zdarzenie(mat, (r.t0, r.t1), sasiedzi(i))
            ev.append(dict(n=int(r.stan[1]), t0=r.t0, d=d, p=p))
        elif r.stan == "SPOCZYNEK":
            b = sasiedzi(i, "SPOCZYNEK", 2)
            if len(b) == 2:
                d, p = zdarzenie(mat, (r.t0, r.t1), b)
                kon.append(dict(n=int(r.etap[-1]), t0=r.t0, d=d, p=p))
    ps, pp = [], []
    for a, b in tlo:
        for s in np.arange(a + 30, b - 60 + 1, 5):
            d, p = zdarzenie(mat, (s, s + 30), [(s - 30, s), (s + 30, s + 60)])
            ps.append(d); pp.append(p)
    return dict(sesja=sesja, dev=dev, sig=sig, az=az, el=el, z=z,
                E=pd.DataFrame([e["d"] for e in ev])[sig], lab=np.array([e["n"] for e in ev]),
                Ep=[e["p"][sig] for e in ev], t_ev=np.array([e["t0"] for e in ev]),
                K=pd.DataFrame([e["d"] for e in kon])[sig], klab=np.array([e["n"] for e in kon]),
                Kp=[e["p"][sig] for e in kon],
                T=pd.DataFrame(ps)[sig], Tp=pd.concat(pp)[sig])


def pary(sig):
    s = pd.Index(sig); sats = s.str.rsplit(" ", n=1).str[0]
    out = []
    for st in pd.unique(sats):
        k1, k5 = st + " L1", st + " L5"
        if k1 in sig and k5 in sig:
            out.append((k1, k5))
    return out


def cechy(df, zestaw, sig):
    df = df.fillna(0.0)
    if zestaw == "wszystkie":
        return lin(df[sig].values)
    if zestaw in ("L1", "L5"):
        return lin(df[[k for k in sig if k.endswith(zestaw)]].values)
    pr = pary(sig)
    return lin(df[[a for a, _ in pr]].values - df[[b for _, b in pr]].values)


def centroid_loo(X, grp, lab, skala):
    Xs = X / skala
    klasy = np.unique(lab); ylab = lab[grp]
    pred_z = np.empty(len(lab), int); ok_p = 0
    for g in range(len(lab)):
        tr, te = grp != g, grp == g
        C = np.stack([Xs[tr & (ylab == k)].mean(0) for k in klasy])
        dist = ((Xs[te][:, None, :] - C[None]) ** 2).sum(-1)
        pk = klasy[dist.argmin(1)]
        ok_p += np.sum(pk == lab[g])
        v, c = np.unique(pk, return_counts=True)
        pred_z[g] = v[c.argmax()]
    return float(np.mean(pred_z == lab)), ok_p / len(X), pred_z


def ocen(Xz, Xp, grp, lab, skala_z, skala_p, n_perm_z, n_perm_p):
    gz = np.arange(len(lab))
    acc_z, _, pz = centroid_loo(Xz, gz, lab, skala_z)
    acc_pz, acc_pp, pp = centroid_loo(Xp, grp, lab, skala_p)
    perm_z = [centroid_loo(Xz, gz, rng.permutation(lab), skala_z)[0] for _ in range(n_perm_z)]
    perm_p = [centroid_loo(Xp, grp, rng.permutation(lab), skala_p)[0] for _ in range(n_perm_p)]
    pv = lambda a, P: (1 + np.sum(np.array(P) >= a - 1e-12)) / (1 + len(P))
    return dict(z=acc_z, z_p=pv(acc_z, perm_z), z_pred=pz,
                pz=acc_pz, pz_p=pv(acc_pz, perm_p), pp=acc_pp, p_pred=pp)


def skala(Xt):
    return np.maximum(np.nanstd(Xt, 0), 0.02)


def klasyfikacja(R, zestaw):
    sig = [k for k in R["sig"] if R["E"][k].notna().mean() >= 0.8]
    if zestaw == "L1-L5" and len(pary(sig)) < 2:
        return None
    if zestaw in ("L1", "L5") and sum(k.endswith(zestaw) for k in sig) < 2:
        return None
    sz = skala(cechy(R["T"], zestaw, sig)); sp = skala(cechy(R["Tp"], zestaw, sig))
    wyn = {}
    for nm, E, P, lab in (("osoby", R["E"], R["Ep"], R["lab"]), ("kontrola", R["K"], R["Kp"], R["klab"])):
        if len(np.unique(lab)) < 2:
            continue
        Xz = cechy(E, zestaw, sig)
        Xp = np.vstack([cechy(p, zestaw, sig) for p in P])
        grp = np.concatenate([np.full(len(p), i) for i, p in enumerate(P)])
        wyn[nm] = ocen(Xz, Xp, grp, lab, sz, sp, N_PERM_Z, N_PERM_P)
        wyn[nm]["n_cech"] = Xz.shape[1]; wyn[nm]["n_ev"] = len(lab)
    return wyn


def reagujace(R):
    prog = R["T"].quantile(0.05)
    f = lambda df: (df <= prog).mean(axis=1).values
    return f(R["E"]), f(R["T"]), f(R["K"]), prog


def spearman(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~np.isnan(x) & ~np.isnan(y)
    if ok.sum() < 4 or np.ptp(x[ok]) == 0 or np.ptp(y[ok]) == 0:
        return float("nan")
    rx, ry = pd.Series(x[ok]).rank().values, pd.Series(y[ok]).rank().values
    return float(np.corrcoef(rx, ry)[0, 1])


def perm_rho(x, y, n=5000):
    r = spearman(x, y)
    P = np.array([spearman(rng.permutation(x), y) for _ in range(n)])
    return r, (1 + np.sum(np.abs(P) >= abs(r) - 1e-12)) / (n + 1)


def auc_lo(pos, neg):
    pos, neg = np.sort(np.asarray(pos)), np.sort(np.asarray(neg))
    lt = np.searchsorted(neg, pos, "right"); le = np.searchsorted(neg, pos, "left")
    return float(np.mean((len(neg) - lt) + 0.5 * (lt - le)) / len(neg))


def nazwa_urz(dev):
    return "LC29H" if dev == "LC29H" else "Pixel 8 Pro"


def p1_kropki(RR, sesja):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, R in zip(axes, RR):
        klasy = sorted(np.unique(R["lab"]))
        E, T = lin(R["E"].values), lin(R["T"].values)
        n_kl = E[R["lab"] == klasy[0]].size
        tv = T.ravel(); tv = tv[~np.isnan(tv)]
        tplot = rng.choice(tv, size=min(n_kl, len(tv)), replace=False)
        prog = np.percentile(tv, 5)
        dane = [(0, tplot, tv)] + [(k, E[R["lab"] == k].ravel(), E[R["lab"] == k].ravel()) for k in klasy]
        for x, v, vall in dane:
            ax.scatter(x + rng.uniform(-0.28, 0.28, len(v)), v, s=7, color=KOL[x], alpha=0.45, lw=0, zorder=2)
            q1, q2, q3 = np.nanpercentile(vall, [25, 50, 75])
            ax.add_patch(plt.Rectangle((x - 0.34, q1), 0.68, q3 - q1, fill=False, ec=INK, lw=1, zorder=4))
            ax.hlines(q2, x - 0.34, x + 0.34, color=INK, lw=1.8, zorder=5)
            frac = np.mean(vall <= prog)
            ax.text(x, 2.17, f"{frac:.0%} < threshold", ha="center", va="top", fontsize=8, color=INK2)
            if x:
                ax.text(x, 0.05, f"AUC {auc_lo(vall, tv):.2f}", ha="center", fontsize=8, color=INK2)
        ax.axhline(prog, color=INK2, lw=1, ls=":"); ax.axhline(1, color=GR_LINE, lw=1)
        ax.text(-0.55, prog - 0.03, "threshold = 5% of background", fontsize=7.5, color=INK2, va="top")
        ax.set_xticks([0] + klasy, [f"tło\n(losowe {len(tplot)} z {len(tv)})"] +
                      [f"{ETY[k]}\n({np.sum(R['lab'] == k)} × {E.shape[1]} sygn.)" for k in klasy])
        ax.set_xlim(-0.6, len(klasy) + 0.5); ax.set_ylim(0, 2.2)
        ax.set_title(f"{nazwa_urz(R['dev'])}: {E.shape[1]} signals (subcarriers)")
    axes[0].set_ylabel("relative amplitude A / A₀ (linear)\n1 = unchanged")
    fig.suptitle(f"{sesja} — {D.SES[sesja]['opis']}: 1 dot = 1 signal in 1 event (no satellite averaging)",
                 x=0.01, ha="left", fontweight="bold", fontsize=10.5)
    fig.tight_layout(); fig.savefig(f"{OUT}/P1_kropki_{sesja}.png", dpi=150, bbox_inches="tight"); plt.close(fig)


GR_LINE = "#c9c7c1"


def p2_csi(RR, sesja):
    fig, axes = plt.subplots(len(RR), 1, figsize=(13, 3.6 * len(RR)))
    for ax, R in zip(np.atleast_1d(axes), RR):
        sig = R["sig"]; x = np.arange(len(sig))
        klasy = sorted(np.unique(R["lab"]))
        T = lin(R["Tp"].values)
        ax.fill_between(x, np.nanpercentile(T, 10, 0), np.nanpercentile(T, 90, 0), color=KOL[0], alpha=0.25, lw=0,
                        label="background: 10th–90th percentile of samples")
        for k in klasy:
            P = lin(np.vstack([R["Ep"][i].values for i in np.where(R["lab"] == k)[0]]))
            ax.plot(x, np.nanmean(P, 0), color=KOL[k], lw=1.8, marker="o", ms=4, label=f"{ETY[k]} (mean of {len(P)} samples)")
        ax.axhline(1, color=INK2, lw=0.8)
        lab = [f"{s}  {R['az'][s]:.0f}°" if R['az'][s] == R['az'][s] else f"{s}  ?" for s in sig]
        ax.set_xticks(x, lab, rotation=90, fontsize=6.5); ax.set_xlim(-0.6, len(sig) - 0.4)
        ax.set_ylabel("A / A₀ (linear)")
        ax.set_title(f"{nazwa_urz(R['dev'])}: amplitude profile across signals (X axis = subcarriers by satellite azimuth)")
        ax.legend(fontsize=8, ncol=4, loc="lower left")
    fig.suptitle(f"{sesja} — “CSI-like” profile: amplitude of each signal with 0/1/2/3 people (1 Hz samples)",
                 x=0.01, ha="left", fontweight="bold", fontsize=10.5)
    fig.tight_layout(); fig.savefig(f"{OUT}/P2_profil_csi_{sesja}.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def p3_mapa(RR, sesja):
    fig, axes = plt.subplots(len(RR), 1, figsize=(13, 3.0 * len(RR)))
    for ax, R in zip(np.atleast_1d(axes), RR):
        o = np.lexsort((R["t_ev"], R["lab"]))
        M = R["E"].values[o]
        im = ax.imshow(M, aspect="auto", cmap=DIV, norm=TwoSlopeNorm(0, -6, 6), interpolation="nearest")
        ax.set_yticks(range(len(o)), [f"N{R['lab'][i]}" for i in o], fontsize=7)
        ax.set_xticks(range(len(R["sig"])), R["sig"], rotation=90, fontsize=6.5); ax.grid(False)
        for b in np.where(np.diff(R["lab"][o]))[0]:
            ax.axhline(b + 0.5, color="white", lw=2)
        ax.set_title(f"{nazwa_urz(R['dev'])}: C/N0 change of each signal in each event [dB] (rows by number of people, then time)")
        fig.colorbar(im, ax=ax, fraction=0.015, pad=0.01, label="Δ [dB]")
    fig.suptitle(f"{sesja} — do events with the same number of people have a similar “fingerprint” across satellites?",
                 x=0.01, ha="left", fontweight="bold", fontsize=10.5)
    fig.tight_layout(); fig.savefig(f"{OUT}/P3_mapa_{sesja}.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def p4_l1l5(RR, sesja):
    fig, axes = plt.subplots(1, len(RR), figsize=(5.2 * len(RR), 4.6))
    out = {}
    for ax, R in zip(np.atleast_1d(axes), RR):
        pr = pary(R["sig"])
        a, b = [p[0] for p in pr], [p[1] for p in pr]
        T1, T5 = R["T"][a].values.ravel(), R["T"][b].values.ravel()
        ok = ~np.isnan(T1) & ~np.isnan(T5)
        ax.scatter(T1[ok], T5[ok], s=5, color=KOL[0], alpha=0.25, lw=0, label="tło")
        rr = {"tło": spearman(T1[ok], T5[ok])}
        for k in sorted(np.unique(R["lab"])):
            E1, E5 = R["E"][a].values[R["lab"] == k].ravel(), R["E"][b].values[R["lab"] == k].ravel()
            ax.scatter(E1, E5, s=16, color=KOL[k], alpha=0.75, lw=0.5, edgecolor="white", label=ETY[k])
            rr[ETY[k]] = spearman(E1, E5)
        ax.plot([-CLIP, CLIP], [-CLIP, CLIP], color=INK2, lw=0.8, ls=":")
        ax.set_xlim(-10, 6); ax.set_ylim(-10, 6)
        ax.set_xlabel("Δ C/N0 on L1 / E1 / B1 [dB]"); ax.set_ylabel("Δ C/N0 on L5 / E5a / B2a [dB]")
        ax.set_title(f"{nazwa_urz(R['dev'])}: {len(pr)} satellites with L1 and L5\n" +
                     "ρ(L1,L5): " + ", ".join(f"{k} {v:+.2f}" for k, v in rr.items()), fontsize=9)
        ax.legend(fontsize=8, loc="lower right")
        out[R["dev"]] = (len(pr), rr)
    fig.suptitle(f"{sesja} — same satellite, two frequencies: do L1 and L5 respond together?",
                 x=0.01, ha="left", fontweight="bold", fontsize=10.5)
    fig.tight_layout(); fig.savefig(f"{OUT}/P4_L1_L5_{sesja}.png", dpi=150, bbox_inches="tight"); plt.close(fig)
    return out


def p5_klasyf(KL, szansa):
    rows = [(s, d) for s, d in KL]
    zest = ["wszystkie", "L1", "L5", "L1-L5"]
    fig, axes = plt.subplots(1, len(rows), figsize=(3.6 * len(rows), 3.9), sharey=True)
    for ax, key in zip(axes, rows):
        x = np.arange(len(zest))
        for j, zs in enumerate(zest):
            w = KL[key].get(zs)
            if not w:
                ax.text(j, 0.05, "no\npairs", ha="center", fontsize=7, color=INK2); continue
            for dx, poz, wz, kol, hatch in ((-0.2, "z", "osoby", KOL[1], None), (0.2, "pz", "osoby", KOL[2], None)):
                v = w["osoby"][poz]; p = w["osoby"][poz + "_p"]
                ax.bar(j + dx, v, 0.38, color=kol, zorder=2)
                top = v
                if "kontrola" in w:
                    c = w["kontrola"][poz]; top = max(v, c)
                    ax.hlines(c, j + dx - 0.19, j + dx + 0.19, color=INK, lw=2, zorder=3)
                ax.text(j + dx, top + 0.02, f"{v:.0%}\np {p:.2f}".replace(".", ","), ha="center", fontsize=6.5, color=INK)
        ax.axhline(szansa[key[0]], color=INK2, ls="--", lw=1)
        ax.set_xticks(x, zest, fontsize=8); ax.set_ylim(0, 1.15)
        ax.set_title(f"{key[0]} · {nazwa_urz(key[1])}", fontsize=9.5)
    axes[0].set_ylabel("people-count accuracy (leave-one-event-out)")
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    fig.legend(handles=[Patch(color=KOL[1], label="1 vector per event (median)"),
                        Patch(color=KOL[2], label="1 Hz samples like CSI packets (voting)"),
                        Line2D([], [], color=INK, lw=2, label="time control: rests by block"),
                        Line2D([], [], color=INK2, ls="--", label="chance")],
               loc="lower center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    fig.suptitle("Classification of the number of people on the signal vector (nearest centroid)", x=0.01, ha="left",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig(f"{OUT}/P5_klasyfikacja.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def main():
    buf = io.StringIO()

    def p(*a):
        s = " ".join(str(x) for x in a); print(s); buf.write(s + "\n")

    p("counting_csi.py v1 - people counting, satellite = subcarrier; linear amplitude A/A0 = 10^(dC/N0 / 20)")
    p("delta relative to neighbouring rests; background = 30 s pseudo-events in the empty room (step 5 s)")
    KL, szansa, csv = {}, {}, []
    for sesja in ("b", "b2"):
        RR = [przygotuj(sesja, dev) for dev in ("LC29H", "Pixel")]
        szansa[sesja] = 1 / len(np.unique(RR[0]["lab"]))
        p(f"\n{'=' * 100}\n{sesja}: {D.SES[sesja]['opis']}")
        p1_kropki(RR, sesja); p2_csi(RR, sesja); p3_mapa(RR, sesja); l15 = p4_l1l5(RR, sesja)
        for R in RR:
            dev = R["dev"]; klasy = sorted(np.unique(R["lab"]))
            n1 = sum(k.endswith("L1") for k in R["sig"]); n5 = sum(k.endswith("L5") for k in R["sig"])
            p(f"\n--- {dev}: signals (present >= 90% in background) {len(R['sig'])} (L1 {n1}, L5 {n5}, L1/L5 pairs {len(pary(R['sig']))}); "
              f"events {len(R['lab'])}, background pseudo-events {len(R['T'])}, rests for control {len(R['klab'])}")
            tv = lin(R["T"].values).ravel(); tv = tv[~np.isnan(tv)]; prog = np.percentile(tv, 5)
            p(f"  [P1] dots = signal x event; threshold = 5th percentile of background A/A0 {prog:.3f} ({20*np.log10(prog):+.1f} dB)")
            for k in klasy:
                v = lin(R["E"].values[R["lab"] == k]).ravel()
                p(f"     {ETY[k]:<8}: dots {len(v):4d}, median A/A0 {np.nanmedian(v):.3f}, below threshold {np.mean(v <= prog):5.1%}, "
                  f"AUC vs background {auc_lo(v, tv):.2f}")
            fe, ft, fk, _ = reagujace(R)
            r, pr = perm_rho(R["lab"], fe)
            p(f"  [number of satellites] fraction of signals below their own threshold (5% of that signal's background) per event:")
            p(f"     background {np.mean(ft):.1%} (95th perc. {np.percentile(ft, 95):.1%}); " +
              "; ".join(f"{ETY[k]} {np.mean(fe[R['lab'] == k]):.1%} {[round(100 * x) for x in fe[R['lab'] == k]]}" for k in klasy))
            p(f"     does it grow with the number of people: Spearman {r:+.2f}, perm p {pr:.3f}")
            if len(np.unique(R["klab"])) > 1:
                rk, pk = perm_rho(R["klab"], fk)
                p(f"     control (rests by block): " +
                  "; ".join(f"blok {k} {np.mean(fk[R['klab'] == k]):.1%}" for k in sorted(np.unique(R['klab']))) +
                  f"; Spearman {rk:+.2f}, p {pk:.3f}")
            rho = np.array([spearman(R["lab"], R["E"][s].values) for s in R["sig"]])
            rho = np.nan_to_num(rho)
            Pm = np.array([[spearman(lp, R["E"][s].values) for s in R["sig"]]
                           for lp in (rng.permutation(R["lab"]) for _ in range(300))])
            Pm = np.nan_to_num(Pm)
            obs = np.sum(rho <= -0.5); ex = np.mean(np.sum(Pm <= -0.5, 1))
            pz = (1 + np.sum(np.sum(Pm <= -0.5, 1) >= obs)) / 301
            p(f"  [subcarriers] signals with amplitude decreasing with N (rho <= -0.5): {obs} of {len(rho)}, "
              f"expected with no relation {ex:.1f}, p {pz:.3f}")
            top = pd.DataFrame({"rho": rho, "az": R["az"].values, "el": R["el"].values}, index=R["sig"]).sort_values("rho").head(6)
            p("     most strongly decreasing: " + ", ".join(f"{s} (rho {t.rho:+.2f}, az {t.az:.0f}, el {t.el:.0f})" for s, t in top.iterrows()))
            npar, rr = l15[dev]
            p(f"  [P4] L1 vs L5 ({npar} satellites): correlation of changes " + ", ".join(f"{k} {v:+.2f}" for k, v in rr.items()))
            KL[(sesja, dev)] = {}
            p(f"  [classification] number of people, nearest centroid, leave-one-event-out; chance {szansa[sesja]:.0%}")
            for zs in ("wszystkie", "L1", "L5", "L1-L5"):
                w = klasyfikacja(R, zs)
                if not w:
                    p(f"     {zs:<10}: too few signals"); continue
                KL[(sesja, dev)][zs] = w
                o = w["osoby"]
                line = (f"     {zs:<10} ({o['n_cech']:2d} features): event {o['z']:.0%} (p {o['z_p']:.3f}) | "
                        f"1 Hz samples: event {o['pz']:.0%} (p {o['pz_p']:.3f}), sample {o['pp']:.0%}")
                if "kontrola" in w:
                    c = w["kontrola"]
                    line += f" || CONTROL rests by block: {c['z']:.0%} (p {c['z_p']:.3f}) / {c['pz']:.0%} (p {c['pz_p']:.3f})"
                p(line)
                if zs == "wszystkie":
                    sg = [k for k in R["sig"] if R["E"][k].notna().mean() >= 0.8]
                    Ez = (lin(R["E"][sg].fillna(0).values) - 1) / skala(cechy(R["T"], "wszystkie", sg))
                    kl = sorted(np.unique(R["lab"]))
                    roz = pd.Series(Ez[R["lab"] == kl[-1]].mean(0) - Ez[R["lab"] == kl[0]].mean(0), index=sg)
                    top = roz.abs().sort_values(ascending=False).head(6).index
                    p(f"       signals that best separate N{kl[0]} and N{kl[-1]} (difference of means in units of background spread): " +
                      ", ".join(f"{k} {roz[k]:+.1f} (az {R['az'][k]:.0f}, el {R['el'][k]:.0f})" for k in top))
                    cm = pd.crosstab(pd.Series(R["lab"], name="prawda"), pd.Series(o["p_pred"], name="pred"))
                    p("       matrix (1 Hz samples, voting):\n       " + cm.to_string().replace("\n", "\n       "))
            for i in range(len(R["lab"])):
                for s in R["sig"]:
                    v = R["E"].iloc[i][s]
                    csv.append(dict(sesja=sesja, urzadzenie=dev, zdarzenie=i + 1, osoby=R["lab"][i], sygnal=s,
                                    az=R["az"][s], el=R["el"][s], delta_db=v, amplituda_wzgl=float(lin(v))))
        A, B = RR
        wsp = [k for k in A["sig"] if k in B["sig"]]
        kl = sorted(np.unique(A["lab"]))
        roz = lambda R: (R["E"][wsp][R["lab"] == kl[-1]].median() - R["E"][wsp][R["lab"] == kl[0]].median())
        ra, rb = roz(A).values, roz(B).values
        r = spearman(ra, rb)
        P = np.array([spearman(ra, rng.permutation(rb)) for _ in range(5000)])
        pz = (1 + np.sum(P >= r - 1e-12)) / 5001
        p(f"\n  [LC29H-Pixel agreement] {len(wsp)} common signals; correlation of changes N{kl[-1]}-N{kl[0]} (median dB): "
          f"Spearman {r:+.2f}, one-sided p {pz:.3f}")
        both = pd.DataFrame({"LC29H": roz(A), "Pixel": roz(B)})
        both = both[(both.LC29H <= -1.5) & (both.Pixel <= -1.5)]
        p("     signals weaker at N%d on both devices (<= -1.5 dB): " % kl[-1] +
          (", ".join(f"{k} ({v.LC29H:+.1f} / {v.Pixel:+.1f})" for k, v in both.iterrows()) or "brak"))
    p5_klasyf(KL, szansa)
    pd.DataFrame(csv).to_csv(f"{OUT}/delty_sygnal_x_zdarzenie.csv", index=False, float_format="%.3f")
    open(f"{OUT}/raport.txt", "w", encoding="utf-8").write(buf.getvalue())
    print("\nSaved: " + OUT)


if __name__ == "__main__":
    main()
