import os, sys, time, warnings, math
warnings.filterwarnings("ignore")
TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import numpy as np, pandas as pd
import commonv2 as W

WYN = os.path.join(paths.wyniki("czestosc_faza"), "wyniki_v11"); os.makedirs(WYN, exist_ok=True)
PASMO = (0.08, 0.45)
WYBIEL = 0.08
POKRYCIE = 0.8
OKNO, KROK = 90, 30
OKNO_TRENDU = 31
MAX_MAD_FAZY = 1.0
PROG_BLEDU = 0.5
PROG_OKNA = 1.0
PCTL_H = 95
DOLNA = (4.8, 7.0)
STARE_CSV = paths.stary("skrypty", "czestosc_zbiorczo.csv")


PLAN = {
    "ogrod": (("oddech8", "oddech10"), None, [("ogrod", "obecnosc"), ("ogrod", "tlo_start"), ("ogrod", "tlo_koniec")]),
    "pokoj": (("oddech8", "oddech10"), None, [("pokoj", "obecnosc"), ("pokoj", "tlo_start"), ("pokoj", "tlo_koniec")]),
    "d2": ((None,), 50, [("d2", "tlo_start"), ("a", "tlo_start"), ("a", "tlo_koniec"), ("b", "tlo_start"), ("b", "tlo_koniec")]),
}
WIELKOSCI = ("A", "F1", "F2")


def widmo(x, nfft):
    w = np.hanning(len(x))
    p = np.abs(np.fft.rfft((x - x.mean()) * w, nfft)) ** 2
    return np.fft.rfftfreq(nfft, 1.0), p


def wycinek(s, idx, ta, tb, pokrycie):
    m = (idx >= ta) & (idx < tb)
    x = s[m]
    pk = np.mean(~np.isnan(x)) if len(x) else 0.0
    if pk < pokrycie:
        return None
    return np.where(np.isnan(x), np.nanmean(x), x)


def wybielone(x, nfft, szer):
    f, p = widmo(x, nfft)
    n = max(3, int(round(szer / (f[1] - f[0]))) | 1)
    tlo = pd.Series(p).rolling(n, center=True, min_periods=1).median().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        return f, np.where(tlo > 0, p / tlo, np.nan)


def parabola(f, y, i):
    if 0 < i < len(y) - 1 and np.all(np.isfinite(y[i - 1:i + 2])):
        a, b, c = y[i - 1], y[i], y[i + 1]
        d = a - 2 * b + c
        if d < 0:
            return f[i] + 0.5 * (a - c) / d * (f[1] - f[0])
    return f[i]


def estymuj(M, idx, ta, tb):
    T = tb - ta
    nfft = int(2 ** np.ceil(np.log2(max(T, 64) * 16)))
    widma = []
    for j in range(M.shape[1]):
        x = wycinek(M[:, j], idx, ta, tb, POKRYCIE)
        if x is None or np.nanstd(x) == 0:
            continue
        f, w = wybielone(x, nfft, WYBIEL)
        widma.append(w)
    if not widma:
        return None
    m = (f >= PASMO[0]) & (f <= PASMO[1])
    laczne = np.nanmean(widma, axis=0)
    i = int(np.argmax(np.where(m, laczne, -np.inf)))
    return dict(f_est=float(parabola(f, np.where(m, laczne, np.nan), i)),
                H=float(laczne[i] / np.nanmedian(laczne[m])), n=len(widma), f=f, laczne=laczne)


def cykle(fz, etap, cykli):
    f = fz[fz.faza.isin(["WDECH", "WYDECH"])]
    if etap is not None:
        f = f[f.etap == etap]
    wd = sorted(f[f.faza == "WDECH"].t)
    if len(wd) < 4:
        return None
    okres = float(np.median(np.diff(wd)))
    po = f[(f.faza == "WYDECH") & (f.t > wd[-1])]
    gr = wd + [wd[-1] + okres] if len(po) else wd
    if cykli:
        gr = gr[:cykli + 1]
    return gr[0], gr[-1], 1.0 / okres


