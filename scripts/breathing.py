import argparse
import csv
import warnings
import datetime as dt
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.stats import binom, norm
import matplotlib
import paths
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from event_analysis import czytaj_zdarzenia, czytaj_lc29h, num, PX_SYS

C = 299792458.0
GPS_UTC = 18
ADR_VALID, ADR_RESET, ADR_SLIP = 1, 2, 4
RNX_SYS = {"G": "GPS", "R": "GLO", "E": "GAL", "C": "BDS", "J": "QZSS", "S": "SBAS"}
FREQ = {("G", "1"): 1575.42e6, ("G", "2"): 1227.60e6, ("G", "5"): 1176.45e6,
        ("E", "1"): 1575.42e6, ("E", "5"): 1176.45e6, ("E", "7"): 1207.14e6,
        ("E", "8"): 1191.795e6, ("C", "1"): 1575.42e6, ("C", "2"): 1561.098e6,
        ("C", "5"): 1176.45e6, ("C", "6"): 1268.52e6, ("C", "7"): 1207.14e6,
        ("J", "1"): 1575.42e6, ("J", "5"): 1176.45e6,
        ("R", "1"): 1602.0e6, ("R", "2"): 1246.0e6}
FAZY_ODDECH = ("WDECH", "WYDECH")
OKNO_TRENDU = 31
PASMO = (0.05, 0.45)
KOLOR_URZ = {"LC29H": "#1f3b73", "Pixel": "#7b2d26"}


def ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f").replace(
        tzinfo=dt.timezone.utc).timestamp()


def czytaj_fazy(path, etap=None):
    if not os.path.exists(path):
        return []
    out, etapy = [], set()
    with open(path) as fh:
        for r in csv.DictReader(fh):
            if r["faza"] not in FAZY_ODDECH:
                continue
            etapy.add(r["etap"])
            if etap is None or r["etap"] == etap:
                out.append((ts(r["t_utc"]), r["faza"]))
    if etap is None and len(etapy) > 1:
        sys.exit("fazy.csv has several breathing stages: {} - choose --etap".format(
            ", ".join(sorted(etapy))))
    if etap is not None and not out:
        sys.exit("Stage {} not found in fazy.csv; available: {}".format(etap, ", ".join(sorted(etapy))))
    return sorted(out)


def do_sekund(lista):
    d = {}
    for t, x in lista:
        k = int(round(t))
        if k not in d:
            d[k] = (t, x)
    return d


def czytaj_pixel(path):
    kol = None
    cn0, adr = defaultdict(list), defaultdict(list)
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("# Raw,"):
                kol = line[2:].strip().split(",")
                continue
            if kol is None or not line.startswith("Raw,"):
                continue
            f = dict(zip(kol, line.strip().split(",")))
            t = num(f.get("utcTimeMillis"))
            fr = num(f.get("CarrierFrequencyHz"))
            if t is None:
                continue
            t /= 1000.0
            k = (PX_SYS.get(f.get("ConstellationType"), f.get("ConstellationType")),
                 f.get("Svid"), "{:.0f}MHz".format(fr / 1e6) if fr else "?")
            c = num(f.get("Cn0DbHz"))
            if c is not None and c > 0:
                cn0[k].append((t, c))
            a = num(f.get("AccumulatedDeltaRangeMeters"))
            st = num(f.get("AccumulatedDeltaRangeState"))
            tn = num(f.get("TimeNanos"))
            if tn is not None:
                tn = (tn + (num(f.get("TimeOffsetNanos")) or 0.0)) / 1e9
            if a is not None and st is not None:
                adr[k].append((t, tn, a, int(st)))
    if kol is None:
        print("WARNING: no '# Raw,' header in {}".format(path))
    return cn0, adr


