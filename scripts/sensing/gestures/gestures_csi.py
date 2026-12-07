import os, io
import numpy as np, pandas as pd
import matplotlib
import paths
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
import data_gestures as D

_K = 'gesty_podnosne'
TU = paths.wyniki(_K)
OUT = os.path.join(TU, "wyniki"); os.makedirs(OUT, exist_ok=True)
L, PRZED, PO = 5, 4, 10
OBEC, SD_MIN, ZCLIP = 0.9, 0.02, 6.0
PROG_RT, TOL, ODSTEP = 99, 2, 4
N_PERM = 200
rng = np.random.default_rng(0)

KLASY = ["MACHNIJ_LEWA", "MACHNIJ_PRAWA", "PODNIES_REKE", "PODNIES_NOGE", "KUCNIJ", "WSTAN",
         "OBROT_W_LEWO", "OBROT_W_PRAWO", "IDZ"]
NAZWA = {"MACHNIJ_LEWA": "machnięcie L", "MACHNIJ_PRAWA": "machnięcie P", "PODNIES_REKE": "ręka w górę",
         "PODNIES_NOGE": "kolano w górę", "KUCNIJ": "przysiad", "WSTAN": "wstawanie",
         "OBROT_W_LEWO": "obrót w lewo", "OBROT_W_PRAWO": "obrót w prawo", "IDZ": "chodzenie"}
SESJA_KLASY = {"g1": KLASY[0:2], "g2": KLASY[2:4], "g3": KLASY[4:6], "g4": KLASY[6:9]}
KOMBO = [("1710", "LC29H"), ("1710", "Pixel"), ("2410", "LC29H"), ("2410", "Pixel")]
KOL = {("1710", "LC29H"): "#2a78d6", ("1710", "Pixel"): "#eb6834",
       ("2410", "LC29H"): "#1baf7a", ("2410", "Pixel"): "#eda100"}
INK, INK2, GR = "#0b0b0b", "#52514e", "#9a9893"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#c9c7c1", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": "#ecebe7",
                     "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": "white", "axes.facecolor": "white", "legend.frameon": False,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})
CM_AZ = plt.get_cmap("twilight")


def nazwa_urz(dev):
    return "LC29H" if dev == "LC29H" else "Pixel 8 Pro"


def przygotuj(sesja, dev):
    f = D.fazy(sesja); z = D.zdarzenia(sesja)
    cn, geo = D.urzadzenie(sesja, dev)
    T = np.arange(int(min(z.t0.min(), f.t.min())) - PRZED - 6, int(max(z.t1.max(), f.t.max())) + PO + 8)
    cn = cn.reindex(T)
    obec = cn.loc[int(f.t.min()):int(f.t.max())].notna().mean()
    sat = lambda k: k.rsplit(" ", 1)[0]
    sig = [k for k in obec.index if obec[k] >= OBEC]
    az = pd.Series({k: geo.az.get(sat(k), np.nan) for k in sig}).sort_values(kind="stable")
    sig = list(az.index)
    el = pd.Series({k: geo.el.get(sat(k), np.nan) for k in sig})
    C = cn[sig].interpolate(limit=2, limit_area="inside")
    A = (10 ** (C / 20.0)).values
    Cv = C.values
    i_rep = (np.floor(f.t.values) - T[0]).astype(int)
    ok = np.ones(len(f), bool)
    f = f[ok].reset_index(drop=True); i_rep = i_rep[ok]

    def okna(idx):
        W = np.stack([A[i - PRZED:i + PO + 1] for i in idx])
        base = np.nanmean(np.stack([A[i - 1:i + 1] for i in idx]), axis=1)
        return W / base[:, None, :]

    def poziom(idx):
        return np.stack([np.nanmean(Cv[i - 1:i + 1], axis=0) for i in idx]) - np.nanmedian(Cv, axis=0)

    i_sp = []
    for r in z[z.stan.isin(["STOJ_G", "PUSTKA"])].itertuples():
        for t in np.arange(r.t0 + 8, r.t1 - L - 2, 1.0):
            i_sp.append(int(np.floor(t)) - T[0])
    i_sp = np.array([i for i in i_sp if PRZED <= i < len(T) - PO - 1])
    W, Ws = okna(i_rep), okna(i_sp)
    F, Fs = W[:, PRZED + 1:PRZED + 1 + L], Ws[:, PRZED + 1:PRZED + 1 + L]
    sd = np.maximum(np.nanstd((Fs - 1).reshape(-1, len(sig)), axis=0), SD_MIN)
    zsc = lambda X: np.clip(np.nan_to_num((X - 1) / sd), -ZCLIP, ZCLIP)
    return dict(sesja=sesja, dev=dev, dzien=sesja[:4], g=sesja[5:], f=f, T=T, sig=sig, az=az, el=el,
                A=A, i_rep=i_rep, i_sp=i_sp, W=W, Ws=Ws, Z=zsc(F), Zs=zsc(Fs), sd=sd, zsc=zsc,
                lev=poziom(i_rep), y=f.faza.values, rnd=f.runda.values, okna=okna)


