import os, sys, math, time, warnings, argparse
import paths
warnings.filterwarnings("ignore")
_K = paths.klucz_wspolny('gpsense_gesty', ('gpsense_gesty', 'gesty_nowy_dzien'))
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE); sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
import data_gpsense_gestures as DG
import gestures_interpolation as I
G = I.G

WYN = os.path.join(TU, "wyniki"); os.makedirs(WYN, exist_ok=True)
L, FS, P = G.L, I.FS, I.P
OS_OSOBY = {"1710": 225.0, "2410": 240.0}
SYS_GPSENSE = ("GPS", "BDS")
MAX_MAD_FAZY = 1.0
K_SZABLONOW = 10
N_PERM = 200
rng = np.random.default_rng(3)


def _binom_p(k, n, p0):
    return float(sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(k, n + 1)))


def przygotuj(d):
    A = d["amp"].to_numpy(float); F = d["faza"].to_numpy(float).copy()
    mad = 1.4826 * np.nanmedian(np.abs(F - np.nanmedian(F, 0)), 0)
    F[:, ~(mad <= MAX_MAD_FAZY)] = np.nan
    d["z_fazy"] = np.isfinite(F).any(0)
    S = A.shape[1]; PAD = 20
    A = np.vstack([np.full((PAD, S), np.nan), A, np.full((PAD, S), np.nan)])
    F = np.vstack([np.full((PAD, S), np.nan), F, np.full((PAD, S), np.nan)])
    i0 = d["idx0"] - PAD
    AZ = np.vstack([np.full((PAD, S), np.nan), d["az"].to_numpy(float), np.full((PAD, S), np.nan)])
    EL = np.vstack([np.full((PAD, S), np.nan), d["el"].to_numpy(float), np.full((PAD, S), np.nan)])
    Zc, Za, az0, el0 = [], [], [], []
    for t in d["t"]:
        i = int(np.floor(t)) - i0
        ctxA = A[i - 1 - P:i + L + P + 1]; ctxF = F[i - 1 - P:i + L + P + 1]
        a0 = np.nanmean(ctxA[P:P + 2], 0)
        fok = np.isfinite(ctxF[P:P + 2 + L]).all(0)
        f0 = np.where(fok, np.mean(ctxF[P:P + 2], 0), 0.0)
        ph = np.where(fok[None, :], np.nan_to_num(ctxF) - f0, 0.0)
        z = ctxA / a0 * np.exp(1j * ph) - 1.0
        Zc.append(_spline_c(z, S)); Za.append(_spline_c((ctxA / a0 - 1.0) + 0j, S))
        az0.append(AZ[i]); el0.append(EL[i])
    d["Zc"] = np.stack(Zc); d["Zc_a"] = np.stack(Za); d["az0"] = np.stack(az0); d["el0"] = np.stack(el0)
    d["var"] = np.nanmean(np.abs(d["Zc"]) ** 2, 1); d["var_a"] = np.nanmean(np.abs(d["Zc_a"]) ** 2, 1)
    d["kompletny"] = np.isfinite(d["Zc"].real).all(1)
    sd = np.nanstd(d["Xs"].reshape(-1, S), 0); sd[~(sd > 0.1)] = np.nan
    d["z"] = np.clip(d["X"] / sd, -6, 6)
    cn = d["mat"].reindex(np.arange(i0, i0 + len(A))).to_numpy(float)
    med = np.nanmedian(cn, 0)
    d["lev"] = np.clip(np.stack([cn[int(np.floor(t)) - i0 - 1:int(np.floor(t)) - i0 + 1] - med for t in d["t"]]) / sd, -6, 6)
    Fz = []
    for t in d["t"]:
        i = int(np.floor(t)) - i0
        Fz.append(F[i + 1:i + 1 + L] - np.mean(F[i - 1:i + 1], 0))
    Fz = np.stack(Fz)
    sdf = np.nanstd(Fz, (0, 1)); sdf[~(sdf > 0)] = np.nan
    d["zf"] = np.clip(Fz / sdf, -6, 6)
    return d