def czytaj_rinex(path):
    lines = open(path, errors="replace").read().splitlines()
    typy, i, ver = {}, 0, None
    cur = None
    while i < len(lines):
        ln = lines[i]
        lab = ln[60:].strip()
        if lab == "RINEX VERSION / TYPE":
            ver = float(ln[:9])
        elif lab == "SYS / # / OBS TYPES":
            if ln[0] != " ":
                cur = ln[0]
                typy[cur] = []
            typy[cur] += ln[7:60].split()
        elif lab == "END OF HEADER":
            i += 1
            break
        i += 1
    if ver is None or ver < 3:
        sys.exit("RINEX {}: only RINEX 3 is supported (convbin -v 3.04)".format(ver))
    out = defaultdict(list)
    while i < len(lines):
        ln = lines[i]
        if not ln.startswith(">"):
            i += 1
            continue
        flag, n = int(ln[31]), int(ln[32:35])
        if flag > 1:
            i += n + 1
            continue
        t = dt.datetime(int(ln[2:6]), int(ln[7:9]), int(ln[10:12]), int(ln[13:15]),
                        int(ln[16:18]), tzinfo=dt.timezone.utc).timestamp() \
            + float(ln[18:29]) - GPS_UTC
        for sl in lines[i + 1:i + 1 + n]:
            s = sl[0]
            if s not in typy:
                continue
            prn = str(int(sl[1:3]))
            for k, ot in enumerate(typy[s]):
                if ot[0] != "L":
                    continue
                pole = sl[3 + 16 * k:3 + 16 * k + 14]
                v = num(pole)
                fr = FREQ.get((s, ot[1]))
                if v is None or v == 0 or fr is None:
                    continue
                out[(RNX_SYS.get(s, s), prn, ot)].append((t, t, v * C / fr, 0))
        i += n + 1
    return out


def seria_cn0(lista, idx):
    d = do_sekund(lista)
    return pd.Series({k: v[1] for k, v in d.items()}).reindex(idx).astype(float)


def seria_predkosc(lista, idx, ok=None):
    d = do_sekund([(x[0], x[1:]) for x in lista])
    out = {}
    for k in sorted(d):
        if k - 1 not in d:
            continue
        a1, a0 = d[k][1], d[k - 1][1]
        if ok is not None and not (ok(a1) and ok(a0)):
            continue
        dt_ = (a1[0] - a0[0]) if (a1[0] is not None and a0[0] is not None) else 1.0
        if 0.5 < dt_ < 1.5:
            out[k] = (a1[1] - a0[1]) / dt_ * 1000.0
    return pd.Series(out, dtype=float).reindex(idx)


def adr_ok(a):
    st = a[2]
    return bool(st & ADR_VALID) and not (st & (ADR_RESET | ADR_SLIP))


def bez_trendu(s):
    return s - s.rolling(OKNO_TRENDU, center=True, min_periods=10).median()


def bez_trendu_lin(s):
    t = np.arange(len(s), dtype=float)
    t -= t.mean()
    w = s.notna().to_numpy().astype(float)
    y = np.nan_to_num(s.to_numpy())

    def r(x):
        return pd.Series(x).rolling(OKNO_TRENDU, center=True, min_periods=1).sum().to_numpy()
    s0, s1, s2 = r(w), r(w * t), r(w * t * t)
    sy, sty = r(w * y), r(w * t * y)
    den = s0 * s2 - s1 ** 2
    with np.errstate(invalid="ignore", divide="ignore"):
        b = (s0 * sty - s1 * sy) / den
        a0 = (sy - b * s1) / s0
        trend = np.where((s0 >= 10) & (np.abs(den) > 0), a0 + b * t, np.nan)
    return s - trend


def przygotuj_faze(df, wspolny, wyklucz=()):
    df = df.copy()
    baza = df[[c for c in df.columns if c not in wyklucz]]
    if wspolny and baza.shape[1] >= 4:
        n = baza.notna().sum(axis=1)
        cm = baza.median(axis=1).where(n >= 4)
        df = df.sub(cm, axis=0)
    for c in df.columns:
        x = df[c]
        mad = 1.4826 * np.nanmedian(np.abs(x - np.nanmedian(x)))
        if np.isfinite(mad) and mad > 0:
            df.loc[(x - np.nanmedian(x)).abs() > 6 * mad, c] = np.nan
    return df


def cykle_okna(fazy, pomin):
    wd = [t for t, f in fazy if f == "WDECH"]
    if len(wd) < 4:
        sys.exit("fazy.csv: too few WDECH cycles ({})".format(len(wd)))
    okres = float(np.median(np.diff(wd)))
    wd = wd[pomin:]
    po = [t for t, f in fazy if f == "WYDECH" and t > wd[-1]]
    granice = wd + [wd[-1] + okres] if po else wd
    return np.array(granice), okres


