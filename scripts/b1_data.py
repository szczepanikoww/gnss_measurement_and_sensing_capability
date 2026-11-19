import os, sys, re, io, glob, pickle, datetime as dt
from collections import defaultdict, Counter
import numpy as np, pandas as pd

import paths
_K = "diagnoza_gesty/b1"
TU = paths.wyniki(_K)
import msm7
DANE = paths.dane_lokalne("gesty_nowy_dzien")
ORYG = os.path.join(paths.inz_root(), "dane")
CACHE = paths.cache(_K); os.makedirs(CACHE, exist_ok=True)
L = 6
LC_SYS = {"GP": "GPS", "GL": "GLO", "GA": "GAL", "GB": "BDS", "GQ": "QZSS"}
PX_SYS = {1: "GPS", 2: "SBAS", 3: "GLO", 4: "QZSS", 5: "BDS", 6: "GAL", 7: "NavIC"}
LC_PASMO = {("GPS", "1"): "L1", ("GPS", "8"): "L5", ("GAL", "7"): "L1", ("GAL", "1"): "L5",
            ("BDS", "1"): "L1", ("BDS", "5"): "L5", ("GLO", "1"): "L1", ("QZSS", "1"): "L1", ("QZSS", "8"): "L5"}
NMEA = re.compile(rb"\$(G[A-Z])([A-Z]{3}),([^\r\n$*]*)\*([0-9A-Fa-f]{2})")


def ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=dt.timezone.utc).timestamp()