def bez_trendu_lin(y):
    s = pd.Series(y)
    t = np.arange(len(s), dtype=float); t -= t.mean()
    w = s.notna().to_numpy().astype(float); yy = np.nan_to_num(s.to_numpy())
    r = lambda x: pd.Series(x).rolling(OKNO_TRENDU, center=True, min_periods=1).sum().to_numpy()
    s0, s1, s2, sy, sty = r(w), r(w * t), r(w * t * t), r(w * yy), r(w * t * yy)
    den = s0 * s2 - s1 ** 2
    with np.errstate(invalid="ignore", divide="ignore"):
        b = (s0 * sty - s1 * sy) / den
        a0 = (sy - b * s1) / s0
        trend = np.where((s0 >= 10) & (np.abs(den) > 0), a0 + b * t, np.nan)
    return s.to_numpy() - trend


def wielkosci(ses, dev):
    U = W.urzadzenie(ses, dev, z_faza=True)
    idx = U["idx"]
    cn = U["cn"]
    A = (cn - cn.rolling(OKNO_TRENDU, center=True, min_periods=10).median()).to_numpy(float)
    F1 = U["faza"].to_numpy(float).copy()
    mad = 1.4826 * np.nanmedian(np.abs(F1 - np.nanmedian(F1, 0)), 0)
    F1[:, ~(mad <= MAX_MAD_FAZY)] = np.nan
    D = W.lc29h_drogi(ses) if dev == "LC29H" else W.pixel(ses)[3]
    D = D.reindex(index=idx)
    V = D.diff() * 1000.0
    V = pd.DataFrame({k: bez_trendu_lin(V[k].to_numpy(float)) for k in V.columns}, index=idx)
    V = V.loc[:, V.notna().sum() >= W.MIN_ODC]
    if V.shape[1] >= 4:
        cm = V.median(axis=1).where(V.notna().sum(axis=1) >= 4)
        V = V.sub(cm, axis=0)
    for k in V.columns:
        x = V[k]; med = np.nanmedian(x); mad = 1.4826 * np.nanmedian(np.abs(x - med))
        if np.isfinite(mad) and mad > 0:
            V.loc[(x - med).abs() > 6 * mad, k] = np.nan
    return idx, {"A": A, "F1": F1, "F2": V.to_numpy(float)}


def okna_90(M, idx, ta, tb):
    f, h, t = [], [], ta
    while t + OKNO <= tb + 1e-6:
        r = estymuj(M, idx, t, t + OKNO)
        if r:
            f.append(r["f_est"]); h.append(r["H"])
        t += KROK
    return np.array(f), np.array(h)


def fisher_jedn(a, n1, c, n2):
    K, N = a + c, n1 + n2
    if n1 == 0 or K == 0:
        return np.nan
    den = math.comb(N, K)
    return float(sum(math.comb(n1, x) * math.comb(n2, K - x) for x in range(a, min(n1, K) + 1)) / den)


def stare_A():
    if not os.path.exists(STARE_CSV):
        return {}
    T = pd.read_csv(STARE_CSV)
    T = T[T.tryb.astype(str).str.startswith("oddech")]
    return {(r.sesja, r.tryb, r.urzadzenie): float(r.f_est_min) for r in T.itertuples()}