def cos(X, s):
    X = X.reshape(len(X), -1); s = s.ravel()
    return (X @ s) / (np.linalg.norm(X, axis=1) * np.linalg.norm(s) + 1e-9)


def auc(pos, neg):
    pos, neg = np.sort(np.asarray(pos, float)), np.sort(np.asarray(neg, float))
    if len(pos) == 0 or len(neg) == 0:
        return np.nan, np.nan
    lt = np.searchsorted(neg, pos, "left"); le = np.searchsorted(neg, pos, "right")
    a = float(np.mean(lt + 0.5 * (le - lt)) / len(neg))
    n1, n2 = len(pos), len(neg)
    zz = (a - 0.5) / np.sqrt((n1 + n2 + 1) / (12.0 * n1 * n2))
    from math import erfc, sqrt
    return a, 0.5 * erfc(zz / sqrt(2))


def ocena_klasy(R, c):
    Z, Zs, y, rnd = R["Z"], R["Zs"], R["y"], R["rnd"]
    inne = [k for k in SESJA_KLASY[R["g"]] if k != c]
    pos, neg_in, neg_sp, lp, ln, stab, stab0, krzyz = [], [], [], [], [], [], [], []
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        s = Z[(rnd == tr) & (y == c)].mean(0)
        pos += list(cos(Z[(rnd == te) & (y == c)], s))
        neg_in += list(cos(Z[(rnd == te) & np.isin(y, inne)], s))
        neg_sp += list(cos(Zs, s))
        lv = np.nan_to_num(R["lev"])
        sl = lv[(rnd == tr) & (y == c)].mean(0) - lv[(rnd == tr) & np.isin(y, inne)].mean(0)
        lp += list(cos(lv[(rnd == te) & (y == c)], sl)); ln += list(cos(lv[(rnd == te) & np.isin(y, inne)], sl))
    s1 = Z[(rnd == "r1") & (y == c)].mean(0); s2 = Z[(rnd == "r2") & (y == c)].mean(0)
    n2 = int(np.sum((rnd == "r2") & (y == c)))
    stab = float(cos(s2[None], s1)[0])
    null = [float(cos(Zs[rng.choice(len(Zs), n2, replace=False)].mean(0)[None], s1)[0]) for _ in range(500)]
    p_stab = (1 + np.sum(np.array(null) >= stab)) / 501
    for k in inne:
        so = Z[(rnd == "r2") & (y == k)].mean(0)
        krzyz.append(float(cos(so[None], s1)[0]))
    a_sp, p_sp = auc(pos, neg_sp); a_in, p_in = auc(pos, neg_in); a_lv, p_lv = auc(lp, ln)
    m_kl = np.isin(y, SESJA_KLASY[R["g"]])
    perm = []
    for _ in range(N_PERM):
        yp = y.copy()
        for rr in ("r1", "r2"):
            k = m_kl & (rnd == rr); yp[k] = rng.permutation(y[k])
        pp, nn = [], []
        for tr, te in (("r1", "r2"), ("r2", "r1")):
            sp_ = Z[(rnd == tr) & (yp == c)].mean(0)
            pp += list(cos(Z[(rnd == te) & (yp == c)], sp_)); nn += list(cos(Z[(rnd == te) & np.isin(yp, inne)], sp_))
        perm.append(auc(pp, nn)[0])
    p_perm = (1 + np.sum(np.array(perm) >= a_in)) / (1 + N_PERM)
    prog = np.percentile(neg_sp, 95)
    return dict(n=len(pos), auc_sp=a_sp, p_sp=p_sp, auc_in=a_in, p_in=p_in, p_perm=float(p_perm),
                perm95=float(np.percentile(perm, 95)), auc_lv=a_lv, p_lv=p_lv,
                wykr=float(np.mean(np.array(pos) > prog)), stab=stab, stab_null95=float(np.percentile(null, 95)),
                p_stab=float(p_stab), krzyz=float(np.mean(krzyz)) if krzyz else np.nan)


