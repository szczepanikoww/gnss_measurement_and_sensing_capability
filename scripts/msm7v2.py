import datetime as dt
from collections import defaultdict
import numpy as np, pandas as pd

C = 299792458.0
MSM7 = {1077: "GPS", 1087: "GLO", 1097: "GAL", 1117: "QZSS", 1127: "BDS"}
GPS_UTC = 18
L1_ID = {"GPS": {2, 3, 4, 30, 31, 32}, "GAL": {2, 3, 4, 5, 6}, "BDS": {2, 3, 4, 30, 31, 32},
         "QZSS": {2, 30, 31, 32}, "GLO": {2, 3}}
L5_ID = {"GPS": {22, 23, 24}, "GAL": {22, 23, 24}, "BDS": {22, 23, 24}, "QZSS": {22, 23, 24}, "GLO": set()}


class Bity:
    def __init__(self, b):
        self.v = int.from_bytes(b, "big"); self.n = len(b) * 8; self.p = 0

    def u(self, k):
        x = (self.v >> (self.n - self.p - k)) & ((1 << k) - 1); self.p += k; return x

    def s(self, k):
        x = self.u(k)
        return x - (1 << k) if x >> (k - 1) else x


def crc24q(b):
    crc = 0
    for x in b:
        crc ^= x << 16
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000:
                crc ^= 0x1864CFB
    return crc & 0xFFFFFF


def ramki(data):
    i, n = 0, len(data)
    while True:
        i = data.find(b"\xd3", i)
        if i < 0 or i + 6 > n:
            return
        L = ((data[i + 1] & 3) << 8) | data[i + 2]
        if (data[i + 1] & 0xFC) or i + 3 + L + 3 > n:
            i += 1; continue
        fr = data[i:i + 3 + L]
        if crc24q(fr) != int.from_bytes(data[i + 3 + L:i + 6 + L], "big"):
            i += 1; continue
        yield data[i + 3:i + 3 + L]
        i += 6 + L


def dekoduj(path, dzien_utc):
    d0 = dt.datetime(dzien_utc.year, dzien_utc.month, dzien_utc.day, tzinfo=dt.timezone.utc)
    tyg = d0 - dt.timedelta(days=(d0.weekday() + 1) % 7)
    t_tyg = tyg.timestamp()
    out = defaultdict(dict)
    data = open(path, "rb").read()
    for pl in ramki(data):
        b = Bity(pl)
        typ = b.u(12)
        if typ not in MSM7:
            continue
        sy = MSM7[typ]
        b.u(12)
        if sy == "GLO":
            dow = b.u(3); tod = b.u(27) / 1000.0
            t_utc = t_tyg + dow * 86400 + tod - 3 * 3600
        else:
            tow = b.u(30) / 1000.0
            if sy == "BDS":
                tow += 14
            t_utc = t_tyg + tow - GPS_UTC
        b.u(1); b.u(3); b.u(7); b.u(2); b.u(2); b.u(1); b.u(3)
        satm = b.u(64); sigm = b.u(32)
        sats = [k + 1 for k in range(64) if satm >> (63 - k) & 1]
        sigs = [k + 1 for k in range(32) if sigm >> (31 - k) & 1]
        ns, ng = len(sats), len(sigs)
        if ns * ng > 64:
            continue
        cell = [b.u(1) for _ in range(ns * ng)]
        rr = [b.u(8) for _ in range(ns)]
        b.u(4 * ns)
        rm = [b.u(10) for _ in range(ns)]
        b.u(14 * ns)
        nc = sum(cell)
        fpr = [b.s(20) for _ in range(nc)]
        fph = [b.s(24) for _ in range(nc)]
        lck = [b.u(10) for _ in range(nc)]
        hc = [b.u(1) for _ in range(nc)]
        cnr = [b.u(10) for _ in range(nc)]
        tk = int(round(t_utc))
        j = 0
        for si, sv in enumerate(sats):
            for gi, sg in enumerate(sigs):
                if not cell[si * ng + gi]:
                    continue
                k = j; j += 1
                if rr[si] == 255:
                    continue
                pas = "L1" if sg in L1_ID[sy] else ("L5" if sg in L5_ID[sy] else f"S{sg}")
                kl = f"{sy} {sv} {pas}"
                rough = rr[si] + rm[si] / 1024.0
                ph = np.nan if fph[k] == -(1 << 23) else C / 1000.0 * (rough + fph[k] * 2.0 ** -31)
                pr = np.nan if fpr[k] == -(1 << 19) else C / 1000.0 * (rough + fpr[k] * 2.0 ** -29)
                out[kl][tk] = (ph, pr, cnr[k] / 16.0 if cnr[k] else np.nan, lck[k], hc[k])
    res = {}
    for kl, v in out.items():
        df = pd.DataFrame.from_dict(v, orient="index", columns=["droga_m", "kod_m", "cn0", "lock", "half"]).sort_index()
        res[kl] = df
    return res
