import os, sys, glob, math, time, warnings, argparse
import paths
warnings.filterwarnings("ignore")
_K = paths.klucz_wspolny('gpsense_gesty', ('gpsense_gesty', 'gesty_nowy_dzien'))
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
import common as W
import gestures as G
import gestures8 as G8

DANE = paths.dane_lokalne(_K)
WYN = os.path.join(TU, "wyniki")
os.makedirs(WYN, exist_ok=True)
FS = 25
P = 4
WARIANTY = ("1 Hz", "liniowa 25 Hz", "spline 25 Hz")
SESJE = ("g1", "g2", "g3", "g4")
DNI = {"1710": "pokoj 17.10", "2410": "ogrod 24.10"}


def _binom_p(k, n, p0):
    return float(sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(k, n + 1)))
G.binom_p = _binom_p


def mcnemar(ok_a, ok_b):
    ok_a, ok_b = np.asarray(ok_a, bool), np.asarray(ok_b, bool)
    b = int(np.sum(ok_a & ~ok_b)); c = int(np.sum(~ok_a & ok_b)); n = b + c
    if n == 0:
        return b, c, 1.0
    p = 2 * sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return b, c, float(min(1.0, p))


def ustaw_dzien(dzien):
    U = os.path.join(DANE, dzien)
    W.M = U + "/malina"
    W.CACHE = os.path.join(paths.cache(_K), dzien); os.makedirs(W.CACHE, exist_ok=True)
    W.SES = {}
    for s in SESJE:
        kat = sorted(glob.glob(f"{W.M}/*-{s}"))
        px = [p for p in sorted(glob.glob(f"{U}/{s}/gnss_log_*.txt")) if "rnx" not in p]
        W.SES[s] = (os.path.basename(kat[-1]), px[-1])


def _spline_nak(x, Y, xq):
    n = len(x)
    if n < 4:
        return np.stack([np.interp(xq, x, Y[:, j]) for j in range(Y.shape[1])], 1)
    h = np.diff(x)
    A = np.zeros((n, n)); R = np.zeros((n, Y.shape[1]))
    A[0, 0], A[0, 1], A[0, 2] = h[1], -(h[0] + h[1]), h[0]
    A[-1, -3], A[-1, -2], A[-1, -1] = h[-1], -(h[-2] + h[-1]), h[-2]
    for i in range(1, n - 1):
        A[i, i - 1], A[i, i], A[i, i + 1] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        R[i] = 6 * ((Y[i + 1] - Y[i]) / h[i] - (Y[i] - Y[i - 1]) / h[i - 1])
    Mm = np.linalg.solve(A, R)
    k = np.clip(np.searchsorted(x, xq, side="right") - 1, 0, n - 2)
    hk = h[k][:, None]
    a = (x[k + 1][:, None] - xq[:, None]) / hk; b = (xq[:, None] - x[k][:, None]) / hk
    return a * Y[k] + b * Y[k + 1] + ((a ** 3 - a) * Mm[k] + (b ** 3 - b) * Mm[k + 1]) * hk ** 2 / 6


_WAGI = {}


def wagi(metoda, mask, w0, n):
    key = (metoda, mask.tobytes(), w0, n)
    if key in _WAGI:
        return _WAGI[key]
    off = np.arange(-1 - P, w0 + n + P)
    xq = w0 + np.arange((n - 1) * FS + 1) / FS
    xv = off[mask].astype(float)
    nanq = np.zeros(len(xq), bool)
    if len(xv) < 2:
        Wq = np.zeros((len(xq), len(xv))); nanq[:] = True
    else:
        I = np.eye(len(xv))
        Wq = (np.stack([np.interp(xq, xv, I[:, j]) for j in range(len(xv))], 1) if metoda == "liniowa 25 Hz"
              else _spline_nak(xv, I, xq))
        near = np.rint(xq + 1e-9).astype(int)
        nanq = ~mask[near - off[0]] | (xq < xv.min()) | (xq > xv.max())
    _WAGI[key] = (Wq, nanq)
    return Wq, nanq


def macierz(mat):
    t0 = int(mat.index.min()) - 20; t1 = int(mat.index.max()) + 20
    return mat.reindex(np.arange(t0, t1 + 1)).values.astype(float), t0