def strumien(R, i0, i1):
    idx = np.arange(i0, i1)
    idx = idx[(idx >= PRZED) & (idx < len(R["T"]) - PO - 1)]
    W = R["okna"](idx)
    return idx, R["zsc"](W[:, PRZED + 1:PRZED + 1 + L])


def detekcje(sc, idx, prog):
    kand = [j for j in range(len(sc)) if sc[j] >= prog and sc[j] == sc[max(0, j - 2):j + 3].max()]
    kand.sort(key=lambda j: -sc[j]); wyb = []
    for j in kand:
        if all(abs(idx[j] - idx[k]) >= ODSTEP for k in wyb):
            wyb.append(j)
    return sorted(wyb)


def czas_rzeczywisty(R, c):
    Z, Zs, y, rnd, ir = R["Z"], R["Zs"], R["y"], R["rnd"], R["i_rep"]
    out = dict(traf=0, n=0, pom=0, fal=0, minut=0.0, det=0, przebieg=None)
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        s = Z[(rnd == tr) & (y == c)].mean(0)
        prog = np.percentile(cos(Zs, s), PROG_RT)
        mte = rnd == te
        i0, i1 = ir[mte].min() - 20, ir[mte].max() + 20
        idx, Zw = strumien(R, i0, i1)
        sc = cos(Zw, s)
        det = detekcje(sc, idx, prog)
        moje = list(ir[mte & (y == c)]); obce = list(ir[mte & (y != c)])
        uzyte = set()
        for j in det:
            t = idx[j]
            traf = [m for m in moje if abs(m - t) <= TOL and m not in uzyte]
            if traf:
                uzyte.add(min(traf, key=lambda m: abs(m - t))); out["traf"] += 1
            elif any(abs(m - t) <= TOL for m in obce):
                out["pom"] += 1
            else:
                out["fal"] += 1
        out["n"] += len(moje); out["det"] += len(det); out["minut"] += len(idx) / 60.0
        if tr == "r1":
            out["przebieg"] = dict(idx=idx, sc=sc, prog=prog, det=[idx[j] for j in det], moje=moje,
                                   obce=list(zip(ir[mte & (y != c)], y[mte & (y != c)])))
    out["czulosc"] = out["traf"] / max(out["n"], 1)
    out["precyzja"] = out["traf"] / max(out["det"], 1)
    out["pom_min"] = out["pom"] / out["minut"]; out["fal_min"] = out["fal"] / out["minut"]
    return out


def kolory_az(R):
    a = R["az"].fillna(0).values
    c = CM_AZ(Normalize(0, 360)(a)); c[:, :3] *= 0.72
    return c


