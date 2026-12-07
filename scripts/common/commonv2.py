import os, io, glob, pickle, datetime as dt
from collections import defaultdict
import numpy as np, pandas as pd
import paths

_K = paths.klucz_wspolny('uzupelnienia_0811', ('uzupelnienia_0811', 'czestosc_faza'))
TU = paths.wyniki(_K)
DANE = os.environ.get("U0811_DANE", paths.dane_lokalne(_K))
CACHE = paths.cache(_K)
os.makedirs(CACHE, exist_ok=True)

SES = {
    "a":     dict(opis="pokoj 17.10, protokol a (obecnosc)", os=225.0,
                  malina="1710/malina/20261017_150004_sw-a",
                  pixel=[["1710/pixel_all/gnss_log_2026_10_17_17_00_10.txt",
                          "1710/a/gnss_log_2026_10_17_17_00_10.txt",
                          "pixel_all_0211/gnss_log_2026_10_17_17_00_10.txt"]]),
    "b":     dict(opis="pokoj 17.10, protokol b (1/2/3 osoby, bloki)", os=225.0,
                  malina="1710/malina/20261017_161840_sw-b",
                  pixel=[["1710/b/gnss_log_2026_10_17_18_18_46.txt",
                          "1710/pixel_all/gnss_log_2026_10_17_18_18_46.txt"]]),
    "b2":    dict(opis="ogrod 24.10, protokol b (1/2 osoby, losowo)", os=240.0,
                  malina="2410/malina/20261024_163657_og-b2",
                  pixel=[["2410/b2/gnss_log_2026_10_24_18_37_03.txt"]]),
    "d2":    dict(opis="pokoj 17.10, oddech siedzac 50 cm, antena 75 cm (d2)", os=225.0,
                  malina="1710/malina/20261017_203214_sw-d2",
                  pixel=[["1710/d/gnss_log_2026_10_17_22_32_19.txt",
                          "1710/pixel_all/gnss_log_2026_10_17_22_32_19.txt"]]),
    "ogrod": dict(opis="ogrod 24.10, dseria (siedzac 50 cm)", os=240.0,
                  malina="2410/malina/20261024_154831_og-dseria",
                  pixel=[["2410/pixel/dseria/gnss_log_2026_10_24_17_48_34.txt"],
                         ["2410/pixel/dseria/gnss_log_2026_10_24_18_01_18.txt"]]),
    "pokoj": dict(opis="pokoj 01.11, dseria (siedzac 50 cm, okno zamkniete)", os=225.0,
                  malina="0111/malina/20261101_141633_sw-dseria",
                  pixel=[["0111/pixel/dseria/gnss_log_2026_11_01_15_16_59.txt"]]),
}
PLIKI_MALINY = ("raw.bin", "zdarzenia.csv", "fazy.csv", "protokol.txt")

LC_SYS = {"GP": "GPS", "GL": "GLO", "GA": "GAL", "GB": "BDS", "GQ": "QZSS"}
PX_SYS = {1: "GPS", 2: "SBAS", 3: "GLO", 4: "QZSS", 5: "BDS", 6: "GAL", 7: "NavIC"}
LC_PASMO = {("GPS", "1"): "L1", ("GPS", "8"): "L5", ("GAL", "7"): "L1", ("GAL", "1"): "L5",
            ("BDS", "1"): "L1", ("BDS", "5"): "L5", ("GLO", "1"): "L1", ("QZSS", "1"): "L1",
            ("QZSS", "8"): "L5"}
LAMBDA = {"L1": 299792458.0 / 1575.42e6, "L5": 299792458.0 / 1176.45e6}
MIN_ODC = 60


def kat(ses):
    return os.path.join(DANE, ses)


def ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=dt.timezone.utc).timestamp()


def zdarzenia(ses):
    d = pd.read_csv(os.path.join(kat(ses), "zdarzenia.csv"))
    d["t0"] = d.start_utc.map(ts); d["t1"] = d.koniec_utc.map(ts)
    return d.reset_index(drop=True)