def okno(A, t0, t, b0, w0, n, metoda):
    i = int(np.floor(t)) - t0
    base = np.nanmean(A[i + b0 - 1:i + b0 + 1], axis=0)
    if metoda == "1 Hz":
        return A[i + w0:i + w0 + n] - base
    ctx = A[i - 1 - P:i + w0 + n + P]
    out = np.full(((n - 1) * FS + 1, A.shape[1]), np.nan)
    M = ~np.isnan(ctx)
    pat, inv = np.unique(M.T, axis=0, return_inverse=True)
    inv = np.asarray(inv).ravel()
    for pi, m in enumerate(pat):
        if m.sum() < 2:
            continue
        cols = np.flatnonzero(inv == pi)
        Wq, nanq = wagi(metoda, m, w0, n)
        v = Wq @ ctx[m][:, cols]
        v[nanq] = np.nan
        out[:, cols] = v
    return out - base


def segmenty_v(d, metoda, b0=0, w0=1, n=G.L):
    A, t0 = macierz(d["mat"])
    return np.stack([okno(A, t0, t, b0, w0, n, metoda) for t in d["t"]])


def dtw_wiele(x, T):
    m, n2, S = T.shape; n = len(x)
    C = np.zeros((m, n, n2))
    for s in range(S):
        C += np.abs(x[None, :, s, None] - T[:, None, :, s])
    D = np.full((m, n + 1, n2 + 1), np.inf); D[:, 0, 0] = 0
    for k in range(2, n + n2 + 1):
        i = np.arange(max(1, k - n2), min(n, k - 1) + 1); j = k - i
        D[:, i, j] = C[:, i - 1, j - 1] + np.minimum(np.minimum(D[:, i - 1, j], D[:, i, j - 1]), D[:, i - 1, j - 1])
    return D[:, n, n2]


def knn(Xtr, ytr, Xte, jeden=False):
    if jeden:
        idx = [np.flatnonzero(ytr == c)[0] for c in np.unique(ytr)]
        Xtr, ytr = Xtr[idx], ytr[idx]
    return np.array([ytr[int(np.argmin(dtw_wiele(x, Xtr)))] for x in Xte])


def para_v(d, Xv, kier):
    tr, te = ("r1", "r2") if kier == "r1->r2" else ("r2", "r1")
    mtr, mte = d["rnd"] == tr, d["rnd"] == te
    valid = (np.mean(~np.isnan(d["X"][mtr, 0, :]), 0) >= 0.9) & (np.mean(~np.isnan(d["X"][mte, 0, :]), 0) >= 0.9)
    sel, _ = G.wybierz(d["X"][mtr], d["Xs"], valid)
    Xtr = np.nan_to_num(Xv[mtr][:, :, sel]); Xte = np.nan_to_num(Xv[mte][:, :, sel])
    y = d["y"][mte]
    return dict(ok_all=knn(Xtr, d["y"][mtr], Xte) == y, ok_one=knn(Xtr, d["y"][mtr], Xte, jeden=True) == y,
                sel=[d["syg"][i] for i in sel])


def para_obie(d, Xv):
    a = para_v(d, Xv, "r1->r2"); b = para_v(d, Xv, "r2->r1")
    return dict(ok_all=np.concatenate([a["ok_all"], b["ok_all"]]),
                ok_one=np.concatenate([a["ok_one"], b["ok_one"]]), sel=a["sel"])


def wielo_v(dane, metoda):
    F, Y, R = [], [], []
    for d in dane:
        mtr = d["rnd"] == "r1"
        valid = np.mean(~np.isnan(d["X"][:, 0, :]), 0) >= 0.9
        sel, _ = G.wybierz(d["X"][mtr], d["Xs"], valid)
        F.append(G8.profil(d["Xv"][metoda], sel)); Y += list(d["y"]); R += list(d["rnd"])
    F = np.concatenate(F); Y = np.array(Y, dtype=object); R = np.array(R)
    out = {}
    for tryb, jeden in (("wszystkie", False), ("1 szablon", True)):
        ok, T, Pp = [], [], []
        for tr, te in (("r1", "r2"), ("r2", "r1")):
            mtr, mte = R == tr, R == te
            p = knn(F[mtr], Y[mtr], F[mte], jeden=jeden)
            ok += list(p == Y[mte]); T += list(Y[mte]); Pp += list(p)
        out[tryb] = dict(ok=np.array(ok), T=np.array(T, dtype=object), P=np.array(Pp, dtype=object))
    return out