def ts_s(s):
    return dt.datetime.strptime(s.strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()


def klucz_gsv(kl):
    sy, prn, pas = kl.split(); p = int(prn)
    if sy == "GLO": p += 64
    elif sy == "QZSS": p += 192
    return f"{sy} {p} {pas}"


def rtcm_ramki(data):
    i, n = 0, len(data)
    while True:
        i = data.find(b"\xd3", i)
        if i < 0 or i + 6 > n:
            return
        Ln = ((data[i + 1] & 3) << 8) | data[i + 2]
        if (data[i + 1] & 0xFC) or i + 3 + Ln + 3 > n:
            i += 1; continue
        if msm7.crc24q(data[i:i + 3 + Ln]) != int.from_bytes(data[i + 3 + Ln:i + 6 + Ln], "big"):
            i += 1; continue
        yield i, data[i + 3:i + 3 + Ln]
        i += 6 + Ln


def czytaj_lc(kat, dzien):
    data = open(os.path.join(kat, "raw.bin"), "rb").read()
    gga, tok = [], []
    cn = defaultdict(dict); t = None; ulamki = Counter()
    for m in NMEA.finditer(data):
        body = m.group(0)[1:m.group(0).index(b"*")]
        c = 0
        for ch in body: c ^= ch
        if c != int(m.group(4), 16):
            continue
        tk, typ = m.group(1).decode(), m.group(2).decode()
        f = m.group(3).decode("ascii", "replace").split(",")
        if typ == "GGA":
            h = f[0]
            if len(h) >= 6:
                t = dzien + int(h[:2]) * 3600 + int(h[2:4]) * 60 + float(h[4:])
                gga.append((t, m.start())); tok.append((m.start(), f"GGA@{h}"))
            continue
        tok.append((m.start(), typ))
        if typ != "GSV" or t is None:
            continue
        sy = LC_SYS.get(tk, tk); d = f[3:]; sig = "?"
        if len(d) % 4 == 1:
            sig = d[-1]; d = d[:-1]
        for i in range(0, len(d) - 3, 4):
            prn, e, a, cc = d[i:i + 4]
            if not prn or not cc:
                continue
            try:
                v = float(cc)
            except ValueError:
                continue
            if v <= 0:
                continue
            ulamki[cc.partition(".")[2] or "0"] += 1
            s2 = "SBAS" if (sy == "GPS" and int(prn) > 32) else sy
            cn[f"{s2} {int(prn)} {LC_PASMO.get((sy, sig), 'sig' + sig)}"][int(round(t))] = v

    gt = np.array([g[0] for g in gga]); go = np.array([g[1] for g in gga])
    rozn = Counter()
    for off, pl in rtcm_ramki(data):
        b = msm7.Bity(pl); typ = b.u(12)
        if typ in msm7.MSM7:
            tok.append((off, f"RTCM{typ}"))
        if typ != 1077:
            continue
        b.u(12); tow = b.u(30) / 1000.0
        sod = (tow - 18) % 86400.0
        j = np.searchsorted(go, off) - 1
        if j >= 0:
            rozn[int(round(sod - (gt[j] - dzien)))] += 1
    tok.sort()
    return dict(gga=gt, cn_gsv=pd.DataFrame(cn).sort_index(), ulamki_gsv=ulamki, msm_minus_gga=rozn,
                tokeny=[x[1] for x in tok[len(tok) // 2:len(tok) // 2 + 90]])


def czytaj_px(path):
    kr = None; rows = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("# Raw,"):
                kr = line[2:].strip().split(",")
            elif line.startswith("Raw,"):
                rows.append(line)
    df = pd.read_csv(io.StringIO("".join(rows)), header=None, names=kr, low_memory=False)
    df["t"] = np.round(df.utcTimeMillis / 1000.0).astype("int64")
    band = np.where(df.CarrierFrequencyHz < 1.3e9, "L5", "L1")
    df["k"] = df.ConstellationType.map(PX_SYS).fillna("?") + " " + df.Svid.astype(str) + " " + band

    bias = df.BiasNanos.fillna(0) if "BiasNanos" in df else 0
    gps_s = (df.TimeNanos - (df.FullBiasNanos + bias)) / 1e9
    unix_gnss = gps_s + 315964800 - 18
    r = (df.utcTimeMillis / 1000.0 - unix_gnss).dropna()
    df = df[df.Cn0DbHz > 0]
    cn = df.pivot_table(index="t", columns="k", values="Cn0DbHz", aggfunc="mean")
    fr = np.round((df.Cn0DbHz * 100) % 100).astype(int) % 100
    return dict(cn=cn, ulamki=Counter(fr.tolist()), utc_minus_gnss=(float(r.median()), float(r.min()), float(r.max())),
                kolumny=kr)


def okna(mat, fazy, zd):
    i0 = int(mat.index.min()) - 30; i1 = int(mat.index.max()) + 30
    A = mat.reindex(np.arange(i0, i1 + 1)).to_numpy(float)

    def wytnij(t):
        i = int(np.floor(t)) - i0
        if i - 1 < 0 or i + L + 1 > len(A):
            return np.full((L, A.shape[1]), np.nan)
        return A[i + 1:i + 1 + L] - np.nanmean(A[i - 1:i + 1], 0) if np.isfinite(A[i - 1:i + 1]).any() else np.full((L, A.shape[1]), np.nan)
    f = fazy[fazy.etap.str.startswith("r")]
    X = np.stack([wytnij(t) for t in f.t])
    out = []
    for r in zd[zd.stan.isin(["STOJ_G", "PUSTKA"])].itertuples():
        for t in np.arange(r.t0 + 8, r.t1 - L - 2, 3):
            out.append(wytnij(t))
    return X, np.stack(out)


def sesja(dz, kat):
    naz = os.path.basename(kat); s = naz.rsplit("-", 1)[1]
    zd = pd.read_csv(os.path.join(kat, "zdarzenia.csv")); zd["t0"] = zd.start_utc.map(ts); zd["t1"] = zd.koniec_utc.map(ts)
    fz = pd.read_csv(os.path.join(kat, "fazy.csv")); fz["t"] = fz.t_utc.map(ts)
    d0 = dt.datetime.fromtimestamp(zd.t0.iloc[0], dt.timezone.utc)
    dzien = dt.datetime(d0.year, d0.month, d0.day, tzinfo=dt.timezone.utc).timestamp()
    out = dict(dzien=dz, sesja=s, katalog=naz)

    sl = os.path.join(kat, "session.log")
    if not os.path.exists(sl):
        sl = os.path.join(ORYG, dz[:4], "malina", naz, "session.log")
    log = {}
    if os.path.exists(sl):
        for ln in open(sl, encoding="utf-8", errors="replace"):
            for k in ("start UTC", "koniec UTC", "trwanie", "zdan GGA"):
                if ln.startswith(k):
                    log[k] = ln.split(":", 1)[1].strip()
    out["log"] = log
    out["stempel"] = dt.datetime.strptime(naz[:15], "%Y%m%d_%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp()
    out["pilot_start"] = float(zd.t0.iloc[0]); out["pilot_koniec"] = float(zd.t1.iloc[-1])
    lc = czytaj_lc(kat, dzien); out.update(lc)

    msm = msm7.dekoduj(os.path.join(kat, "raw.bin"), d0)
    cm = pd.DataFrame({klucz_gsv(k): v.cn0 for k, v in msm.items()}).sort_index()
    out["cn_msm"] = cm
    v = cm.to_numpy(float); v = v[np.isfinite(v)]
    out["ulamki_msm"] = Counter(np.round((v * 16) % 16).astype(int).tolist())

    px = [p for p in sorted(glob.glob(os.path.join(DANE, dz, s, "gnss_log_*.txt"))) if "rnx" not in p]
    if px:
        p = czytaj_px(px[-1]); out["px"] = p; out["px_plik"] = os.path.basename(px[-1])

    for dev, mat in (("LC29H", lc["cn_gsv"]), ("LC29H_msm", cm), ("Pixel", out["px"]["cn"] if px else None)):
        if mat is None or mat.empty:
            continue
        X, Xs = okna(mat, fz, zd)
        out[f"X_{dev}"] = X.astype("float32"); out[f"Xs_{dev}"] = Xs.astype("float32"); out[f"syg_{dev}"] = list(mat.columns)
    out["fazy_t"] = fz[fz.etap.str.startswith("r")].t.to_numpy(); out["fazy_kl"] = fz[fz.etap.str.startswith("r")].faza.to_numpy()
    return out


if __name__ == "__main__":
    for dz in sys.argv[1:]:
        for kat in sorted(glob.glob(os.path.join(DANE, dz, "malina", "*-g[1-4]"))):
            cp = os.path.join(CACHE, f"{dz}_{os.path.basename(kat).rsplit('-', 1)[1]}.pkl")
            if os.path.exists(cp):
                print("jest:", cp); continue
            o = sesja(dz, kat)
            pickle.dump(o, open(cp, "wb"))
            print(dz, o["sesja"], "GGA", len(o["gga"]), "GSV syg", o["cn_gsv"].shape, "MSM syg", o["cn_msm"].shape,
                  "Pixel", o.get("px", {}).get("cn", pd.DataFrame()).shape, flush=True)