def faza_cyklu(t, granice):
    return np.interp(t, granice, np.arange(len(granice)))


def widmo(x, nfft):
    w = np.hanning(len(x))
    p = np.abs(np.fft.rfft((x - x.mean()) * w, nfft)) ** 2
    return np.fft.rfftfreq(nfft, 1.0), p


def wycinek(s, idx, ta, tb, pokrycie):
    m = (idx >= ta) & (idx < tb)
    x = s.to_numpy()[m]
    pk = np.mean(~np.isnan(x)) if len(x) else 0.0
    if pk < pokrycie:
        return None, idx[m], pk
    x = np.where(np.isnan(x), np.nanmean(x), x)
    return x, idx[m], pk


def analizuj_okno(syg, idx, ta, tb, f0, granice, pokrycie, nb):
    T = tb - ta
    tol = 1.0 / T
    nfft = int(2 ** np.ceil(np.log2(max(T, 64) * 16)))
    strefy = [(k * f0 - 3 * tol - tol, k * f0 + 3 * tol + tol) for k in (1, 2, 3)]

    def poza(f):
        return np.all([(f < a) | (f > b) for a, b in strefy], axis=0)

    fk = np.arange(PASMO[0] + tol, PASMO[1] - tol, 2 * tol)
    fk = fk[poza(fk)]
    wyn, kontrole = {}, []
    for k, s in syg.items():
        x, t, pk = wycinek(s, idx, ta, tb, pokrycie)
        if x is None:
            continue
        f, p = widmo(x, nfft)
        baza = np.median(p[(f >= PASMO[0]) & (f <= PASMO[1]) & poza(f)])
        if not baza > 0:
            continue

        def snr(fc):
            return 10 * np.log10(p[np.abs(f - fc) <= tol].max() / baza)
        s0 = snr(f0)
        sk = np.array([snr(fc) for fc in fk])
        kontrole.extend(sk)
        cyk = faza_cyklu(t.astype(float), granice)
        fi = 2 * np.pi * (cyk % 1.0)
        z = 2.0 / len(x) * np.sum((x - x.mean()) * np.exp(-1j * fi))
        biny = np.floor((cyk % 1.0) * nb).astype(int)
        fold = [(x[biny == b].mean(), x[biny == b].std() / np.sqrt(max(1, (biny == b).sum())))
                if (biny == b).any() else (np.nan, np.nan) for b in range(nb)]
        wyn[k] = {"snr": s0, "p_wl": (1 + np.sum(sk >= s0)) / (1 + len(sk)),
                  "A": np.abs(z), "z": z, "sk": sk, "x": x - x.mean(), "t": t.astype(float),
                  "szczyt": (-np.angle(z)) % (2 * np.pi) / (2 * np.pi), "pk": pk,
                  "f": f, "P": p / baza, "fold": fold}
    progi = (np.percentile(kontrole, 95), np.percentile(kontrole, 99)) if kontrole \
        else (np.nan, np.nan)
    return wyn, progi, fk


def satelita(kl):
    return (kl[0], kl[1].lstrip("0"))


def lockin(w, f):
    return 2.0 / len(w["x"]) * np.sum(w["x"] * np.exp(-2j * np.pi * f * w["t"]))


def top_k(punkty, k):
    out, sat = [], set()
    for pkt in sorted(punkty, key=lambda x: -x[0]):
        if satelita(pkt[1]) in sat:
            continue
        sat.add(satelita(pkt[1]))
        out.append(pkt)
        if len(out) == k:
            break
    return out


def rayleigh_p(kat):
    n = len(kat)
    R = np.abs(np.mean(np.exp(1j * np.asarray(kat))))
    z = n * R ** 2
    p = np.exp(-z) * (1 + (2 * z - z ** 2) / (4 * n)
                      - (24 * z - 132 * z ** 2 + 76 * z ** 3 - 9 * z ** 4) / (288 * n ** 2))
    return R, float(min(max(p, 0.0), 1.0))


