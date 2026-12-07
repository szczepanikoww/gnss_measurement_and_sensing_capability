import os
import sys
import time
import warnings
import paths

warnings.filterwarnings("ignore")
_K = 'oddech_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(TU, "wyniki_1511_czestosc_satelit")
SESJE = ["ogrod_1511a", "ogrod_1511b", "pokoj_1511a", "pokoj_1511b"]
URZ = ("LC29H", "Pixel")
TOL = 1.0
PROG_SILY = 4.0
POKRYCIE = 0.8
WYBIEL = 0.08
ZAPAS_KONTROLI = 10.0
SYS_KOL = ("GPS", "GAL", "BDS", "GLO", "QZS", "SBS", "SBAS", "IRN")


def sort_klucz(k):
    cz = str(k).split()
    sysn = SYS_KOL.index(cz[0]) if cz and cz[0] in SYS_KOL else len(SYS_KOL)
    try:
        nr = int(cz[1])
    except (IndexError, ValueError):
        nr = 999
    return (sysn, nr, " ".join(cz[2:]))


def pct(x):
    return f"{100 * x:.0f}%" if np.isfinite(x) else "-"


def fmt(x, nd=2):
    return f"{x:.{nd}f}".replace(".", ",") if np.isfinite(x) else "-"


def szczyty(S, CZ, M, t0, t1):
    syg = {k: S.Cd[k] for k in S.Cd.columns}
    r = CZ.estymuj(syg, S.idx, t0, t1, M.PASMO, WYBIEL, 0, POKRYCIE)
    if not r:
        return np.nan, {}, None
    m = r["m"]
    T = t1 - t0
    nfft = int(2 ** np.ceil(np.log2(max(T, 64) * 16)))
    out, wid, f_ = {}, {}, r["f"]
    for k in r["uzyte"]:
        x, _, _ = CZ.wycinek(syg[k], S.idx, t0, t1, POKRYCIE)
        if x is None or np.nanstd(x) == 0:
            continue
        ff, w = CZ.wybielone(x, nfft, WYBIEL)
        mm = m if len(ff) == len(m) else (ff >= M.PASMO[0]) & (ff <= M.PASMO[1])
        y = np.where(mm, w, np.nan)
        if not np.isfinite(y).any():
            continue
        i = int(np.nanargmax(y))
        fp = CZ.parabola(ff, y, i)
        med = np.nanmedian(w[mm])
        out[k] = (60.0 * float(fp), float(w[i] / med) if med > 0 else np.nan)
        wid[k] = w
        f_ = ff
    lacz = r.get("laczne")
    if lacz is None:
        lacz = np.nanmean([wid[k] for k in wid], axis=0) if wid else np.full(len(f_), np.nan)
    H = r.get("H")
    if H is None:
        H = float(np.nanmax(np.where(m, lacz, np.nan)) / np.nanmedian(lacz[m]))
    return 60.0 * float(r["f_est"]), out, dict(f=f_, laczne=lacz, m=m, H=float(H), syg=wid)