def fig_csi(c, RR):
    RR = [R for R in RR if c in SESJA_KLASY[R["g"]]]
    H = 3.1 * len(RR) + 1.6
    fig = plt.figure(figsize=(16, H))
    gs = fig.add_gridspec(len(RR), 3, width_ratios=[2.4, 1.1, 1.1], hspace=0.55, wspace=0.18,
                          top=1 - 1.45 / H, bottom=0.6 / H)
    for r, R in enumerate(RR):
        col = kolory_az(R); y, rnd, ir = R["y"], R["rnd"], R["i_rep"]
        m = ir[(rnd == "r2") & (y == c)]
        st = max(m, key=lambda a: np.sum((m >= a) & (m < a + 60))) - 5
        st = int(np.clip(st, 0, len(R["T"]) - 61))
        ax = fig.add_subplot(gs[r, 0])
        tt = np.arange(60)
        for j in range(len(R["sig"])):
            ax.plot(tt, R["A"][st:st + 60, j], color=col[j], lw=0.8)
        for i, k in zip(ir, y):
            if st <= i < st + 60:
                if k == c:
                    ax.axvspan(i - st + 1, i - st + L, color=KOL[(R["dzien"], R["dev"])], alpha=0.13, lw=0)
                ax.axvline(i - st, color=INK if k == c else GR, lw=0.8, ls="-" if k == c else ":")
        ax.set_xlim(0, 59); ax.set_ylabel("amplitude √(C/N0)\n[linear]")
        ax.set_title(f"{D.OPIS_DNIA[R['dzien']]} · {nazwa_urz(R['dev'])} — 60 s waveform, {len(R['sig'])} signals")
        if r == len(RR) - 1:
            ax.set_xlabel("time [s]")
        ax = fig.add_subplot(gs[r, 1])
        W = R["W"][y == c]; mW = np.nanmean(W, 0); tw = np.arange(-PRZED, PO + 1)
        for j in range(len(R["sig"])):
            ax.plot(tw, mW[:, j], color=col[j], lw=0.9)
        sp = np.nanmean(R["Ws"], 0)
        ax.fill_between(tw, np.nanmin(sp, 1), np.nanmax(sp, 1), color=GR, alpha=0.25, lw=0, label="rest (satellite range)")
        ax.axvspan(1, L, color=KOL[(R["dzien"], R["dev"])], alpha=0.1, lw=0)
        ax.axhline(1, color=INK2, lw=0.8); ax.axvline(0, color=INK, lw=0.8)
        ax.set_title(f"mean of {len(W)} reps: A/A₀", fontsize=9)
        ax.legend(fontsize=7, loc="lower left")
        if r == len(RR) - 1:
            ax.set_xlabel("s from the pilot signal")
        ax = fig.add_subplot(gs[r, 2])
        dB = 20 * np.log10(np.clip(mW, 1e-3, None))
        im = ax.imshow(dB.T, aspect="auto", cmap="RdBu", vmin=-2, vmax=2, origin="lower",
                       extent=(-PRZED - 0.5, PO + 0.5, -0.5, len(R["sig"]) - 0.5), interpolation="nearest")
        ax.grid(False); ax.axvline(0, color=INK, lw=0.8)
        ax.set_ylabel("satellite (by azimuth)"); ax.set_title("map: change [dB]", fontsize=9)
        fig.colorbar(im, ax=ax, fraction=0.05, pad=0.02)
        if r == len(RR) - 1:
            ax.set_xlabel("s from the pilot signal")
    from matplotlib.colors import ListedColormap
    cm2 = CM_AZ(np.linspace(0, 1, 256)); cm2[:, :3] *= 0.72
    sm = plt.cm.ScalarMappable(cmap=ListedColormap(cm2), norm=Normalize(0, 360))
    cax = fig.add_axes([0.66, 1 - 0.75 / H, 0.2, 0.12 / H])
    cb = fig.colorbar(sm, cax=cax, orientation="horizontal"); cb.set_label("line colour = satellite azimuth [°]", fontsize=8)
    fig.suptitle(f"{NAZWA[c]} — “WiFi-CSI-like” image: amplitude of each satellite (subcarrier) over time\n"
                 f"1 line = 1 satellite/band; coloured band = gesture window (+1…+5 s), vertical line = pilot signal "
                 f"(solid: {NAZWA[c]}, dotted: other gesture)", x=0.01, y=1 - 0.15 / H, ha="left", va="top", fontweight="bold", fontsize=10.5)
    fig.savefig(f"{OUT}/CSI_{c}.png", dpi=130, bbox_inches="tight"); plt.close(fig)