def test_rayleigha(wyn, fk, K):
    if len(wyn) < 3:
        return None
    sel = top_k([(w["snr"], kl) for kl, w in wyn.items()], K)
    kat = [np.angle(wyn[kl]["z"]) for _, kl in sel]
    R0, p_an = rayleigh_p(kat)
    Rc = []
    for j, fc in enumerate(fk):
        s = top_k([(w["sk"][j], kl) for kl, w in wyn.items()], K)
        Rc.append(rayleigh_p([np.angle(lockin(wyn[kl], fc)) for _, kl in s])[0])
    Rc = np.array(Rc)
    srednia = (-np.angle(np.mean(np.exp(1j * np.array(kat))))) % (2 * np.pi) / (2 * np.pi)
    return {"K": len(sel), "R": R0, "faza": srednia, "p_an": p_an,
            "p_emp": (1 + np.sum(Rc >= R0)) / (1 + len(Rc)), "n_k": len(Rc)}


def test_koherentny(wA, wB, fkA, K):
    wsp = [kl for kl in wA if kl in wB]
    if len(wsp) < 3:
        return None
    LB = {kl: np.array([lockin(wB[kl], fc) for fc in fkA]) for kl in wsp}
    LA = {kl: np.array([lockin(wA[kl], fc) for fc in fkA]) for kl in wsp}
    szum = {kl: np.sqrt(np.median(np.abs(LB[kl]) ** 2)) for kl in wsp}

    def S(rank, zA, zB):
        sel = top_k([(rank[kl], kl) for kl in wsp], K)
        return sum(np.real(zB[kl] * np.exp(-1j * np.angle(zA[kl]))) / szum[kl]
                   for _, kl in sel) / np.sqrt(len(sel)), [kl for _, kl in sel]
    S0, sel0 = S({kl: wA[kl]["snr"] for kl in wsp}, {kl: wA[kl]["z"] for kl in wsp},
                 {kl: wB[kl]["z"] for kl in wsp})
    Sc = np.array([S({kl: wA[kl]["sk"][j] for kl in wsp}, {kl: LA[kl][j] for kl in wsp},
                     {kl: LB[kl][j] for kl in wsp})[0] for j in range(len(fkA))])
    zsc = (S0 - Sc.mean()) / Sc.std() if Sc.std() > 0 else np.nan
    return {"S": S0, "p_emp": (1 + np.sum(Sc >= S0)) / (1 + len(Sc)), "n_k": len(Sc),
            "z": zsc, "p_norm": float(norm.sf(zsc)), "sel": sel0, "K": len(sel0)}