def podzbior(d, m, y):
    d2 = dict(d)
    for k in ("X", "rnd", "t", "faza"):
        d2[k] = d[k][m]
    d2["y"] = y
    return d2


def wczytaj(dzien):
    ustaw_dzien(dzien)
    out = {}
    for dev in ("LC29H", "Pixel"):
        for s in SESJE:
            d = G.sesja_dane(s, dev)
            if dev == "Pixel":
                ok = G.pixel_ok(s, d["t"])
                print(f"  {DNI[dzien]} Pixel {s}: repetitions with Pixel >= 20 signals {ok.sum()}/{len(ok)} (session counted as a whole)")
            f = W.fazy(s); d["faza"] = np.asarray(f[f.etap.str.startswith("r")].faza, dtype=object)
            d["Xv"] = {m: (d["X"] if m == "1 Hz" else segmenty_v(d, m)) for m in WARIANTY}
            out[(dev, s)] = d
            print(f"  {DNI[dzien]} {dev} {s}: {len(d['y'])} repetitions, {len(d['syg'])} signals")
    return out


REF = {
    ("1710", "LC29H", "g1"): "70%", ("1710", "LC29H", "g2"): "56%", ("1710", "LC29H", "g3"): "99% (176/177)",
    ("1710", "LC29H", "g4"): "58%", ("1710", "Pixel", "g3"): "94%", ("1710", "Pixel", "g4"): "61%",
    ("2410", "LC29H", "g1"): "52%", ("2410", "LC29H", "g2"): "60%", ("2410", "LC29H", "g3"): "91% (91/100)",
    ("2410", "LC29H", "g4"): "70%", ("2410", "Pixel", "g1"): "54%", ("2410", "Pixel", "g2"): "53%",
    ("2410", "Pixel", "g3"): "89%", ("2410", "Pixel", "g4"): "49%",
}