def fazy(ses):
    p = os.path.join(kat(ses), "fazy.csv")
    if not os.path.exists(p):
        return None
    f = pd.read_csv(p)
    f["t"] = f.t_utc.map(ts)
    return f


def _nmea_ok(s):
    if not s.startswith("$") or "*" not in s:
        return False
    body, _, ck = s[1:].partition("*")
    c = 0
    for ch in body:
        c ^= ord(ch)
    try:
        return c == int(ck[:2], 16)
    except ValueError:
        return False


def _dzien(ses):
    z = zdarzenia(ses)
    return dt.datetime.fromtimestamp(z.t0.iloc[0], dt.timezone.utc)


def lc29h_gsv(ses):
    cp = os.path.join(CACHE, f"lc_gsv_{ses}.pkl")
    if os.path.exists(cp):
        return pickle.load(open(cp, "rb"))
    d0 = _dzien(ses)
    dzien = dt.datetime(d0.year, d0.month, d0.day, tzinfo=dt.timezone.utc).timestamp()
    t = None
    cn, el, az = defaultdict(dict), defaultdict(dict), defaultdict(dict)
    for line in open(os.path.join(kat(ses), "raw.bin"), "rb").read().split(b"\r\n"):
        cut = line.rfind(b"$")
        if cut < 0:
            continue
        try:
            s = line[cut:].decode("ascii")
        except UnicodeDecodeError:
            continue
        if not _nmea_ok(s):
            continue
        f = s[1:s.index("*")].split(",")
        typ = f[0][2:]
        if typ == "GGA":
            h = f[1]
            if len(h) >= 6:
                t = int(round(dzien + int(h[:2]) * 3600 + int(h[2:4]) * 60 + float(h[4:])))
            continue
        if typ != "GSV" or t is None:
            continue
        sy = LC_SYS.get(f[0][:2], f[0][:2])
        dane = f[4:]
        sig = "?"
        if len(dane) % 4 == 1:
            sig = dane[-1]; dane = dane[:-1]
        for i in range(0, len(dane) - 3, 4):
            prn, e, a, c = dane[i:i + 4]
            if not prn:
                continue
            try:
                sys2 = "SBAS" if (sy == "GPS" and int(prn) > 32) else sy
                k = f"{sys2} {int(prn)} {LC_PASMO.get((sy, sig), 'sig' + sig)}"
                if e: el[k][t] = float(e)
                if a: az[k][t] = float(a)
                if c and float(c) > 0: cn[k][t] = float(c)
            except ValueError:
                pass
    out = tuple(pd.DataFrame(x).sort_index() for x in (cn, el, az))
    pickle.dump(out, open(cp, "wb"))
    return out


def _klucz_gsv(kl):
    sy, prn, pas = kl.split()
    p = int(prn)
    if sy == "GLO":
        p += 64
    elif sy == "QZSS":
        p += 192
    return f"{sy} {p} {pas}"


def lc29h_drogi(ses):
    cp = os.path.join(CACHE, f"lc_msm_{ses}.pkl")
    if os.path.exists(cp):
        return pd.read_pickle(cp)
    import msm7v2 as msm7
    msm = msm7.dekoduj(os.path.join(kat(ses), "raw.bin"), _dzien(ses))
    D = pd.DataFrame({_klucz_gsv(k): v.droga_m for k, v in msm.items()}).sort_index()
    pd.to_pickle(D, cp)
    return D


def pixel_logi(ses):
    return sorted(p for p in glob.glob(os.path.join(kat(ses), "pixel", "gnss_log_*.txt")) if "rnx" not in p)