def _spline_c(z, S):
    out = np.full(((L - 1) * FS + 1, S), np.nan + 0j)
    M = np.isfinite(z.real)
    pat, inv = np.unique(M.T, axis=0, return_inverse=True); inv = np.asarray(inv).ravel()
    for pi, m in enumerate(pat):
        if m.sum() < 2:
            continue
        cols = np.flatnonzero(inv == pi)
        Wq, nanq = I.wagi("spline 25 Hz", m, 1, L)
        v = Wq @ z[m][:, cols].real + 1j * (Wq @ z[m][:, cols].imag)
        v[nanq] = np.nan
        out[:, cols] = v
    return out


def dtw_pary(X, T):
    B, n = X.shape; m = T.shape[1]
    C = np.abs(X[:, :, None] - T[:, None, :])
    D = np.full((B, n + 1, m + 1), np.inf); D[:, 0, 0] = 0
    for k in range(2, n + m + 1):
        i = np.arange(max(1, k - m), min(n, k - 1) + 1); j = k - i
        D[:, i, j] = C[:, i - 1, j - 1] + np.minimum(np.minimum(D[:, i - 1, j], D[:, i, j - 1]), D[:, i - 1, j - 1])
    return D[:, n, m]


def _strona(az, os_):
    return ((az - os_ + 540) % 360) - 180