def main():
    lines = []
    def log(x=""):
        print(x, flush=True); lines.append(x)
    t0 = time.time()
    log("breathing_rate_phase.py v1.1 - " + time.strftime("%Y-%m-%d %H:%M") + f"; pasmo {PASMO[0]}-{PASMO[1]} Hz, "
        f"whitening {WYBIEL} Hz, coverage >= {POKRYCIE:.0%}, windows {OKNO} s every {KROK} s; "
        f"VERDICT: |error| <= {PROG_BLEDU} /min and H > max H of the control")
    stare = stare_A()
    cache = {}

    def dane(ses, dev):
        if (ses, dev) not in cache:
            try:
                cache[(ses, dev)] = wielkosci(ses, dev)
            except Exception as e:
                log(f"  {ses} {dev}: not loaded ({type(e).__name__}: {e})")
                cache[(ses, dev)] = None
        return cache[(ses, dev)]

    wiersze, rys, diag, okna = [], [], [], []
    for ses, (etapy, cykli, kontrole) in PLAN.items():
        fz = W.fazy(ses)
        for dev in ("LC29H", "Pixel"):
            D = dane(ses, dev)
            if D is None:
                continue
            idx, M = D
            log("\n" + "=" * 100 + f"\n{ses} ({W.SES[ses]['opis']}) | {dev} | sygnalow: "
                + ", ".join(f"{w} {int((np.isfinite(M[w]).sum(0) >= W.MIN_ODC).sum())}" for w in WIELKOSCI))

            Hk = {w: [] for w in WIELKOSCI}
            Kw = {w: [] for w in WIELKOSCI}
            for (ks, etap_k) in kontrole:
                Dk = dane(ks, dev)
                if Dk is None:
                    continue
                z = W.zdarzenia(ks); z = z[z.etap == etap_k]
                if z.empty:
                    log(f"  control {ks}/{etap_k}: no stage"); continue
                ta, tb = z.t0.iloc[0] + 10, z.t1.iloc[0] - 10
                opis = []
                for w in WIELKOSCI:
                    r = estymuj(Dk[1][w], Dk[0], ta, tb)
                    if r is None:
                        opis.append(f"{w} -"); continue
                    Hk[w].append(r["H"])
                    ok, hk = okna_90(Dk[1][w], Dk[0], ta, tb)
                    Kw[w] += list(zip(ok, hk))
                    w1 = int(np.sum(np.minimum(np.abs(60 * ok - 7.5), np.abs(60 * ok - 6.0)) <= 1))
                    opis.append(f"{w} {60 * r['f_est']:5.2f}/min H {r['H']:.2f} (90 s windows within +-1 of 7.5 or 6.0: {w1}/{len(ok)})")
                    wiersze.append(dict(sesja=ses, urz=dev, wielkosc=w, okno=f"kontrola {ks}/{etap_k}", rodzaj="kontrola",
                                        s=round(tb - ta), n_syg=r["n"], f0_min=np.nan, f_est_min=60 * r["f_est"],
                                        blad_min=np.nan, H=r["H"], okna90_n=len(ok), okna90_w1=w1))
                log(f"  kontrola {ks}/{etap_k} ({tb - ta:.0f} s): " + " | ".join(opis))

            H95 = {}
            for w in WIELKOSCI:
                if not Kw[w]:
                    H95[w] = np.nan; continue
                fk = 60 * np.array([x[0] for x in Kw[w]]); hk = np.array([x[1] for x in Kw[w]])
                H95[w] = float(np.percentile(hk, PCTL_H))
                dol = float(np.mean((fk >= DOLNA[0]) & (fk <= DOLNA[1])))
                ocz = (DOLNA[1] - DOLNA[0]) / (60 * (PASMO[1] - PASMO[0]))
                log(f"  [v1.1] {w:3s} control windows: n {len(fk)}, peak median {np.median(fk):5.2f} /min, "
                    f"w {DOLNA[0]}-{DOLNA[1]} /min {dol:.0%} (gdyby rownomiernie {ocz:.0%}); H {PCTL_H}. percentyl {H95[w]:.2f}")
                diag.append(dict(sesja=ses, urz=dev, wielkosc=w, n_okien_kontr=len(fk), mediana_piku=float(np.median(fk)),
                                 odsetek_dolna_krawedz=dol, oczekiwany=ocz, H95=H95[w]))

            for etap in etapy:
                c = cykle(fz, etap, cykli)
                if c is None:
                    log(f"  {etap}: no cycles in fazy.csv"); continue
                ta, tb, f0 = c
                naz = etap or "oddech"
                log(f"  -- {naz}: {tb - ta:.0f} s, f0 = {60 * f0:.2f} /min (resolution 1/T = {60 / (tb - ta):.2f} /min)")
                kl_stary = (os.path.basename(W.SES[ses]["malina"]), "oddech" + (f"/{etap}" if etap else ""), dev)
                for w in WIELKOSCI:
                    r = estymuj(M[w], idx, ta, tb)
                    if r is None:
                        log(f"     {w:3s}: no signals with coverage >= {POKRYCIE:.0%} -> no")
                        wiersze.append(dict(sesja=ses, urz=dev, wielkosc=w, okno=naz, rodzaj="oddech", s=round(tb - ta),
                                            n_syg=0, f0_min=60 * f0, werdykt="no (no signals)"))
                        continue
                    bl = 60 * (r["f_est"] - f0)
                    hmax = max(Hk[w]) if Hk[w] else np.nan
                    werd = "TAK" if (abs(bl) <= PROG_BLEDU and np.isfinite(hmax) and r["H"] > hmax) else "nie"
                    v11 = ""
                    ok, ho = okna_90(M[w], idx, ta, tb)
                    bb = np.abs(60 * (ok - f0))

                    if Kw[w] and np.isfinite(H95[w]):
                        fk = np.array([x[0] for x in Kw[w]]); hk = np.array([x[1] for x in Kw[w]])
                        tr_o = int(np.sum((bb <= PROG_OKNA) & (ho > H95[w])))
                        tr_k = int(np.sum((np.abs(60 * (fk - f0)) <= PROG_OKNA) & (hk > H95[w])))
                        pf = fisher_jedn(tr_o, len(bb), tr_k, len(fk))
                        v11 = (f"          [v1.1] 90 s windows with the H rule: breathing {tr_o}/{len(bb)}, controls {tr_k}/{len(fk)} "
                               f"(H threshold {H95[w]:.2f}); Fisher p {pf:.3g}")
                        okna.append(dict(sesja=ses, urz=dev, wielkosc=w, okno=naz, f0_min=60 * f0, prog_H=H95[w],
                                         oddech_traf=tr_o, oddech_n=len(bb), kontr_traf=tr_k, kontr_n=len(fk), p_Fisher=pf,
                                         stare_w1=int(np.sum(bb <= 1))))
                    st = f"; regresja 03.11/25.10: {stare[kl_stary]:.2f} /min" if (w == "A" and kl_stary in stare) else ""
                    log(f"     {w:3s}: syg {r['n']:3d}  f_est {60 * r['f_est']:6.2f} /min  blad {bl:+6.2f}  H {r['H']:.2f} "
                        f"(controls max {hmax:.2f})  => {werd}   | 90 s windows: median |err| {np.median(bb):.2f}, "
                        f"srednia {np.mean(bb):.2f}, w +-1: {int(np.sum(bb <= 1))}/{len(bb)}{st}")
                    if v11:
                        log(v11)
                    wiersze.append(dict(sesja=ses, urz=dev, wielkosc=w, okno=naz, rodzaj="oddech", s=round(tb - ta),
                                        n_syg=r["n"], f0_min=60 * f0, f_est_min=60 * r["f_est"], blad_min=bl, H=r["H"],
                                        H_max_kontroli=hmax, werdykt=werd, okna90_n=len(bb),
                                        okna90_med=float(np.median(bb)) if len(bb) else np.nan,
                                        okna90_sr=float(np.mean(bb)) if len(bb) else np.nan,
                                        okna90_w1=int(np.sum(bb <= 1)), A_stare=stare.get(kl_stary, np.nan) if w == "A" else np.nan))
                    rys.append((ses, dev, naz, w, f0, r))
            pd.DataFrame(wiersze).to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8")

    T = pd.DataFrame(wiersze)
    O = T[T.rodzaj == "oddech"]
    log("\n== Summary (whole window; verdict: |error| <= 0.5 /min and H > max H of the control)")
    log(f"  {'sesja | urz | okno':34s}" + "".join(f"{w:>24s}" for w in WIELKOSCI))
    for (s, u, o), g in O.groupby(["sesja", "urz", "okno"], sort=False):
        cel = []
        for w in WIELKOSCI:
            r = g[g.wielkosc == w]
            if r.empty or not np.isfinite(r.f_est_min.iloc[0] if "f_est_min" in r else np.nan):
                cel.append(f"{'-':>24s}"); continue
            r = r.iloc[0]
            cel.append(f"{r.f_est_min:6.2f} ({r.blad_min:+.2f}) {r.werdykt:>4s}".rjust(24))
        log(f"  {s + ' | ' + u + ' | ' + o:34s}" + "".join(cel))
    if okna:
        Ok = pd.DataFrame(okna)
        Ok.to_csv(os.path.join(WYN, "okna90_v11.csv"), index=False, encoding="utf-8")
        pd.DataFrame(diag).to_csv(os.path.join(WYN, "diagnoza_kontrole_v11.csv"), index=False, encoding="utf-8")
        log(f"\n== v1.1: 90 s windows - hit = |error| <= {PROG_OKNA} /min and H > the {PCTL_H}th percentile of the control H "
            f"(in brackets: the old count without the H threshold)")
        log(f"  {'sesja | urz | okno':34s}" + "".join(f"{w:>34s}" for w in WIELKOSCI))
        for (s_, u, o), g in Ok.groupby(["sesja", "urz", "okno"], sort=False):
            cel = []
            for w in WIELKOSCI:
                r = g[g.wielkosc == w]
                if r.empty:
                    cel.append(f"{'-':>34s}"); continue
                r = r.iloc[0]
                pp = f"{r.p_Fisher:.2g}" if np.isfinite(r.p_Fisher) else "-"
                cel.append(("   " + f"{r.oddech_traf}/{r.oddech_n} ({r.stare_w1}) vs k {r.kontr_traf}/{r.kontr_n}, p {pp}").rjust(34))
            log(f"  {s_ + ' | ' + u + ' | ' + o:34s}" + "".join(cel))
    log(f"\nCzas: {time.time() - t0:.0f} s")
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    kl = list(dict.fromkeys((s, d, o) for s, d, o, _, _, _ in rys))
    if not kl:
        return
    kol = {"A": "#1baf7a", "F1": "#2a78d6", "F2": "#eb6834"}
    fig, axes = plt.subplots(len(kl), 1, figsize=(9, 2.1 * len(kl)), squeeze=False)
    for ax, k in zip(axes[:, 0], kl):
        for s, d, o, w, f0, r in rys:
            if (s, d, o) != k:
                continue
            m = (r["f"] >= 0.03) & (r["f"] <= 0.5)
            ax.plot(60 * r["f"][m], r["laczne"][m] / np.nanmedian(r["laczne"][m]), lw=0.9, color=kol[w], label=w)
            ax.axvline(60 * f0, color="#0b0b0b", ls="--", lw=0.8)
        ax.axvspan(60 * PASMO[0], 60 * PASMO[1], color="grey", alpha=0.06, lw=0)
        ax.set_ylabel(f"{k[0]}\n{k[1]} {k[2]}", fontsize=7)
        ax.legend(fontsize=7, loc="upper right"); ax.grid(alpha=0.3)
    axes[-1, 0].set_xlabel("frequency [/min]; dashed = pilot rhythm")
    fig.suptitle("Pooled spectrum (whitened, / median) - A vs F1 vs F2", fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(WYN, "CF_widma.png"), dpi=120); plt.close(fig)


if __name__ == "__main__":
    main()