def regresja(D, dzien, log):
    log(f"\n== Regression 1 Hz - {DNI[dzien]}")
    for (dev, s), d in D.items():
        Xm = segmenty_v(d, "1 Hz")
        r = G.para(d, "r1->r2"); r2 = G.para(d, "r2->r1")
        k_or = r["k_all"] + r2["k_all"]; n = r["n"] + r2["n"]
        po = para_obie(d, d["X"]); k_my = int(po["ok_all"].sum())
        same_x = np.allclose(Xm, d["X"], equal_nan=True)
        log(f"  {dev} {s}: window == original: {same_x}; pair original code {k_or}/{n} = {k_or/n:.0%}, "
            f"fast DTW {k_my}/{n} = {k_my/n:.0%}; entry: {REF.get((dzien, dev, s), '-')}")
    d = next(iter(D.values())); x = np.nan_to_num(d["X"][0]); T = np.nan_to_num(d["X"][1:6])
    a = np.array([G.dtw(x, t) for t in T]); b = dtw_wiele(x, T)
    log(f"  fast DTW vs gesty.dtw (5 pairs): max |difference| = {np.max(np.abs(a - b)):.2e}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--regresja", action="store_true")
    a = ap.parse_args()
    lines = []
    def log(x=""):
        print(x); lines.append(x)
    t_start = time.time()
    log("A9 - interpolation 1 -> 25 Hz before DTW (gestures g1-g4), gestures_interpolation.py v1, " + time.strftime("%Y-%m-%d %H:%M"))
    log(f"Variants: {', '.join(WARIANTY)}; interpolation context +/-{P} s; signal selection always at 1 Hz (training round)")
    WSZ = {}
    for dzien in DNI:
        log(f"\nLoading {DNI[dzien]} ...")
        WSZ[dzien] = wczytaj(dzien)
        regresja(WSZ[dzien], dzien, log)
    if a.regresja:
        open(os.path.join(WYN, "regresja.txt"), "w", encoding="utf-8").write("\n".join(lines)); return

    wiersze, decyzje = [], []
    def zapisz(dzien, dev, zadanie, tryb, oks, szansa, n_klas):
        base = oks["1 Hz"]
        for m in WARIANTY:
            ok = oks[m]; k, n = int(ok.sum()), len(ok)
            b, c, pm = mcnemar(base, ok) if m != "1 Hz" else (0, 0, np.nan)
            wiersze.append(dict(dzien=DNI[dzien], urz=dev, zadanie=zadanie, klasy=n_klas, tryb=tryb, wariant=m,
                                k=k, n=n, trafnosc=k / n, szansa=szansa, p_vs_szansa=_binom_p(k, n, szansa),
                                tylko_1Hz_dobrze=b, tylko_interp_dobrze=c, p_mcnemar_vs_1Hz=pm))
            for idx, o in enumerate(ok):
                decyzje.append(dict(dzien=dzien, urz=dev, zadanie=zadanie, tryb=tryb, wariant=m, nr=idx, ok=int(o)))

    log("\n== 1) Class pairs in a session (DTW 1-NN, r1->r2 + r2->r1)")
    for dzien, D in WSZ.items():
        for (dev, s), d in D.items():
            R = {m: para_obie(d, d["Xv"][m]) for m in WARIANTY}
            for tryb, key in (("wszystkie", "ok_all"), ("1 szablon", "ok_one")):
                zapisz(dzien, dev, f"{s} {G.PARY[s][0]} / {G.PARY[s][1]}", tryb, {m: R[m][key] for m in WARIANTY}, 0.5, 2)
            txt = "; ".join(f"{m} {R[m]['ok_all'].mean():.0%}" for m in WARIANTY)
            log(f"  {DNI[dzien]} {dev:5s} {s}: {txt}   (entry: {REF.get((dzien, dev, s), '-')})")

    log("\n== 2) Multi-class (profile of 8 signals -> DTW 1-NN)")
    for dzien, D in WSZ.items():
        for dev, ss, nk in (("LC29H", SESJE, 8), ("Pixel", SESJE, 8), ("LC29H", ("g3", "g4"), 4), ("Pixel", ("g3", "g4"), 4)):
            dane = [D[(dev, s)] for s in ss if (dev, s) in D]
            if len(dane) < len(ss):
                log(f"  {DNI[dzien]} {dev} {nk} classes: skipped (no Pixel session)"); continue
            R = {m: wielo_v(dane, m) for m in WARIANTY}
            for tryb in ("wszystkie", "1 szablon"):
                zapisz(dzien, dev, f"{nk} klas" + (" (g3+g4)" if nk == 4 else ""), tryb,
                       {m: R[m][tryb]["ok"] for m in WARIANTY}, 1 / nk, nk)
            log(f"  {DNI[dzien]} {dev:5s} {nk} classes: " + "; ".join(
                f"{m} {R[m]['wszystkie']['ok'].mean():.1%} (1 szablon {R[m]['1 szablon']['ok'].mean():.1%})" for m in WARIANTY))
            for m in ("1 Hz", "spline 25 Hz"):
                cm = pd.crosstab(pd.Series(R[m]["wszystkie"]["T"], name="prawda"), pd.Series(R[m]["wszystkie"]["P"], name="pred"))
                cm.to_csv(os.path.join(WYN, f"macierz_{dzien}_{dev}_{nk}klas_{m.replace(' ', '')}.csv"), encoding="utf-8")

    log("\n== 3) Controls")
    kontrole = []
    for dzien, D in WSZ.items():
        for (dev, s), d in D.items():
            k, n = G8.kontrola_poziomu(d)
            kontrole.append(dict(dzien=DNI[dzien], urz=dev, sesja=s, kontrola="poziom C/N0 przed gestem (1 Hz)", wariant="-", k=k, n=n, trafnosc=k / n))
            okn = {}
            for nazwa, (b0, w0, nn) in {"gest (+1..+2)": (0, 1, 2), "po gescie (+5..+6)": (4, 5, 2)}.items():
                oks = {}
                for m in WARIANTY:
                    Xw = segmenty_v(d, m, b0, w0, nn)
                    oks[m] = para_obie(d, Xw)["ok_all"]
                    kontrole.append(dict(dzien=DNI[dzien], urz=dev, sesja=s, kontrola=nazwa, wariant=m,
                                         k=int(oks[m].sum()), n=len(oks[m]), trafnosc=oks[m].mean()))
                okn[nazwa] = oks
            log(f"  {DNI[dzien]} {dev:5s} {s}: level {k}/{n} = {k/n:.0%}; " + "; ".join(
                f"{nz}: " + "/".join(f"{o[m].mean():.0%}" for m in WARIANTY) for nz, o in okn.items()) + "  [1 Hz/lin/spline]")
            if s == "g4":
                mo = np.array([str(f).startswith("OBROT") for f in d["faza"]])
                d2 = podzbior(d, mo, d["faza"][mo]); d2["Xv"] = {m: d["Xv"][m][mo] for m in WARIANTY}
                oks = {m: para_obie(d2, d2["Xv"][m])["ok_all"] for m in WARIANTY}
                kc, nc = G8.kontrola_poziomu(d2)
                zapisz(dzien, dev, "g4 obrot L / P", "wszystkie", oks, 0.5, 2)
                log(f"  {DNI[dzien]} {dev:5s} turn L/R: " + "; ".join(f"{m} {oks[m].mean():.0%}" for m in WARIANTY)
                    + f"; level control {kc}/{nc} = {kc/nc:.0%}")
                kontrole.append(dict(dzien=DNI[dzien], urz=dev, sesja="g4 obrot L/P", kontrola="poziom C/N0 przed gestem (1 Hz)",
                                     wariant="-", k=kc, n=nc, trafnosc=kc / nc))

    T = pd.DataFrame(wiersze); T.to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8")
    pd.DataFrame(decyzje).to_csv(os.path.join(WYN, "decyzje.csv"), index=False, encoding="utf-8")
    pd.DataFrame(kontrole).to_csv(os.path.join(WYN, "kontrole.csv"), index=False, encoding="utf-8")

    log("\n== 4) Summary: change in accuracy relative to 1 Hz (all templates / 1 template)")
    tm = T[T.wariant != "1 Hz"].copy()
    base = T[T.wariant == "1 Hz"].set_index(["dzien", "urz", "zadanie", "tryb"]).trafnosc
    tm["delta_pp"] = 100 * (tm.trafnosc.values - base.loc[list(zip(tm.dzien, tm.urz, tm.zadanie, tm.tryb))].values)
    T.loc[tm.index, "delta_pp"] = tm.delta_pp
    T.to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8")
    ntest = len(tm)
    for m in WARIANTY[1:]:
        for tryb in ("wszystkie", "1 szablon"):
            x = tm[(tm.wariant == m) & (tm.tryb == tryb)]
            log(f"  {m:14s} [{tryb:9s}] tasks {len(x)}: better {int((x.delta_pp > 0).sum())}, worse {int((x.delta_pp < 0).sum())}, "
                f"unchanged {int((x.delta_pp == 0).sum())}; median {x.delta_pp.median():+.1f} pp, "
                f"range {x.delta_pp.min():+.1f}..{x.delta_pp.max():+.1f} pp; McNemar p<0.05: {int((x.p_mcnemar_vs_1Hz < 0.05).sum())}")
    log(f"  McNemar tests in total: {ntest} -> Bonferroni threshold 0.05/{ntest} = {0.05/ntest:.1e}; "
        f"significant after correction: {int((tm.p_mcnemar_vs_1Hz < 0.05 / ntest).sum())}")
    sig = tm[tm.p_mcnemar_vs_1Hz < 0.05].sort_values("p_mcnemar_vs_1Hz")
    for r in sig.itertuples():
        log(f"    p<0.05: {r.dzien} {r.urz} {r.zadanie} [{r.tryb}] {r.wariant}: {r.delta_pp:+.1f} pp "
            f"(only 1 Hz correct {r.tylko_1Hz_dobrze}, only interp. correct {r.tylko_interp_dobrze}, p {r.p_mcnemar_vs_1Hz:.3g})")
    log(f"\nTime: {time.time() - t_start:.0f} s")
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    import pickle
    pickle.dump({dz: {k: dict(t=d["t"], y=d["y"], rnd=d["rnd"], syg=d["syg"]) for k, d in D.items()} for dz, D in WSZ.items()},
                open(os.path.join(paths.cache(_K), "meta.pkl"), "wb"))
    try:
        import plots_interpolation
        plots_interpolation.rysuj(WSZ, T)
    except ImportError as e:
        print("Plots skipped (no matplotlib?):", e)


if __name__ == "__main__":
    main()