def sektory(d, nr, os_, grupa=None, w=""):
    syst = np.array([s.split()[0] in SYS_GPSENSE for s in d["syg"]])
    az, el, v = d["az0"][nr], d["el0"][nr], d["var" + w][nr]
    ok = syst & d["kompletny"][nr] & np.isfinite(az) & np.isfinite(el)
    dl = _strona(az, os_)
    lewa = dl > 0; gora = el >= 40
    if grupa is None:
        sL, sP = v[ok & lewa], v[ok & ~lewa]
        st = bool(np.mean(sL) >= np.mean(sP)) if len(sL) and len(sP) else bool(len(sL))
        m1 = ok & (lewa == st)
        sG, sD = v[m1 & gora], v[m1 & ~gora]
        g = bool(np.mean(sG) >= np.mean(sD)) if len(sG) and len(sD) else bool(len(sG))
        grupa = (st, g)
    m = ok & (lewa == grupa[0]) & (gora == grupa[1])
    sek = {}
    for k in np.flatnonzero(m):
        model = "D" if abs(dl[k]) < 90 else "R"
        key = (model, int(az[k] // 30), int(min(el[k], 89.9) // 20))
        if key not in sek or v[k] > sek[key][1]:
            sek[key] = (k, v[k])
    return grupa, sek


def gpsense_klasyfikuj(test, nr, szablony, os_, w=""):
    grupa, st = sektory(test, nr, os_, w=w)
    sz = {c: sektory(dd, n, os_, grupa, w=w)[1] for c, (dd, n) in szablony.items()}
    wsp = set(st)
    for s in sz.values():
        wsp &= set(s)
    fallback = not wsp
    X, T, wt, kl = [], [], [], []
    for c, s in sz.items():
        uz = sorted(wsp) if wsp else sorted(set(st) & set(s))
        if not uz:
            continue
        tot = sum(s[j][1] for j in uz)
        dd, n = szablony[c]
        for j in uz:
            X.append(test["Zc" + w][nr][:, st[j][0]]); T.append(dd["Zc" + w][n][:, s[j][0]])
            wt.append(st[j][1] * s[j][1] / tot); kl.append(c)
    if not X:
        return None, 0, True
    dist = dtw_pary(np.array(X), np.array(T)) * np.array(wt)
    kl = np.array(kl, dtype=object)
    wynik = {c: dist[kl == c].sum() for c in set(kl)}
    return min(wynik, key=wynik.get), len(wsp), fallback


def szablon_sredni(d, idx):
    out = {"syg": d["syg"]}
    for w in ("", "_a"):
        Zm = np.nanmean(d["Zc" + w][idx], 0)
        out["Zc" + w] = Zm[None]; out["var" + w] = np.nanmean(np.abs(Zm) ** 2, 0)[None]
    out["kompletny"] = np.isfinite(out["Zc"].real).all(1)
    out["az0"] = np.nanmedian(d["az0"][idx], 0)[None]; out["el0"] = np.nanmedian(d["el0"][idx], 0)[None]
    return out


def gpsense_zadanie(dane, os_, k_sz, w="", sredni=False):
    ok, nwsp, fb = [], [], 0
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        sz = {}
        for d in dane:
            for c in np.unique(d["y"]):
                idx = np.flatnonzero((d["rnd"] == tr) & (d["y"] == c))
                sz[c] = (szablon_sredni(d, idx), 0) if sredni else (d, idx[min(k_sz, len(idx) - 1)])
        for d in dane:
            for nr in np.flatnonzero(d["rnd"] == te):
                p, nw, f = gpsense_klasyfikuj(d, nr, sz, os_, w=w)
                ok.append(p == d["y"][nr]); nwsp.append(nw); fb += f
    return np.array(ok), dict(sektory_wspolne_med=float(np.median(nwsp)), fallback=fb)


def cechy(d, tryb, pole):
    Zm = d[pole]
    if tryb == "sygnaly":
        return Zm, list(d["syg"])
    N, Lw, S = Zm.shape
    klucze = [(a, e) for a in range(12) for e in range(5)]
    out = np.full((N, Lw, len(klucze)), np.nan)
    for nr in range(N):
        az, el = d["az0"][nr], d["el0"][nr]
        ok = np.isfinite(az) & np.isfinite(el)
        sid = np.where(ok, (np.nan_to_num(az) // 30).astype(int) * 5 + (np.clip(np.nan_to_num(el), 0, 89.9) // 20).astype(int), -1)
        for m in np.unique(sid[sid >= 0]):
            out[nr, :, m] = np.nanmean(Zm[nr][:, sid == m], 1)
    return out, klucze


def zbierz(dane, tryb, pola):
    bloki, y, rnd = [], [], []
    for pole in pola:
        F, keys = [], None
        wszystkie_k = []
        per = [cechy(d, tryb, pole) for d in dane]
        for _, k in per:
            wszystkie_k += [x for x in k if x not in wszystkie_k]
        for (Fd, k) in per:
            pos = {x: j for j, x in enumerate(k)}
            M = np.full(Fd.shape[:2] + (len(wszystkie_k),), np.nan)
            for j, x in enumerate(wszystkie_k):
                if x in pos:
                    M[:, :, j] = Fd[:, :, pos[x]]
            F.append(M)
        bloki.append(np.concatenate(F))
    for d in dane:
        y += list(d["y"]); rnd += list(d["rnd"])
    Lmax = max(b.shape[1] for b in bloki)
    X = np.concatenate([b for b in bloki], axis=2) if len({b.shape[1] for b in bloki}) == 1 else None
    return X, np.array(y, dtype=object), np.array(rnd)


def srodki(X, y, tr_mask, klasy, wagi=True):
    C = np.stack([np.nanmean(X[tr_mask & (y == c)], 0) for c in klasy])
    pokr = np.stack([np.isfinite(X[tr_mask & (y == c)]).all(1).mean(0) for c in klasy]).min(0)
    ok = (pokr >= 0.5) & np.isfinite(C).all((0, 1))
    if wagi:
        B = np.nanmean(np.nanvar(C, 0), 0)
        Wv = np.nanmean(np.stack([np.nanmean(np.nanvar(X[tr_mask & (y == c)], 0), 0) for c in klasy]), 0)
        w = np.where(ok, B / (Wv + 1e-6), 0.0)
    else:
        w = ok.astype(float)
    return C, np.nan_to_num(w)


def najlepszy_zadanie(dane, tryb="sektory", pola=("z",), wagi=True, perm=False, y_override=None):
    X, y, rnd = zbierz(dane, tryb, pola)
    if y_override is not None:
        y = y_override
    klasy = sorted(set(y))
    ok = []
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        trm, tem = rnd == tr, rnd == te
        C, w = srodki(X, y, trm, klasy, wagi)
        for x, yy in zip(X[tem], y[tem]):
            uz = np.isfinite(x).all(0) & (w > 0)
            if not uz.any():
                ok.append(False); continue
            dd = [np.sum(w[uz] * np.sum((x[:, uz] - C[k][:, uz]) ** 2, 0)) for k in range(len(klasy))]
            ok.append(klasy[int(np.argmin(dd))] == yy)
    return np.array(ok)


def _gps_wszystkie(dane, os_):
    global SYS_GPSENSE
    stare = SYS_GPSENSE
    SYS_GPSENSE = ("GPS", "BDS", "GAL", "GLO", "QZSS", "SBAS")
    try:
        return gpsense_zadanie(dane, os_, 0)[0]
    finally:
        SYS_GPSENSE = stare


def permutacja(dane, fun, n_perm):
    acc0 = fun(None).mean()
    y0 = np.concatenate([d["y"] for d in dane]); r0 = np.concatenate([d["rnd"] for d in dane])
    s0 = np.concatenate([[j] * len(d["y"]) for j, d in enumerate(dane)])
    accs = []
    for _ in range(n_perm):
        yp = y0.copy()
        for j in range(len(dane)):
            for r in ("r1", "r2"):
                m = (s0 == j) & (r0 == r); yp[m] = rng.permutation(y0[m])
        accs.append(fun(yp).mean())
    return float((1 + np.sum(np.array(accs) >= acc0)) / (1 + n_perm)), float(np.percentile(accs, 95))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--szybko", action="store_true", help="no permutations, 3 templates")
    a = ap.parse_args()
    global K_SZABLONOW, N_PERM
    if a.szybko:
        K_SZABLONOW, N_PERM = 3, 0
    lines = []
    def log(x=""):
        print(x, flush=True); lines.append(x)
    t0 = time.time()
    log("gpsense_gestures.py v1 - " + time.strftime("%Y-%m-%d %H:%M"))
    log(f"person axis: room {OS_OSOBY['1710']:.0f} deg (ASSUMED), garden {OS_OSOBY['2410']:.0f} st.; phase when MAD <= {MAX_MAD_FAZY} rad; "
        f"GPSense: {'+'.join(SYS_GPSENSE)}, spline 25 Hz, {K_SZABLONOW} template choices")
    WSZ = {}
    for dz in DG.DNI:
        for dev in ("LC29H", "Pixel"):
            for s in DG.SESJE:
                d = DG.sesja(dz, s, dev)
                if d is None:
                    log(f"  {DG.DNI[dz]} {dev} {s}: skipped (Pixel faulty)"); continue
                przygotuj(d)
                gs = np.array([x.split()[0] in SYS_GPSENSE for x in d["syg"]])
                log(f"  {DG.DNI[dz]} {dev} {s}: {len(d['y'])} reps, signals {len(d['syg'])} (GPS+BDS {gs.sum()}), "
                    f"with phase (QC) {int(d['z_fazy'].sum())} (GPS+BDS {int((d['z_fazy'] & gs).sum())}), phase reference {d['ref_fazy']}")
                WSZ[(dz, dev, s)] = d

    zadania = []
    for dz in DG.DNI:
        for dev in ("LC29H", "Pixel"):
            for s in DG.SESJE:
                if (dz, dev, s) in WSZ:
                    zadania.append((dz, dev, f"{s} {G.PARY[s][0]} / {G.PARY[s][1]}", [WSZ[(dz, dev, s)]], 0.5))
            for nk, ss in ((8, DG.SESJE), (4, ("g3", "g4"))):
                if all((dz, dev, s) in WSZ for s in ss):
                    zadania.append((dz, dev, f"{nk} classes" + (" (g3+g4)" if nk == 4 else ""), [WSZ[(dz, dev, s)] for s in ss], 1 / nk))

    wiersze, decyzje = [], []
    for dz, dev, zad, dane, szansa in zadania:
        os_ = OS_OSOBY[dz]
        R = {}
        if len(dane) == 1:
            po = I.para_obie(dane[0], dane[0]["X"])
            R["DTW-8 (oryginal), wszystkie szablony"] = po["ok_all"]; R["DTW-8 (oryginal), 1 szablon"] = po["ok_one"]
        else:
            for dd in dane:
                dd.setdefault("Xv", {"1 Hz": dd["X"]})
            w = I.wielo_v(dane, "1 Hz")
            R["DTW-8 (oryginal), wszystkie szablony"] = w["wszystkie"]["ok"]; R["DTW-8 (oryginal), 1 szablon"] = w["1 szablon"]["ok"]
        accs, st0 = [], None
        for k in range(K_SZABLONOW):
            okk, st = gpsense_zadanie(dane, os_, k)
            accs.append(okk.mean())
            if k == 0:
                R["GPSense 1:1 (szablon nr 1)"] = okk; st0 = st
        R["  ablacja GPSense: bez fazy (sama amplituda)"] = gpsense_zadanie(dane, os_, 0, w="_a")[0]
        R["  ablacja GPSense: szablon = srednia rundy"] = gpsense_zadanie(dane, os_, 0, sredni=True)[0]
        R["  ablacja GPSense: wszystkie systemy"] = _gps_wszystkie(dane, os_)
        R["NAJLEPSZY"] = najlepszy_zadanie(dane)
        R["  ablacja: bez sektorow (kazdy sygnal)"] = najlepszy_zadanie(dane, tryb="sygnaly")
        R["  ablacja: bez wag"] = najlepszy_zadanie(dane, wagi=False)
        R["  ablacja: + faza (1 Hz)"] = najlepszy_zadanie(dane, pola=("z", "zf"))
        R["  kontrola: NAJLEPSZY na poziomie C/N0 przed gestem"] = najlepszy_zadanie(dane, pola=("lev",))
        p_perm = perm95 = p_perm_s = perm95_s = np.nan
        if N_PERM:
            p_perm, perm95 = permutacja(dane, lambda yp: najlepszy_zadanie(dane, y_override=yp), N_PERM)
            p_perm_s, perm95_s = permutacja(dane, lambda yp: najlepszy_zadanie(dane, tryb="sygnaly", y_override=yp), N_PERM)
        n = len(R["NAJLEPSZY"])
        assert all(len(v) == n for v in R.values()), {k: len(v) for k, v in R.items()}
        base_all, base_one = R["DTW-8 (oryginal), wszystkie szablony"], R["DTW-8 (oryginal), 1 szablon"]
        for met, ok in R.items():
            k = int(ok.sum())
            ref = base_one if "GPSense" in met else base_all
            b, c, pm = I.mcnemar(ref, ok) if not (met.startswith("DTW-8") or "kontrola" in met) else (0, 0, np.nan)
            wiersze.append(dict(dzien=DG.DNI[dz], urz=dev, zadanie=zad, metoda=met.strip(), k=k, n=n, trafnosc=k / n,
                                szansa=szansa, p_vs_szansa=_binom_p(k, n, szansa),
                                odniesienie_McNemar=("DTW-8, 1 szablon" if "GPSense" in met else "DTW-8, wszystkie")
                                if not (met.startswith("DTW-8") or "kontrola" in met) else "",
                                tylko_odniesienie_dobrze=b, tylko_metoda_dobrze=c, p_McNemar=pm,
                                GPSense_srednia_10_szablonow=np.mean(accs) if met.startswith("GPSense") else np.nan,
                                GPSense_min=np.min(accs) if met.startswith("GPSense") else np.nan,
                                GPSense_max=np.max(accs) if met.startswith("GPSense") else np.nan,
                                GPSense_sektory_wspolne=st0["sektory_wspolne_med"] if met.startswith("GPSense") else np.nan,
                                GPSense_fallback=st0["fallback"] if met.startswith("GPSense") else np.nan,
                                glowne=met in ("GPSense 1:1 (szablon nr 1)", "NAJLEPSZY"),
                                p_perm=p_perm if met == "NAJLEPSZY" else (p_perm_s if "bez sektorow" in met else np.nan),
                                perm95=perm95 if met == "NAJLEPSZY" else (perm95_s if "bez sektorow" in met else np.nan)))
            for j, o in enumerate(ok):
                decyzje.append(dict(dzien=dz, urz=dev, zadanie=zad, metoda=met.strip(), nr=j, ok=int(o)))
        log(f"\n{DG.DNI[dz]} | {dev} | {zad}  (n {n}, chance {szansa:.0%})")
        for met, ok in R.items():
            extra = ""
            if met.startswith("GPSense"):
                extra = (f"   [{K_SZABLONOW} szablonow: srednio {np.mean(accs):.0%}, {np.min(accs):.0%}-{np.max(accs):.0%}; "
                         f"common sectors (median) {st0['sektory_wspolne_med']:.0f}, fallback {st0['fallback']}]")
            if met == "NAJLEPSZY" and N_PERM:
                extra = f"   [permutacja p {p_perm:.3f}, 95% rozkladu {perm95:.0%}]"
            if "bez sektorow" in met and N_PERM:
                extra = f"   [permutacja p {p_perm_s:.3f}, 95% rozkladu {perm95_s:.0%}]"
            log(f"  {met:52s} {ok.mean():6.1%}{extra}")
        pd.DataFrame(wiersze).to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8")

    log("\n== Sensitivity of GPSense to the room-axis azimuth (pairs, template no. 1)")
    wr = []
    for (dz, dev, s), d in WSZ.items():
        if dz != "1710":
            continue
        accs = {os_: gpsense_zadanie([d], os_, 0)[0].mean() for os_ in (195.0, 225.0, 255.0)}
        wr.append(dict(urz=dev, sesja=s, **{f"os_{int(k)}": v for k, v in accs.items()}))
        log(f"  {dev} {s}: " + ", ".join(f"{int(k)} st. {v:.0%}" for k, v in accs.items()))
    pd.DataFrame(wr).to_csv(os.path.join(WYN, "wrazliwosc_os_pokoju.csv"), index=False, encoding="utf-8")
    pd.DataFrame(decyzje).to_csv(os.path.join(WYN, "decyzje.csv"), index=False, encoding="utf-8")
    T = pd.DataFrame(wiersze)
    log("\n== Summary (accuracy; chance in brackets)")
    piv = T.pivot_table(index=["dzien", "urz", "zadanie"], columns="metoda", values="trafnosc", sort=False)
    kol = ["DTW-8 (oryginal), wszystkie szablony", "DTW-8 (oryginal), 1 szablon", "GPSense 1:1 (szablon nr 1)", "NAJLEPSZY"]
    log(f"  {'task':60s}" + "".join(f"{c[:18]:>20s}" for c in kol))
    for k, r in piv.iterrows():
        log(f"  {' | '.join(k):60s}" + "".join(f"{r[c]:20.0%}" for c in kol))
    G_ = T[T.glowne]
    ntest = int(G_.p_McNemar.notna().sum())
    log(f"\nMcNemar tests - main comparisons (GPSense 1:1 vs DTW-8 1 template; BEST vs DTW-8 all): {ntest}; "
        f"Bonferroni threshold {0.05/ntest:.1e}; significant after correction:")
    for r in G_[G_.p_McNemar < 0.05 / ntest].itertuples():
        log(f"  {r.dzien} {r.urz} {r.zadanie} - {r.metoda}: {r.trafnosc:.0%} (vs {r.odniesienie_McNemar}; "
            f"{r.tylko_odniesienie_dobrze}/{r.tylko_metoda_dobrze}, p {r.p_McNemar:.2g})")
    A_ = T[T.metoda == "ablacja: bez sektorow (kazdy sygnal)"]
    log(f"\nVariant 'without sectors' (chosen AFTER the results as the best - treat with caution), McNemar vs DTW-8 "
        f"all, threshold {0.05/len(A_):.1e} ({len(A_)} tests):")
    for r in A_.itertuples():
        log(f"  {r.dzien} | {r.urz} | {r.zadanie}: {r.trafnosc:.0%} (perm p {r.p_perm:.3f}; McNemar "
            f"{r.tylko_odniesienie_dobrze}/{r.tylko_metoda_dobrze}, p {r.p_McNemar:.2g}{' *' if r.p_McNemar < 0.05/len(A_) else ''})")
    log(f"\nTime: {time.time() - t0:.0f} s")
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    try:
        import plots_gpsense_gestures
        plots_gpsense_gestures.rysuj(T)
    except ImportError as e:
        print("plots skipped:", e)


if __name__ == "__main__":
    main()