def main():
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    ap = argparse.ArgumentParser(description="Breathing rhythm detection in C/N0 and phase")
    ap.add_argument("katalog", help="LC29H session directory (raw.bin, zdarzenia.csv, fazy.csv)")
    ap.add_argument("--pixel", help="GnssLogger .txt file")
    ap.add_argument("--rinex-lc", help="RINEX 3 from LC29H (convbin -v 3.04) -> LC29H phase")
    ap.add_argument("--etap", help="breathing stage from fazy.csv (dseria session: oddech8 / oddech10)")
    ap.add_argument("--pomin", type=int, default=0, help="skip the first N cycles (0)")
    ap.add_argument("--cykli", type=int,
                    help="use at most N cycles from the start (after --pomin); e.g. d2: 50 - "
                         "the pilot kept counting after the person was already standing behind the tripod")
    ap.add_argument("--pokrycie", type=float, default=0.8,
                    help="min. fraction of seconds with a measurement in the window (0.8)")
    ap.add_argument("--bez-wspolnego", action="store_true",
                    help="phase: do not subtract the common mode (receiver clock)")
    ap.add_argument("--udawaj-min", nargs=2, type=float, metavar=("OD", "DO"),
                    help="negative control: fake rhythm of --okres s in the window [min from start]")
    ap.add_argument("--udawaj-etap", metavar="ETAP",
                    help="negative control in a stage window from zdarzenia.csv (e.g. tlo_start, "
                         "tlo_koniec; without 10 s at the edges) - instead of counting minutes")
    ap.add_argument("--okres", type=float, default=8.0, help="period of the fake rhythm [s] (8)")
    ap.add_argument("--ile", type=int, default=3, help="signals in the plots from each group (3)")
    ap.add_argument("--nb", type=int, default=8, help="cycle bins in folding (8)")
    ap.add_argument("--K", type=int, default=10,
                    help="number of signals (at most 1 per satellite) in pooled tests 2 and 3 (10)")
    ap.add_argument("--csv", help="append a summary row to this CSV file "
                                  "(e.g. 'wyniki/oddech_zbiorczo.csv')")
    a = ap.parse_args()

    k = a.katalog
    zd = czytaj_zdarzenia(os.path.join(k, "zdarzenia.csv"))
    t_prot = min(z["t0"] for z in zd)
    if a.udawaj_etap:
        wiersz = [z for z in zd if z["etap"] == a.udawaj_etap]
        if not wiersz:
            sys.exit("Stage {} not found in zdarzenia.csv; available: {}".format(
                a.udawaj_etap, ", ".join(sorted(set(z["etap"] for z in zd)))))
        a.udawaj_min = [(wiersz[0]["t0"] + 10 - t_prot) / 60, (wiersz[0]["t1"] - 10 - t_prot) / 60]
        print("stage {}: {:.2f}-{:.2f} min from start".format(a.udawaj_etap, *a.udawaj_min))
    if a.udawaj_min:
        ta = t_prot + a.udawaj_min[0] * 60
        tb = t_prot + a.udawaj_min[1] * 60
        n = int((tb - ta) // a.okres)
        fazy = []
        for j in range(n):
            fazy += [(ta + j * a.okres, "WDECH"), (ta + (j + 0.5) * a.okres, "WYDECH")]
        suf = "_kontrola" + ("_" + a.udawaj_etap if a.udawaj_etap else "")
    else:
        fazy = czytaj_fazy(os.path.join(k, "fazy.csv"), a.etap)
        if not fazy:
            sys.exit("No WDECH/WYDECH in fazy.csv - not a breathing session? (--udawaj-min)")
        suf = "_" + a.etap if a.etap else ""
    if a.bez_wspolnego:
        suf += "_bezwsp"
    granice, okres = cykle_okna(fazy, a.pomin)
    if a.cykli:
        granice = granice[:a.cykli + 1]
    f0 = 1.0 / okres
    ta, tb = granice[0], granice[-1]
    ncyk = len(granice) - 1
    t_kon = max([z["t1"] for z in zd] + [tb])
    idx = np.arange(int(min(t_prot, ta)) - 60, int(t_kon) + 60)
    data = dt.datetime.fromtimestamp(t_prot, dt.timezone.utc)

    grupy = []
    print("LC29H: reading raw.bin ...")
    lc = czytaj_lc29h(os.path.join(k, "raw.bin"), data)
    grupy.append(("LC29H", "C/N0", "dB", {kl: bez_trendu(seria_cn0(v, idx))
                                           for kl, v in lc.items()}))
    wykluczone = {}

    def faza(urz, df):
        df = df.loc[:, df.notna().any()]
        d1 = przygotuj_faze(df, not a.bez_wspolnego)
        wykl = []
        if not a.bez_wspolnego:
            w1, pr1, _ = analizuj_okno({c: d1[c] for c in d1.columns}, idx, ta, tb, f0,
                                       granice, a.pokrycie, a.nb)
            rank = sorted(w1, key=lambda kl: -w1[kl]["snr"])
            wykl = [kl for kl in rank if w1[kl]["snr"] > pr1[0]][:df.shape[1] // 2]
            if wykl:
                d1 = przygotuj_faze(df, True, wykl)
        wykluczone[urz] = wykl
        grupy.append((urz, "faza", "mm", {c: d1[c] for c in d1.columns}))

    if a.rinex_lc:
        print("LC29H: reading RINEX ...")
        rx = czytaj_rinex(a.rinex_lc)
        faza("LC29H", pd.DataFrame({kl: bez_trendu_lin(seria_predkosc(v, idx))
                                    for kl, v in rx.items()}))
    if a.pixel:
        print("Pixel: reading log ...")
        pc, pa = czytaj_pixel(a.pixel)
        if pa and all(x[1] is None for v in pa.values() for x in v[:5]):
            print("WARNING: no TimeNanos in the log - time differences nominally 1 s")
        grupy.append(("Pixel", "C/N0", "dB", {kl: bez_trendu(seria_cn0(v, idx))
                                               for kl, v in pc.items()}))
        faza("Pixel", pd.DataFrame({kl: bez_trendu_lin(seria_predkosc(v, idx, adr_ok))
                                    for kl, v in pa.items()}))

    pol = len(granice) // 2
    wyniki, wiersze = [], []
    out = open(os.path.join(paths.sesja(k), "oddech{}.txt".format(suf)), "w")

    def p(s=""):
        print(s)
        out.write(s + "\n")

    p("breathing.py v1.3 - {}{}{}".format(os.path.basename(os.path.normpath(k)),
                                     "  [NEGATIVE CONTROL: fake rhythm]" if a.udawaj_min else "",
                                     "  [etap {}]".format(a.etap) if a.etap else ""))
    p("window: {} - {} UTC ({:.0f} s), cycles {}, period {:.2f} s -> f0 = {:.4f} Hz, "
      "rozdzielczosc 1/T = {:.4f} Hz".format(
          dt.datetime.fromtimestamp(ta, dt.timezone.utc).strftime("%H:%M:%S"),
          dt.datetime.fromtimestamp(tb, dt.timezone.utc).strftime("%H:%M:%S"),
          tb - ta, ncyk, okres, f0, 1 / (tb - ta)))
    p("phase: {}; coverage >= {:.0%}; skipped cycles: {}".format(
        "without common mode" if a.bez_wspolnego else "common mode (clock) subtracted",
        a.pokrycie, a.pomin))

    for urz, obs, jedn, syg in grupy:
        wyn, progi, fk = analizuj_okno(syg, idx, ta, tb, f0, granice, a.pokrycie, a.nb)
        nk = len(fk)
        wA, prA, fkA = analizuj_okno(syg, idx, granice[0], granice[pol], f0,
                                     granice[:pol + 1], a.pokrycie, a.nb)
        wB, prB, fkB = analizuj_okno(syg, idx, granice[pol], granice[-1], f0,
                                     granice[pol:], a.pokrycie, a.nb)
        wyniki.append((urz, obs, jedn, syg, wyn, progi))
        n = len(wyn)
        p("\n" + "=" * 86)
        p("{} {}: signals in window {} (of {}), control frequencies {} / signal".format(
            urz, obs, n, len(syg), nk))
        if not n:
            pk = sorted(((wycinek(sr, idx, ta, tb, 0)[2], kl) for kl, sr in syg.items()),
                        reverse=True)[:5]
            p("no signals with sufficient coverage; best coverage: " +
              ", ".join("{} {:.0%}".format(" ".join(kl), x) for x, kl in pk))
            continue
        p("SNR threshold from control: 95% = {:.1f} dB, 99% = {:.1f} dB".format(*progi))
        d95 = sum(w["snr"] > progi[0] for w in wyn.values())
        d99 = sum(w["snr"] > progi[1] for w in wyn.values())
        p("above 95% threshold: {} (expected false ~{:.1f}); above 99%: {} (~{:.1f})"
          .format(d95, 0.05 * n, d99, 0.01 * n))
        p_bin = binom.sf(d95 - 1, n, 0.05)
        ry = test_rayleigha(wyn, fk, a.K)
        kAB = test_koherentny(wA, wB, fkA, a.K)
        kBA = test_koherentny(wB, wA, fkB, a.K)
        p("-- POOLED TESTS (verdict in the last line; always compare with the negative control) --")
        p("1. number of signals above threshold (binomial, signals treated as independent): "
          "P(>= {} z {} | 5%) = {:.2g}".format(d95, n, p_bin))
        if ry:
            p("2. phase coherence (Rayleigh, K = {} best, 1 per satellite): R = {:.2f}, "
              "mean phase (peak) = {:.2f}; analytic p = {:.2g}, empirical p = {:.3f} "
              "(from {} control frequencies, min. {:.3f})".format(
                  ry["K"], ry["R"], ry["faza"], ry["p_an"], ry["p_emp"], ry["n_k"],
                  1 / (1 + ry["n_k"])))
        for nazwa, kt in (("A -> B", kAB), ("B -> A", kBA)):
            if kt:
                p("3. coherent {} (selection and phases on one half, sum on the other, K = {}): "
                  "S = {:+.2f}, p empiryczne = {:.3f} (min. {:.3f}), p normalne = {:.2g}".format(
                      nazwa, kt["K"], kt["S"], kt["p_emp"], 1 / (1 + kt["n_k"]), kt["p_norm"]))
        if kAB:
            p("   selected on A: " + ", ".join(" ".join(x) for x in kAB["sel"]))
        werdykt = "TAK" if (kAB and kBA and kAB["p_norm"] <= 0.01 and kBA["p_norm"] <= 0.01) \
            else "nie"
        p("VERDICT (test 3, normal p <= 0.01 in BOTH directions): rhythm visible = {}".format(werdykt))
        wiersze.append([os.path.basename(os.path.normpath(k)),
                        ("kontrola" if a.udawaj_min else "oddech") + ("/" + a.etap if a.etap else ""),
                        (a.udawaj_etap or "{:.2f}-{:.2f}".format(*a.udawaj_min)) if a.udawaj_min else "",
                        urz, obs, "bez_wsp" if a.bez_wspolnego and obs == "faza" else "",
                        round(tb - ta), ncyk, n, d95, round(0.05 * n, 2), "{:.3g}".format(p_bin),
                        "{:.2f}".format(ry["R"]) if ry else "", "{:.2f}".format(ry["faza"]) if ry else "",
                        "{:.3g}".format(ry["p_an"]) if ry else "", "{:.3f}".format(ry["p_emp"]) if ry else "",
                        "{:+.2f}".format(kAB["S"]) if kAB else "", "{:.3f}".format(kAB["p_emp"]) if kAB else "",
                        "{:.3g}".format(kAB["p_norm"]) if kAB else "",
                        "{:+.2f}".format(kBA["S"]) if kBA else "", "{:.3f}".format(kBA["p_emp"]) if kBA else "",
                        "{:.3g}".format(kBA["p_norm"]) if kBA else "", werdykt])
        if obs == "faza" and wykluczone.get(urz):
            p("common mode computed WITHOUT: " + ", ".join(" ".join(x) for x in wykluczone[urz]))
        p("{:<24}{:>8}{:>7}{:>10}{:>8}{:>8}  {}".format(
            "sygnal", "SNR dB", "p_wl", "A [" + jedn + "]", "peak", "cov.", "above threshold"))
        for kl, w in sorted(wyn.items(), key=lambda kv: -kv[1]["snr"])[:15]:
            A = w["A"] / (2 * np.sin(np.pi * f0)) if obs == "faza" else w["A"]
            p("{:<24}{:>8.1f}{:>7.2f}{:>10.2f}{:>8.2f}{:>8.0%}  {}".format(
                " ".join(kl), w["snr"], w["p_wl"], A, w["szczyt"], w["pk"],
                "99%" if w["snr"] > progi[1] else ("95%" if w["snr"] > progi[0] else "")))
        wspolne = [kl for kl in wA if kl in wB]
        if wspolne:
            rank = sorted(wspolne, key=lambda kl: -wA[kl]["snr"])
            p("split-half: selection on cycles 1-{}, evaluation on {}-{} (half B threshold 95% / 99%: "
              "{:.1f} / {:.1f} dB)".format(pol, pol + 1, ncyk, *prB))
            for kl in rank[:3]:
                sB = wB[kl]["snr"]
                p("   {:<24} A: {:5.1f} dB  ->  B: {:5.1f} dB  {}".format(
                    " ".join(kl), wA[kl]["snr"], sB,
                    "DETECTED (99%)" if sB > prB[1] else
                    ("DETECTED (95%)" if sB > prB[0] else "nie")))
    out.close()
    if a.csv:
        nowy = not os.path.exists(a.csv)
        with open(a.csv, "a", newline="") as fh:
            w = csv.writer(fh)
            if nowy:
                w.writerow(["sesja", "tryb", "udawaj_min", "urzadzenie", "obserwabla", "wariant",
                            "okno_s", "cykli", "n_syg", "ponad95", "oczek95", "p_dwum",
                            "R", "faza_sr", "p_rayl_an", "p_rayl_emp",
                            "S_AB", "p_koh_AB", "p_koh_AB_norm", "S_BA", "p_koh_BA", "p_koh_BA_norm",
                            "werdykt"])
            w.writerows(wiersze)
        print("appended to: " + a.csv)

    wykresy(wyniki, k, suf, f0, a.ile, a.nb, idx, ta, tb, t_prot)
    print("\ntable: " + os.path.join(paths.sesja(k), "oddech{}.txt".format(suf)))


def wykresy(wyniki, k, suf, f0, ile, nb, idx, ta, tb, t_prot):
    grupy = [(u, o, j, s, w, pr) for u, o, j, s, w, pr in wyniki if w]
    if not grupy:
        return
    fig, axes = plt.subplots(len(grupy), 1, figsize=(10, 2.4 * len(grupy)), squeeze=False)
    for ax, (u, o, j, s, w, pr) in zip(axes[:, 0], grupy):
        for kl, r in sorted(w.items(), key=lambda kv: -kv[1]["snr"])[:ile]:
            m = (r["f"] >= 0.02) & (r["f"] <= 0.5)
            ax.plot(r["f"][m], 10 * np.log10(r["P"][m]), lw=0.8,
                    label="{} ({:.1f} dB)".format(" ".join(kl), r["snr"]))
        for h in (1, 2, 3):
            ax.axvline(h * f0, color="k", lw=0.6, ls=":" if h > 1 else "--")
        ax.axhline(pr[0], color="r", lw=0.8, ls="--", label="threshold 95%")
        ax.set_ylabel("{} {}\nSNR [dB]".format(u, o), fontsize=8)
        ax.legend(fontsize=7, loc="upper right")
        ax.grid(alpha=0.3)
    axes[-1, 0].set_xlabel("czestotliwosc [Hz]; kreskowana = f0 = {:.3f} Hz, kropkowane = "
                           "harmoniczne".format(f0))
    fig.tight_layout()
    fig.savefig(os.path.join(paths.sesja(k), "oddech_widmo{}.png".format(suf)), dpi=110)
    plt.close(fig)

    fig, axes = plt.subplots(1, len(grupy), figsize=(3.6 * len(grupy), 3.2), squeeze=False)
    x = (np.arange(nb) + 0.5) / nb
    for ax, (u, o, j, s, w, pr) in zip(axes[0], grupy):
        ax.axvspan(0, 0.5, color="#2ca02c", alpha=0.12, lw=0)
        for kl, r in sorted(w.items(), key=lambda kv: -kv[1]["snr"])[:ile]:
            m = np.array([v[0] for v in r["fold"]])
            e = np.array([v[1] for v in r["fold"]])
            ax.errorbar(x, m - np.nanmean(m), yerr=e, lw=1, capsize=2,
                        label=" ".join(kl), marker=".")
        ax.set_title("{} {}".format(u, o), fontsize=9)
        ax.set_xlabel("cycle phase (green = WDECH)", fontsize=8)
        ax.set_ylabel("dB" if o == "C/N0" else "mm/s", fontsize=8)
        ax.legend(fontsize=6)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(paths.sesja(k), "oddech_fold{}.png".format(suf)), dpi=110)
    plt.close(fig)

    panele = []
    for u, o, j, s, w, pr in grupy:
        for kl, r in sorted(w.items(), key=lambda kv: -kv[1]["snr"])[:2]:
            panele.append((u, o, kl, s[kl]))
    fig, axes = plt.subplots(len(panele), 1, figsize=(13, 1.5 * len(panele) + 1),
                             sharex=True, squeeze=False)
    for ax, (u, o, kl, ser) in zip(axes[:, 0], panele):
        ax.axvspan((ta - t_prot) / 60, (tb - t_prot) / 60, color="#2ca02c", alpha=0.12, lw=0)
        ax.plot((idx - t_prot) / 60, ser.to_numpy(), lw=0.6, color=KOLOR_URZ[u])
        ax.set_ylabel("{} {}\n{}".format(u, o, " ".join(kl)), fontsize=7, rotation=0,
                      ha="right", va="center")
        ax.grid(alpha=0.3)
        ax.tick_params(labelsize=7)
    axes[-1, 0].set_xlabel("time from protocol start [min]; green = breathing window")
    fig.tight_layout()
    fig.savefig(os.path.join(paths.sesja(k), "oddech_czas{}.png".format(suf)), dpi=110)
    plt.close(fig)
    print("wykresy: oddech_widmo{0}.png, oddech_fold{0}.png, oddech_czas{0}.png".format(suf))


if __name__ == "__main__":
    main()
