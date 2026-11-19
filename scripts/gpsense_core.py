import numpy as np
from scipy.interpolate import CubicSpline
import commonv2 as W

FS = 25
P = 4
MAX_DZIURA = 2
MIN_POKR = 0.9
MAX_MAD_FAZY = 1.0
SYS_GPSENSE = ("GPS", "BDS")


def sesja(ses, dev):
    d = W.urzadzenie(ses, dev, z_faza=True)
    cn = d["cn"]
    sig = list(cn.columns)
    A = 10 ** (cn.to_numpy(float) / 20.0)
    F = d["faza"].reindex(columns=sig).to_numpy(float, copy=True) if "faza" in d else np.full(A.shape, np.nan)
    mad = 1.4826 * np.nanmedian(np.abs(F - np.nanmedian(F, 0)), 0)
    F[:, ~(mad <= MAX_MAD_FAZY)] = np.nan
    return dict(ses=ses, dev=dev, idx=d["idx"], sig=sig, A=A, F=F, AZ=d["az"].reindex(columns=sig).to_numpy(float),
                EL=d["el"].reindex(columns=sig).to_numpy(float), os=W.os_osoby(ses), z_faza=np.isfinite(F).any(0),
                ref_fazy=d.get("ref_fazy"), gps=np.array([s.split()[0] in SYS_GPSENSE for s in sig]))


def _latki(X, maxd=MAX_DZIURA):
    X = X.copy()
    n = len(X)
    t = np.arange(n)
    for j in range(X.shape[1]):
        m = np.isfinite(X[:, j])
        if m.all() or m.sum() < 2:
            continue
        nan_idx = np.flatnonzero(~m)
        grupy = np.split(nan_idx, np.flatnonzero(np.diff(nan_idx) > 1) + 1)
        for g in grupy:
            if len(g) <= maxd and g[0] > 0 and g[-1] < n - 1 and m[g[0] - 1] and m[g[-1] + 1]:
                X[g, j] = np.interp(g, t[m], X[m, j])
    return X


def okno(S, ta, tb, baza=None):
    idx = S["idx"]
    i0 = int(np.floor(ta)) - P - int(idx[0]); i1 = int(np.ceil(tb)) + P - int(idx[0]) + 1
    if i0 < 0 or i1 > len(idx):
        return None
    tt = idx[i0:i1].astype(float)
    A = S["A"][i0:i1]; F = S["F"][i0:i1]
    w = (tt >= ta) & (tt <= tb)
    pokr = np.isfinite(A[w]).mean(0)
    Af = _latki(A); Ff = _latki(F)
    if baza is not None:
        mb = (tt >= baza[0]) & (tt < baza[1])
    else:
        mb = w
    a0 = np.nanmean(A[mb], 0) if mb.any() else np.full(A.shape[1], np.nan)
    f0 = np.nanmean(F[mb], 0) if mb.any() else np.full(A.shape[1], np.nan)
    fok = np.isfinite(F[mb]).all(0) & (np.isfinite(F[w]).mean(0) >= MIN_POKR) & np.isfinite(Ff[w]).all(0)
    ph = np.where(fok[None, :], np.nan_to_num(Ff) - np.nan_to_num(f0), 0.0)
    komp = (pokr >= MIN_POKR) & np.isfinite(a0) & (a0 > 0) & np.isfinite(Af[w]).all(0)
    tq = np.arange(ta, tb + 1e-9, 1.0 / FS)
    Zc = np.full((len(tq), A.shape[1]), np.nan + 0j); Za = Zc.copy()
    kol = np.flatnonzero(komp & np.isfinite(Af).all(0))
    if len(kol):
        r = Af[:, kol] / a0[kol]
        z = r * np.exp(1j * ph[:, kol]) - 1.0
        csr = CubicSpline(tt, z.real, axis=0); csi = CubicSpline(tt, z.imag, axis=0)
        Zc[:, kol] = csr(tq) + 1j * csi(tq)
        Za[:, kol] = CubicSpline(tt, r - 1.0, axis=0)(tq) + 0j
    komp = np.zeros(A.shape[1], bool); komp[kol] = True
    with np.errstate(all="ignore"):
        az = np.nanmedian(S["AZ"][i0:i1], 0); el = np.nanmedian(S["EL"][i0:i1], 0)
    return dict(Zc=Zc, Za=Za, var=np.nanmean(np.abs(Zc) ** 2, 0), var_a=np.nanmean(np.abs(Za) ** 2, 0),
                komp=komp, faza_uzyta=fok & komp, az=az, el=el, t=tq)


def _strona(az, os_):
    return ((az - os_ + 540) % 360) - 180


def sektory(O, gps, os_, grupa=None, w="", wszystkie_sys=False):
    syst = np.ones_like(gps) if wszystkie_sys else gps
    az, el, v = O["az"], O["el"], O["var" + w]
    ok = syst & O["komp"] & np.isfinite(az) & np.isfinite(el) & np.isfinite(v)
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


def dtw_pary(X, T):
    B, n = X.shape; m = T.shape[1]
    C = np.abs(X[:, :, None] - T[:, None, :])
    D = np.full((B, n + 1, m + 1), np.inf); D[:, 0, 0] = 0
    for k in range(2, n + m + 1):
        i = np.arange(max(1, k - m), min(n, k - 1) + 1); j = k - i
        D[:, i, j] = C[:, i - 1, j - 1] + np.minimum(np.minimum(D[:, i - 1, j], D[:, i, j - 1]), D[:, i - 1, j - 1])
    return D[:, n, m]


def klasyfikuj(test, szablony, gps, os_, w="", wszystkie_sys=False):
    grupa, st = sektory(test, gps, os_, w=w, wszystkie_sys=wszystkie_sys)
    sz = {c: sektory(o, gps, os_, grupa, w=w, wszystkie_sys=wszystkie_sys)[1] for c, o in szablony.items()}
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
        for j in uz:
            X.append(test["Zc" if not w else "Za"][:, st[j][0]])
            T.append(szablony[c]["Zc" if not w else "Za"][:, s[j][0]])
            wt.append(st[j][1] * s[j][1] / tot if tot > 0 else 0.0); kl.append(c)
    if not X:
        return None, 0, True
    n = min(min(len(x) for x in X), min(len(t) for t in T))
    dist = dtw_pary(np.array([x[:n] for x in X]), np.array([t[:n] for t in T])) * np.array(wt)
    kl = np.array(kl, dtype=object)
    wynik = {c: dist[kl == c].sum() for c in set(kl)}
    return min(wynik, key=wynik.get), len(wsp), fallback


def sredni(okna):
    n = min(len(o["t"]) for o in okna)
    out = {}
    for w in ("Zc", "Za"):
        out[w] = np.nanmean(np.stack([o[w][:n] for o in okna]), 0)
    out["var"] = np.nanmean(np.abs(out["Zc"]) ** 2, 0); out["var_a"] = np.nanmean(np.abs(out["Za"]) ** 2, 0)
    out["komp"] = np.isfinite(out["Zc"].real).all(0) & np.all([o["komp"] for o in okna], 0)
    out["az"] = np.nanmedian([o["az"] for o in okna], 0); out["el"] = np.nanmedian([o["el"] for o in okna], 0)
    out["t"] = okna[0]["t"][:n]
    return out
