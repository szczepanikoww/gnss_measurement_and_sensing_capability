import os, sys, io, glob, datetime as dt
from collections import defaultdict
import numpy as np, pandas as pd
import paths

_K = paths.klucz_wspolny('gpsense_gesty', ('gpsense_gesty', 'gesty_nowy_dzien'))
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
sys.path.insert(0, paths.CODE)
import common as W
import gestures as G
import phase_finesat as FS
import msm7

DANE = os.environ.get("GG_DANE", paths.dane_lokalne(_K))
DNI = {"1710": "pokoj 17.10", "2410": "ogrod 24.10"}
SESJE = ("g1", "g2", "g3", "g4")
LAMBDA = {"L1": 299792458.0 / 1575.42e6, "L5": 299792458.0 / 1176.45e6}
PX_SYS = {1: "GPS", 2: "SBAS", 3: "GLO", 4: "QZSS", 5: "BDS", 6: "GAL", 7: "NavIC"}


def ustaw_dzien(dzien):
    U = os.path.join(DANE, dzien)
    W.M = U + "/malina"
    W.CACHE = os.path.join(paths.cache(_K), dzien); os.makedirs(W.CACHE, exist_ok=True)
    W.SES = {}
    for s in SESJE:
        kat = sorted(glob.glob(f"{W.M}/*-{s}"))
        px = [p for p in sorted(glob.glob(f"{U}/{s}/gnss_log_*.txt")) if "rnx" not in p]
        W.SES[s] = (os.path.basename(kat[-1]), px[-1])


def _klucz_gsv(kl):
    sy, prn, pas = kl.split()
    p = int(prn)
    if sy == "GLO":
        p += 64
    elif sy == "QZSS":
        p += 192
    return f"{sy} {p} {pas}"


def pixel_status(path):
    az, el = defaultdict(dict), defaultdict(dict)
    kr = ks = None; t_last = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("# Raw,"):
                kr = line[2:].strip().split(",")
                i_t = kr.index("utcTimeMillis")
            elif line.startswith("# Status,"):
                ks = line[2:].strip().split(",")
                i_c, i_s, i_f = ks.index("ConstellationType"), ks.index("Svid"), ks.index("CarrierFrequencyHz")
                i_a, i_e, i_u = ks.index("AzimuthDegrees"), ks.index("ElevationDegrees"), ks.index("UnixTimeMillis")
            elif line.startswith("Raw,") and kr:
                f = line.split(",", i_t + 2)
                try:
                    t_last = int(round(float(f[i_t]) / 1000.0))
                except ValueError:
                    pass
            elif line.startswith("Status,") and ks:
                f = line.strip().split(",")
                try:
                    t = int(round(float(f[i_u]) / 1000.0)) if f[i_u] else t_last
                    if t is None:
                        continue
                    sy = PX_SYS.get(int(f[i_c]), "?"); band = "L5" if float(f[i_f]) < 1.3e9 else "L1"
                    k = f"{sy} {int(f[i_s])} {band}"
                    az[k][t] = float(f[i_a]); el[k][t] = float(f[i_e])
                except (ValueError, IndexError):
                    continue
    return pd.DataFrame(az).sort_index(), pd.DataFrame(el).sort_index()


def faza_przetworz(drogi, el, idx, okno=120, stopien=10, prog_slip=0.03):
    pokr = {k: np.isfinite(x).mean() for k, x in drogi.items()}
    kand = [(np.nanmedian(el[k].to_numpy()) if k in el else np.nan, k) for k in drogi
            if pokr[k] >= 0.95 and not k.startswith("SBAS")]
    kand = [c for c in kand if np.isfinite(c[0])]
    if not kand:
        return pd.DataFrame(index=idx), None
    ref = max(kand)[1]
    res = {}
    for k, x in drogi.items():
        if k == ref or np.isfinite(x).sum() < FS.MIN_ODC:
            continue
        y, _ = FS.finesat(x - drogi[ref], okno, stopien, prog_slip)
        res[k] = y
    R = pd.DataFrame(res, index=idx)
    n_ok = R.notna().sum(axis=1)
    cm = R.median(axis=1).where(n_ok >= 4)
    R = R.sub(cm, axis=0)
    R[ref] = -cm
    out = {}
    for k in R.columns:
        lam = LAMBDA.get(k.split()[-1], LAMBDA["L1"])
        out[k] = 2 * np.pi * (R[k].to_numpy() / 1000.0) / lam
    return pd.DataFrame(out, index=idx), ref


def sesja(dzien, s, dev):
    ustaw_dzien(dzien)
    d = G.sesja_dane(s, dev)
    if dev == "Pixel":
        d["pixel_ok"] = G.pixel_ok(s, d["t"])
    f = W.fazy(s); d["faza_kl"] = np.asarray(f[f.etap.str.startswith("r")].faza, dtype=object)
    mat = d["mat"]
    idx = np.arange(int(mat.index.min()), int(mat.index.max()) + 1)
    d["amp"] = 10 ** (mat.reindex(idx) / 20.0)
    cp = os.path.join(W.CACHE, f"gg_{dev}_{s}.pkl")
    if os.path.exists(cp):
        faza, az, el, ref = pd.read_pickle(cp)
    else:
        if dev == "LC29H":
            _, el, az = W.lc29h(s)
            z = W.zdarzenia(s)
            msm = msm7.dekoduj(os.path.join(W.M, W.SES[s][0], "raw.bin"),
                               dt.datetime.fromtimestamp(z.t0.iloc[0], dt.timezone.utc))
            drogi = {_klucz_gsv(k): v.droga_m.reindex(idx).to_numpy() for k, v in msm.items()}
        else:
            az, el = pixel_status(W.SES[s][1])
            _, _, raw = W.pixel(s)
            r = raw
            st = r.AccumulatedDeltaRangeState.fillna(0).astype(int)
            r = r[((st & 1) > 0) & ((st & 6) == 0) & (r.AccumulatedDeltaRangeMeters != 0)]
            piv = r.pivot_table(index="t", columns="k", values="AccumulatedDeltaRangeMeters", aggfunc="first")
            drogi = {k: piv[k].reindex(idx).to_numpy() for k in piv.columns}
        el = el.reindex(idx).ffill(limit=30).bfill(limit=30); az = az.reindex(idx).ffill(limit=30).bfill(limit=30)
        drogi = {k: x for k, x in drogi.items() if np.isfinite(x).sum() >= FS.MIN_ODC}
        faza, ref = faza_przetworz(drogi, el, idx)
        pd.to_pickle((faza, az, el, ref), cp)
    cols = list(mat.columns)
    d["faza"] = faza.reindex(index=idx, columns=cols)
    d["az"] = az.reindex(index=idx, columns=cols)
    d["el"] = el.reindex(index=idx, columns=cols)
    d["ref_fazy"] = ref
    d["idx0"] = int(idx[0])
    return d
