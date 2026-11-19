import os, io, pickle, datetime as dt
from collections import defaultdict
import numpy as np, pandas as pd
import paths

U = os.environ.get("INZ_1710", os.path.join(paths.inz_root(), "dane", "1710"))
if not os.path.isdir(U) and os.path.isdir("/mnt/user-data/uploads/inzynierka/dane/1710"):
    U = "/mnt/user-data/uploads/inzynierka/dane/1710"
M = U + "/malina"
SES = {
    "a":  ("20261017_150004_sw-a",  U + "/a/gnss_log_2026_10_17_17_00_10.txt"),
    "b":  ("20261017_161840_sw-b",  U + "/b/gnss_log_2026_10_17_18_18_46.txt"),
    "g1": ("20261017_171207_sw-g1", U + "/g1/gnss_log_2026_10_17_19_12_11.txt"),
    "g2": ("20261017_175319_sw-g2", U + "/g2/gnss_log_2026_10_17_19_53_23.txt"),
    "g3": ("20261017_184833_sw-g3", U + "/g3/gnss_log_2026_10_17_20_48_41.txt"),
    "g4": ("20261017_192630_sw-g4", U + "/g4/gnss_log_2026_10_17_21_26_37.txt"),
    "d2": ("20261017_203214_sw-d2", U + "/d/gnss_log_2026_10_17_22_32_19.txt"),
}
_K = paths.klucz_wspolny('analiza_1710', ('analiza_1710', 'gpsense_gesty', 'gesty_nowy_dzien'))
CACHE = paths.cache(_K)
os.makedirs(CACHE, exist_ok=True)
LC_SYS = {"GP": "GPS", "GL": "GLO", "GA": "GAL", "GB": "BDS", "GQ": "QZSS"}
PX_SYS = {1: "GPS", 2: "SBAS", 3: "GLO", 4: "QZSS", 5: "BDS", 6: "GAL", 7: "NavIC"}
LC_PASMO = {("GPS", "1"): "L1", ("GPS", "8"): "L5", ("GAL", "7"): "L1", ("GAL", "1"): "L5",
            ("BDS", "1"): "L1", ("BDS", "5"): "L5", ("GLO", "1"): "L1", ("QZSS", "1"): "L1",
            ("QZSS", "8"): "L5"}


def ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f").replace(
        tzinfo=dt.timezone.utc).timestamp()


def zdarzenia(sesja):
    d = pd.read_csv(os.path.join(M, SES[sesja][0], "zdarzenia.csv"))
    d["t0"] = d.start_utc.map(ts); d["t1"] = d.koniec_utc.map(ts)
    return d


def fazy(sesja):
    p = os.path.join(M, SES[sesja][0], "fazy.csv")
    if not os.path.exists(p):
        return None
    d = pd.read_csv(p)
    d["t"] = d.t_utc.map(ts)
    return d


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


def lc29h(sesja):
    cp = os.path.join(CACHE, f"lc_{sesja}.pkl")
    if os.path.exists(cp):
        return pickle.load(open(cp, "rb"))
    path = os.path.join(M, SES[sesja][0], "raw.bin")
    z = zdarzenia(sesja)
    d0 = dt.datetime.fromtimestamp(z.t0.iloc[0], dt.timezone.utc)
    dzien = dt.datetime(d0.year, d0.month, d0.day, tzinfo=dt.timezone.utc).timestamp()
    t = None
    cn, el, az = defaultdict(dict), defaultdict(dict), defaultdict(dict)
    for line in open(path, "rb").read().split(b"\r\n"):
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
        if sy == "GPS" and False:
            pass
        for i in range(0, len(dane) - 3, 4):
            prn, e, a, c = dane[i:i + 4]
            if not prn:
                continue
            sys2 = sy
            if sy == "GPS" and int(prn) > 32:
                sys2 = "SBAS"
            pas = LC_PASMO.get((sy, sig), "sig" + sig)
            k = f"{sys2} {int(prn)} {pas}"
            try:
                if e: el[k][t] = float(e)
                if a: az[k][t] = float(a)
                if c and float(c) > 0: cn[k][t] = float(c)
            except ValueError:
                pass
    out = tuple(pd.DataFrame(x).sort_index() for x in (cn, el, az))
    pickle.dump(out, open(cp, "wb"))
    return out


def pixel(sesja):
    cp = os.path.join(CACHE, f"px_{sesja}.pkl")
    if os.path.exists(cp):
        return pickle.load(open(cp, "rb"))
    path = SES[sesja][1]
    kol = None; rows = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("# Raw,"):
                kol = line[2:].strip().split(","); continue
            if line.startswith("Raw,"):
                rows.append(line)
    df = pd.read_csv(io.StringIO("".join(rows)), header=None, names=kol, low_memory=False)
    df = df[["utcTimeMillis", "TimeNanos", "Svid", "Cn0DbHz", "CarrierFrequencyHz",
             "ConstellationType", "AccumulatedDeltaRangeState", "AccumulatedDeltaRangeMeters"]]
    df["t"] = np.round(df.utcTimeMillis / 1000.0).astype(int)
    band = np.where(df.CarrierFrequencyHz < 1.3e9, "L5", "L1")
    sysn = df.ConstellationType.map(PX_SYS).fillna("?")
    df["k"] = sysn + " " + df.Svid.astype(str) + " " + band
    st = df.AccumulatedDeltaRangeState.fillna(0).astype(int)
    df["adr_ok"] = (((st & 1) == 1) & ((st & 2) == 0) & ((st & 4) == 0)).astype(int)
    df = df[df.Cn0DbHz > 0]
    cn = df.pivot_table(index="t", columns="k", values="Cn0DbHz", aggfunc="mean")
    adr = df.pivot_table(index="t", columns="k", values="adr_ok", aggfunc="max")
    out = (cn, adr, df)
    pickle.dump(out, open(cp, "wb"))
    return out


def reindex(df, t0, t1):
    return df.reindex(np.arange(int(np.floor(t0)), int(np.ceil(t1)) + 1))