def pixel(ses):
    cp = os.path.join(CACHE, f"px_{ses}.pkl")
    if os.path.exists(cp):
        return pickle.load(open(cp, "rb"))
    CN, ADR, AZ, EL = [], [], [], []
    for plik in pixel_logi(ses):
        kr = ks = None; raw = []
        az, el = defaultdict(dict), defaultdict(dict); t_last = None
        with open(plik, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("# Raw,"):
                    kr = line[2:].strip().split(","); i_t = kr.index("utcTimeMillis"); continue
                if line.startswith("# Status,"):
                    ks = line[2:].strip().split(",")
                    i_c, i_s, i_f = ks.index("ConstellationType"), ks.index("Svid"), ks.index("CarrierFrequencyHz")
                    i_a, i_e = ks.index("AzimuthDegrees"), ks.index("ElevationDegrees")
                    i_u = ks.index("UnixTimeMillis") if "UnixTimeMillis" in ks else None
                    continue
                if line.startswith("Raw,") and kr:
                    raw.append(line)
                    f = line.split(",", i_t + 2)
                    try:
                        t_last = int(round(float(f[i_t]) / 1000.0))
                    except ValueError:
                        pass
                elif line.startswith("Status,") and ks:
                    f = line.strip().split(",")
                    try:
                        t = int(round(float(f[i_u]) / 1000.0)) if (i_u is not None and f[i_u]) else t_last
                        if t is None:
                            continue
                        sy = PX_SYS.get(int(f[i_c]), "?"); band = "L5" if float(f[i_f]) < 1.3e9 else "L1"
                        k = f"{sy} {int(f[i_s])} {band}"
                        az[k][t] = float(f[i_a]); el[k][t] = float(f[i_e])
                    except (ValueError, IndexError):
                        continue
        df = pd.read_csv(io.StringIO("".join(raw)), header=None, names=kr, low_memory=False)
        df["t"] = np.round(df.utcTimeMillis / 1000.0).astype(int)
        band = np.where(df.CarrierFrequencyHz < 1.3e9, "L5", "L1")
        df["k"] = df.ConstellationType.map(PX_SYS).fillna("?") + " " + df.Svid.astype(str) + " " + band
        c = df[df.Cn0DbHz > 0]
        CN.append(c.pivot_table(index="t", columns="k", values="Cn0DbHz", aggfunc="mean"))
        st = df.AccumulatedDeltaRangeState.fillna(0).astype(int)
        r = df[((st & 1) > 0) & ((st & 6) == 0) & (df.AccumulatedDeltaRangeMeters != 0)]
        ADR.append(r.pivot_table(index="t", columns="k", values="AccumulatedDeltaRangeMeters", aggfunc="first"))
        AZ.append(pd.DataFrame(az).sort_index()); EL.append(pd.DataFrame(el).sort_index())

    def skl(L):
        x = pd.concat(L).sort_index()
        return x[~x.index.duplicated()]
    out = (skl(CN), skl(EL), skl(AZ), skl(ADR))
    pickle.dump(out, open(cp, "wb"))
    return out


def _odcinki(x, prog_min):
    ok = ~np.isnan(x)
    v = np.full(len(x), np.nan)
    v[1:] = np.where(ok[1:] & ok[:-1], x[1:] - x[:-1], np.nan)
    acc = np.full(len(x), np.nan)
    acc[1:] = v[1:] - v[:-1]
    ar = acc - pd.Series(acc).rolling(11, center=True, min_periods=11).median().to_numpy()
    mad = 1.4826 * np.nanmedian(np.abs(ar - np.nanmedian(ar))) if np.isfinite(ar).any() else 0
    prog = max(prog_min, 10 * mad if np.isfinite(mad) else 0)
    duze = np.abs(np.nan_to_num(ar)) > prog
    skok = duze & ~np.r_[False, duze[:-1]]
    out, i0 = [], None
    for i in range(len(x)):
        if not ok[i]:
            if i0 is not None:
                out.append((i0, i))
            i0 = None
            continue
        if i0 is None:
            i0 = i
        elif skok[i]:
            out.append((i0, i)); i0 = i
    if i0 is not None:
        out.append((i0, len(x)))
    return [(a, b) for a, b in out if b - a >= MIN_ODC]


def _wielomian(y, okno, stopien):
    L = len(y)
    t = np.arange(L, dtype=float)
    if L <= okno:
        st = max(1, min(stopien, int(round(L * stopien / okno))))
        p = np.polynomial.Polynomial.fit(t, y, st)
        return y - p(t)
    starty = list(range(0, L - okno + 1, max(1, okno // 2)))
    if starty[-1] != L - okno:
        starty.append(L - okno)
    res = np.full(L, np.nan); best = np.full(L, np.inf)
    for s0 in starty:
        tt = t[s0:s0 + okno]
        p = np.polynomial.Polynomial.fit(tt, y[s0:s0 + okno], stopien)
        r = y[s0:s0 + okno] - p(tt)
        d = np.abs(tt - (s0 + (okno - 1) / 2))
        m = d < best[s0:s0 + okno]
        res[s0:s0 + okno][m] = r[m]; best[s0:s0 + okno][m] = d[m]
    return res


def finesat(x, okno=120, stopien=10, prog_slip=0.03):
    out = np.full(len(x), np.nan)
    for a, b in _odcinki(x, prog_slip):
        out[a:b] = _wielomian(x[a:b], okno, stopien) * 1000.0
    if np.isfinite(out).any():
        med = np.nanmedian(out); mad = 1.4826 * np.nanmedian(np.abs(out - med))
        if np.isfinite(mad) and mad > 0:
            out[np.abs(out - med) > 6 * mad] = np.nan
    return out


def faza_przetworz(D, el):
    idx = D.index
    drogi = {k: D[k].to_numpy(float) for k in D.columns if np.isfinite(D[k].to_numpy(float)).sum() >= MIN_ODC}
    pokr = {k: np.isfinite(x).mean() for k, x in drogi.items()}
    kand = [(np.nanmedian(el[k].to_numpy(float)) if k in el else np.nan, k) for k in drogi
            if pokr[k] >= 0.95 and not k.startswith("SBAS")]
    kand = [c for c in kand if np.isfinite(c[0])]
    if not kand:
        return pd.DataFrame(index=idx), None
    ref = max(kand)[1]
    res = {}
    for k, x in drogi.items():
        if k == ref:
            continue
        res[k] = finesat(x - drogi[ref])
    R = pd.DataFrame(res, index=idx)
    n_ok = R.notna().sum(axis=1)
    cm = R.median(axis=1).where(n_ok >= 4)
    R = R.sub(cm, axis=0)
    R[ref] = -cm
    out = {k: 2 * np.pi * (R[k].to_numpy() / 1000.0) / LAMBDA.get(k.split()[-1], LAMBDA["L1"]) for k in R.columns}
    return pd.DataFrame(out, index=idx), ref


def urzadzenie(ses, dev, z_faza=False):
    cp = os.path.join(CACHE, f"dev_{ses}_{dev}_{int(z_faza)}.pkl")
    if os.path.exists(cp):
        return pickle.load(open(cp, "rb"))
    if dev == "LC29H":
        cn, el, az = lc29h_gsv(ses)
    else:
        cn, el, az, adr = pixel(ses)
    idx = np.arange(int(cn.index.min()), int(cn.index.max()) + 1)
    cols = list(cn.columns)
    out = dict(idx=idx, cn=cn.reindex(index=idx),
               el=el.reindex(index=idx).ffill(limit=30).bfill(limit=30).reindex(columns=cols),
               az=az.reindex(index=idx).ffill(limit=30).bfill(limit=30).reindex(columns=cols))
    if z_faza:
        D = lc29h_drogi(ses) if dev == "LC29H" else adr
        D = D.reindex(index=idx)
        F, ref = faza_przetworz(D, out["el"])
        out["faza"] = F.reindex(columns=cols)
        out["ref_fazy"] = ref
    pickle.dump(out, open(cp, "wb"))
    return out


def os_osoby(ses):
    return SES[ses]["os"]