def kontrole_okna(W, ses, rytmy, dl):
    z = W.zdarzenia(ses)
    okna = []
    for r in z.itertuples():
        if r.etap in rytmy:
            continue
        a, b = float(r.t0) + ZAPAS_KONTROLI, float(r.t1) - ZAPAS_KONTROLI
        n = int((b - a) // dl)
        for j in range(n):
            okna.append((f"{r.etap}#{getattr(r, 'powt', '')}.{j + 1}", a + j * dl, a + (j + 1) * dl))
    return okna


def rysunek_etapu(E, pasmo, path):
    f0 = E["f0"]
    with plt.rc_context(matplotlib.rcParamsDefault):
        fig, axs = plt.subplots(len(URZ), 1, figsize=(10, 6.2), sharex=True)
        for ax, dev in zip(axs, URZ):
            d = E["dev"].get(dev)
            if not d or d["widma"] is None:
                ax.text(0.5, 0.5, "no data", transform=ax.transAxes, ha="center", va="center")
                ax.set_ylabel(f"{dev}")
                continue
            wd, sz = d["widma"], d["sz"]
            x = 60.0 * wd["f"]
            vis = (x >= 1.5) & (x <= 30)
            ax2 = ax.twinx()
            traf = [k for k, (fp, _) in sz.items() if abs(fp - f0) <= TOL]
            for k, w in wd["syg"].items():
                if k not in traf:
                    ax2.plot(x[vis], w[vis], color="0.6", lw=0.5, alpha=0.35)
            for k in traf:
                ax2.plot(x[vis], wd["syg"][k][vis], color="tab:orange", lw=0.7, alpha=0.6)
            top = sorted(traf, key=lambda k: -sz[k][1])[:5]
            if top:
                ax.text(0.01, 0.97, "strongest at f0:\n" + "\n".join(f"{k} ({sz[k][0]:.2f} /min, {sz[k][1]:.1f}x)"
                                                                     for k in top),
                        transform=ax.transAxes, ha="left", va="top", fontsize=7,
                        bbox=dict(boxstyle="round", fc="white", ec="0.8", alpha=0.9))
            ax2.set_ylabel("signal spectrum\n(whitened)", fontsize=8, color="0.4")
            ax2.tick_params(axis="y", labelsize=8, colors="0.4")
            ax.set_zorder(ax2.get_zorder() + 1)
            ax.patch.set_visible(False)
            ax.axvspan(60 * pasmo[0], 60 * pasmo[1], color="0.5", alpha=0.08)
            ax.plot(x[vis], wd["laczne"][vis], color="#2b4c8c", lw=1.2)
            ax.axvline(f0, color="tab:green", ls="--", lw=1, label=f"pilot f0 {f0:.2f} /min")
            ax.axvline(d["fl"], color="tab:red", lw=1, label=f"f_est {d['fl']:.2f} /min (H {wd['H']:.2f})")
            ax.plot([], [], color="tab:orange", lw=0.9, label=f"signals with a peak at f0 ± {TOL:.0f} /min: "
                    f"{len(traf)}/{len(sz)}")
            ax.plot([], [], color="0.6", lw=0.5, label="other signals")
            ax.legend(fontsize=7, loc="upper right")
            ax.set_ylabel(f"{dev}\npooled spectrum\n(whitened)", fontsize=8)
            ax.grid(True, alpha=0.3)
        axs[-1].set_xlabel("frequency [breaths/min]")
        axs[-1].set_xlim(1.5, 30.5)
        fig.suptitle(f"{E['opis']} - {E['etap']} (rhythm {f0:.1f} /min); window {E['t1'] - E['t0']:.0f} s", fontsize=10)
        fig.tight_layout()
        fig.savefig(path, dpi=150)
        plt.close(fig)


def rysunek_podsumowania(P, K, path, pasmo):
    los = 100 * 2 * TOL / (60 * (pasmo[1] - pasmo[0]))
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True)
    for ax, dev in zip(axs, URZ):
        p = P[P.urz == dev]
        ses = list(dict.fromkeys(p.sesja))
        x = np.arange(len(ses))
        f0s = sorted(p.f0.unique(), reverse=True)
        szer = 0.8 / (2 * len(f0s))
        for j, f0 in enumerate(f0s):
            r = [p[(p.sesja == s) & (p.f0 == f0)].udzial.mean() * 100 for s in ses]
            k = [K[(K.urz == dev) & (K.sesja == s) & (K.f0 == f0)].udzial.mean() * 100 if len(K) else np.nan for s in ses]
            off = (2 * j - len(f0s) + 0.5) * szer
            ax.bar(x + off, r, szer, color=["#1b9e77", "#7570b3"][j % 2], label=f"rhythm stages {fmt(f0, 1)} /min")
            ax.bar(x + off + szer, k, szer, color="white", edgecolor=["#1b9e77", "#7570b3"][j % 2], hatch="//",
                   label=f"control (no rhythm) vs {fmt(f0, 1)} /min")
        ax.axhline(los, color="0.4", ls=":", lw=1)
        ax.set_xticks(x)
        ax.set_xticklabels(ses, fontsize=9)
        ax.set_title(dev)
        ax.grid(axis="y", alpha=0.3)
    axs[0].set_ylabel(f"% of signals with a peak at f0 ± {fmt(TOL, 0)} /min")
    h, lab = axs[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=4, fontsize=9, frameon=False)
    fig.suptitle("Breathing 15.11 — what share of signals hits the rhythm (mean of 2 stages); dotted line = "
                 f"random peak in the band (~{los:.0f}%)", fontsize=11)
    fig.tight_layout(rect=(0, 0.08, 1, 0.94))
    fig.savefig(path, dpi=170)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    buf = []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)

    t_start = time.time()
    import same_satellite as TS
    W, CZ, M = TS.W, TS.CZ, TS.M
    p(f"breathing_rate_per_satellite.py v1.1 - {time.strftime('%Y-%m-%d %H:%M')}; band {M.PASMO} Hz, tolerance +-{TOL} /min, "
      f"strong peak >= {PROG_SILY} x median, coverage >= {POKRYCIE:.0%}")
    f0s = {r: 60.0 / T for r, T in TS.RYTM.items()}
    wiersze, kontr, podsum, ETAPY = [], [], [], {}
    for ses in SESJE:
        opis = TS.OPIS.get(ses, ses)
        for dev in URZ:
            try:
                S = TS.Sesja(ses, dev)
            except Exception as e:
                p(f"\n{opis} {dev}: not loaded ({type(e).__name__}: {e}) - skipping")
                continue
            p(f"\n=== {opis} | {dev} | signals in session: {S.Cd.shape[1]}")
            et = TS.etapy(ses)
            dl = float(np.median([t1 - t0 for _, _, t0, t1, _ in et])) if et else 90.0
            for eid, rytm, t0, t1, _ in et:
                fl, sz, wd = szczyty(S, CZ, M, t0, t1)
                poz = S.pozycje(t0, t1)
                f0 = f0s[rytm]
                E = ETAPY.setdefault((ses, eid), dict(opis=opis, etap=eid, f0=f0, t0=t0, t1=t1, dev={}))
                E["dev"][dev] = dict(fl=fl, sz=sz, widma=wd)
                traf = []
                for k, (fp, sila) in sz.items():
                    az, el = poz.get(TS.sat(k), (np.nan, np.nan))
                    t = abs(fp - f0) <= TOL
                    wiersze.append(dict(sesja=opis, urz=dev, etap=eid, rytm=rytm, f0=f0, t0=t0, t1=t1, sygnal=k,
                                        satelita=TS.sat(k), az=az, el=el, f_szczytu=round(fp, 3),
                                        sila=round(sila, 2), trafia=bool(t), silny=bool(sila >= PROG_SILY),
                                        f_laczne=round(fl, 3)))
                    if t:
                        traf.append(f"{k}{'*' if sila >= PROG_SILY else ''}")
                n = len(sz)
                udz = len(traf) / n if n else np.nan
                podsum.append(dict(sesja=opis, urz=dev, etap=eid, f0=f0, n=n, trafia=len(traf), udzial=udz,
                                   f_laczne=fl))
                p(f"  {eid:<12} f0 {fmt(f0, 1)} /min, window {t1 - t0:.0f} s: pooled spectrum {fmt(fl)} /min; "
                  f"hits {len(traf)}/{n} ({pct(udz)}): {', '.join(sorted(traf, key=sort_klucz)) or '-'}")
            for nazwa, a, b in kontrole_okna(W, ses, TS.RYTM, dl):
                fl, sz, _ = szczyty(S, CZ, M, a, b)
                if not sz:
                    continue
                fp = np.array([v[0] for v in sz.values()])
                for rytm, f0 in f0s.items():
                    u = float(np.mean(np.abs(fp - f0) <= TOL))
                    kontr.append(dict(sesja=opis, urz=dev, kontrola=nazwa, f0=f0, n=len(fp), udzial=u,
                                      f_laczne=round(fl, 3)))
            K_ = pd.DataFrame(kontr)
            if len(K_):
                k = K_[(K_.sesja == opis) & (K_.urz == dev)]
                if len(k):
                    p("  control (" + ", ".join(dict.fromkeys(k.kontrola)) + "): "
                      + "; ".join(f"vs {fmt(f0, 1)} /min {pct(k[k.f0 == f0].udzial.mean())}" for f0 in f0s.values())
                      + " signals 'hit'")
                else:
                    p("  control: no stages without rhythm of length >= one window")
    D = pd.DataFrame(wiersze)
    K = pd.DataFrame(kontr, columns=["sesja", "urz", "kontrola", "f0", "n", "udzial", "f_laczne"])
    P = pd.DataFrame(podsum)
    D.to_csv(os.path.join(OUT, "sygnaly.csv"), index=False, encoding="utf-8-sig")
    K.to_csv(os.path.join(OUT, "kontrole.csv"), index=False, encoding="utf-8-sig")
    if len(D):
        for (ses, eid), E in ETAPY.items():
            plik = os.path.join(OUT, f"widmo_{ses}_{eid.replace('#', '_')}.png")
            rysunek_etapu(E, M.PASMO, plik)
            p(f"figure: {plik}")
        rysunek_podsumowania(P, K, os.path.join(OUT, "podsumowanie.png"), M.PASMO)
        p("\n=== Summary: % of signals with a peak at f0 +- 1 /min (mean over stages) vs control")
        p("| session | dev | 7.5 /min | control vs 7.5 | 6 /min | control vs 6 |")
        p("|---|---|---|---|---|---|")
        for (opis, dev), g in P.groupby(["sesja", "urz"], sort=False):
            k = K[(K.sesja == opis) & (K.urz == dev)]
            c = []
            for f0 in sorted(f0s.values(), reverse=True):
                c += [pct(g[g.f0 == f0].udzial.mean()), pct(k[k.f0 == f0].udzial.mean()) if len(k) else "-"]
            p(f"| {opis} | {dev} | " + " | ".join(c) + " |")
        rep = (D[D.trafia].drop_duplicates(["urz", "satelita", "sesja", "etap"])
               .groupby(["urz", "satelita"]).etap.count().rename("etapow_trafionych")
               .reset_index().sort_values(["urz", "etapow_trafionych"], ascending=[True, False]))
        p("\n=== Satellites hitting most often (number of hit stages, all 4 sessions, max 16):")
        for dev in URZ:
            r = rep[rep.urz == dev].head(12)
            p(f"  {dev}: " + ", ".join(f"{s} {n}" for s, n in zip(r.satelita, r.etapow_trafionych)))
    p(f"\nTime: {time.time() - t_start:.0f} s; results: {OUT}")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")


if __name__ == "__main__":
    main()