def fig_rt(c, RR, RT):
    RR = [R for R in RR if c in SESJA_KLASY[R["g"]]]
    fig, axes = plt.subplots(len(RR), 1, figsize=(15, 2.5 * len(RR) + 0.5), squeeze=False)
    for ax, R in zip(axes[:, 0], RR):
        o = RT[(R["sesja"], R["dev"], c)]; p = o["przebieg"]
        idx, sc = p["idx"], p["sc"]
        a = idx[0]; b = a + 300
        m = idx < b
        kol = KOL[(R["dzien"], R["dev"])]
        ax.plot(idx[m] - a, sc[m], color=kol, lw=1.2)
        ax.axhline(p["prog"], color=INK2, ls="--", lw=1)
        top = max(1.0, np.nanmax(sc[m]) + 0.05)
        for i in p["moje"]:
            if i < b:
                ax.plot(i - a, top, marker="v", color=INK, ms=6, lw=0)
        for i, k in p["obce"]:
            if i < b:
                ax.plot(i - a, top, marker="v", color=GR, ms=5, lw=0, mfc="none")
        for d in p["det"]:
            if d < b:
                hit = any(abs(d - i) <= TOL for i in p["moje"])
                ax.plot(d - a, sc[list(idx).index(d)], "o", ms=6, color=INK if hit else "#d03b3b", mfc=kol if hit else "white", mew=1.5)
        ax.set_xlim(0, 300); ax.set_ylabel("similarity to the\ncharacteristic")
        ax.set_title(f"{D.OPIS_DNIA[R['dzien']]} · {nazwa_urz(R['dev'])}: czułość {o['czulosc']:.0%} ({o['traf']}/{o['n']}), "
                     f"precision {o['precyzja']:.0%}, confusions with another gesture {o['pom_min']:.1f}/min, "
                     f"false alarms {o['fal_min']:.1f}/min".replace(".", ","))
    axes[-1, 0].set_xlabel("time from the start of test-round playback [s] (5 min shown)")
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], marker="v", color=INK, lw=0, label=f"marker: {NAZWA[c]}"),
                        Line2D([], [], marker="v", color=GR, mfc="none", lw=0, label="marker: other gesture"),
                        Line2D([], [], marker="o", color=INK, mfc=GR, lw=0, label="detection hit"),
                        Line2D([], [], marker="o", color="#d03b3b", mfc="white", lw=0, label="detection miss"),
                        Line2D([], [], color=INK2, ls="--", label="threshold (99th percentile of rest)")],
               loc="lower center", ncol=5, fontsize=8, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle(f"{NAZWA[c]} — real-time recognition simulation (characteristic from round 1, playback of round 2)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(f"{OUT}/RT_{c}.png", dpi=130, bbox_inches="tight"); plt.close(fig)


def fig_zbiorczy(tab):
    fig, axes = plt.subplots(1, 4, figsize=(17, 4.4), sharex=True)
    x = np.arange(len(KLASY))
    pan = [("auc_sp", "AUC: gest vs spokój", (0.3, 1.02)), ("auc_in", "AUC: gest vs inne gesty z sesji", (0.3, 1.02)),
           ("auc_lv", "KONTROLA: AUC z poziomu C/N0 sprzed gestu", (0.3, 1.02)), ("czulosc", "czas rzeczywisty: czułość", (0, 1.02))]
    for ax, (kol, tyt, yl) in zip(axes, pan):
        for k, (dz, dev) in enumerate(KOMBO):
            t = tab[(tab.dzien == dz) & (tab.urz == dev)].set_index("klasa").reindex(KLASY)
            ax.scatter(x + (k - 1.5) * 0.17, t[kol], s=34, color=KOL[(dz, dev)], edgecolor="white", lw=1, zorder=3,
                       label=f"{D.OPIS_DNIA[dz].split(' (')[0]} · {nazwa_urz(dev)}")
        if kol != "czulosc":
            ax.axhline(0.5, color=GR, ls="--", lw=1)
        ax.set_ylim(*yl); ax.set_title(tyt)
        ax.set_xticks(x, [NAZWA[k] for k in KLASY], rotation=45, ha="right")
    axes[0].legend(fontsize=7.5, loc="lower left")
    fig.suptitle("Gestures — characteristic on all satellites, each class separately (training round 1 ↔ test round 2)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout(); fig.savefig(f"{OUT}/ZBIORCZO_klasy.png", dpi=140, bbox_inches="tight"); plt.close(fig)


def main():
    buf = io.StringIO()

    def p(*a):
        s = " ".join(str(x) for x in a); print(s); buf.write(s + "\n")

    p("gestures_csi.py v1 - satellite = subcarrier, each class separately; window +1..+5 s, baseline 2 s before, z-score relative to rest")
    RR = []
    for s in D.SES:
        for dev in ("LC29H", "Pixel"):
            if dev == "Pixel" and not D.SES[s]["pixel"]:
                continue
            R = przygotuj(s, dev); RR.append(R)
            p(f"{s} {dev:<6}: {len(R['sig'])} signals, repetitions {len(R['y'])}, rest windows {len(R['Zs'])}")
    wiersze, RT = [], {}
    for c in KLASY:
        p(f"\n=== {NAZWA[c]} ({c})")
        for R in RR:
            if c not in SESJA_KLASY[R["g"]]:
                continue
            o = ocena_klasy(R, c); rt = czas_rzeczywisty(R, c); RT[(R["sesja"], R["dev"], c)] = rt
            p(f"  {R['sesja']} {R['dev']:<6} n={o['n']:3d} | AUC vs rest {o['auc_sp']:.2f} (detected FA5% {o['wykr']:.0%}) | "
              f"AUC vs others {o['auc_in']:.2f} (perm p {o['p_perm']:.3f}, perm 95% {o['perm95']:.2f}) | level CONTROL {o['auc_lv']:.2f} | "
              f"stability r1~r2 {o['stab']:+.2f} (95% of random {o['stab_null95']:+.2f}, p {o['p_stab']:.3f}), vs other gesture {o['krzyz']:+.2f}")
            p(f"      real time: sensitivity {rt['czulosc']:.0%} ({rt['traf']}/{rt['n']}), precision {rt['precyzja']:.0%}, "
              f"confusions {rt['pom_min']:.2f}/min, false {rt['fal_min']:.2f}/min, detections {rt['det']} in {rt['minut']:.1f} min")
            wiersze.append(dict(klasa=c, nazwa=NAZWA[c], dzien=R["dzien"], urz=R["dev"], sesja=R["sesja"],
                                **{k: v for k, v in o.items()}, **{("rt_" + k if k in ("n", "det") else k): v for k, v in rt.items() if k != "przebieg"}))
        fig_csi(c, RR); fig_rt(c, RR, RT)
    tab = pd.DataFrame(wiersze)
    tab.to_csv(f"{OUT}/wyniki_klasy.csv", index=False, float_format="%.3f")
    fig_zbiorczy(tab)
    open(f"{OUT}/raport.txt", "w", encoding="utf-8").write(buf.getvalue())
    print("\nSaved: " + OUT)


if __name__ == "__main__":
    main()
