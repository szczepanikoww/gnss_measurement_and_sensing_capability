import os, io, pickle, datetime as dt
from collections import defaultdict
import numpy as np, pandas as pd
import paths

ROOT = paths.inz_root()
_M17, _M24 = ROOT + "/dane/1710/malina/", ROOT + "/dane/2410/malina/"
SES = {
    "1710_g1": dict(malina=_M17 + "20261017_171207_sw-g1", pixel=ROOT + "/dane/1710/g1/gnss_log_2026_10_17_19_12_11.txt"),
    "1710_g2": dict(malina=_M17 + "20261017_175319_sw-g2", pixel=ROOT + "/dane/1710/g2/gnss_log_2026_10_17_19_53_23.txt"),
    "1710_g3": dict(malina=_M17 + "20261017_184833_sw-g3", pixel=ROOT + "/dane/1710/g3/gnss_log_2026_10_17_20_48_41.txt"),
    "1710_g4": dict(malina=_M17 + "20261017_192630_sw-g4", pixel=ROOT + "/dane/1710/g4/gnss_log_2026_10_17_21_26_37.txt"),
    "2410_g1": dict(malina=_M24 + "20261024_140144_og-g1", pixel=ROOT + "/dane/2410/g1/gnss_log_2026_10_24_16_01_47.txt"),
    "2410_g2": dict(malina=_M24 + "20261024_145044_og-g2", pixel=ROOT + "/dane/2410/g2/gnss_log_2026_10_24_16_50_51.txt"),
    "2410_g3": dict(malina=_M24 + "20261024_134021_og-g3", pixel=ROOT + "/dane/2410/g3/gnss_log_2026_10_24_15_40_25.txt"),
    "2410_g4": dict(malina=_M24 + "20261024_142710_og-g4", pixel=ROOT + "/dane/2410/g4/gnss_log_2026_10_24_16_27_15.txt"),
}
OPIS_DNIA = {"1710": "pokój 17.10 (bloki)", "2410": "ogród 24.10 (losowo)"}
_K = 'gesty_podnosne'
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
    d = pd.read_csv(os.path.join(SES[sesja]["malina"], "zdarzenia.csv"))
    d["t0"] = d.start_utc.map(ts); d["t1"] = d.koniec_utc.map(ts)
    return d


def fazy(sesja):
    d = pd.read_csv(os.path.join(SES[sesja]["malina"], "fazy.csv"))
    d["t"] = d.t_utc.map(ts)
    d = d[d.etap.str.startswith("r")].copy()
    d["runda"] = d.etap.str[:2]
    return d.reset_index(drop=True)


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
    z = zdarzenia(sesja)
    d0 = dt.datetime.fromtimestamp(z.t0.iloc[0], dt.timezone.utc)
    dzien = dt.datetime(d0.year, d0.month, d0.day, tzinfo=dt.timezone.utc).timestamp()
    t = None
    cn, el, az = defaultdict(dict), defaultdict(dict), defaultdict(dict)
    for line in open(os.path.join(SES[sesja]["malina"], "raw.bin"), "rb").read().split(b"\r\n"):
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
            sys2 = "SBAS" if (sy == "GPS" and int(prn) > 32) else sy
            k = f"{sys2} {int(prn)} {LC_PASMO.get((sy, sig), 'sig' + sig)}"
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
    kr = ks = None; raw, st = [], []
    with open(SES[sesja]["pixel"], encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("# Raw,"):
                kr = line[2:].strip().split(","); continue
            if line.startswith("# Status,"):
                ks = line[2:].strip().split(","); continue
            if line.startswith("Raw,"):
                raw.append(line)
            elif line.startswith("Status,"):
                st.append(line)
    df = pd.read_csv(io.StringIO("".join(raw)), header=None, names=kr, low_memory=False)
    df = df[["utcTimeMillis", "Svid", "Cn0DbHz", "CarrierFrequencyHz", "ConstellationType"]]
    df["t"] = np.round(df.utcTimeMillis / 1000.0).astype(int)
    band = np.where(df.CarrierFrequencyHz < 1.3e9, "L5", "L1")
    df["k"] = df.ConstellationType.map(PX_SYS).fillna("?") + " " + df.Svid.astype(str) + " " + band
    df = df[df.Cn0DbHz > 0]
    cn = df.pivot_table(index="t", columns="k", values="Cn0DbHz", aggfunc="mean")
    s = pd.read_csv(io.StringIO("".join(st)), header=None, names=ks, low_memory=False)
    s["sat"] = s.ConstellationType.map(PX_SYS).fillna("?") + " " + s.Svid.astype(str)
    geo = s.groupby("sat")[["ElevationDegrees", "AzimuthDegrees"]].median()
    geo.columns = ["el", "az"]
    out = (cn, geo)
    pickle.dump(out, open(cp, "wb"))
    return out


def urzadzenie(sesja, dev):
    if dev == "LC29H":
        cn, el, az = lc29h(sesja)
        sat = lambda k: k.rsplit(" ", 1)[0]
        e = el.median().groupby(sat).median(); a = az.median().groupby(sat).median()
        return cn, pd.DataFrame({"el": e, "az": a})
    return pixel(sesja)
