import argparse
import csv
import datetime as dt
import os
import re
import sys
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd
import paths

_K = paths.klucz_wspolny('gpsense_gesty', ('gpsense_gesty', 'gesty_nowy_dzien'))
TU = paths.wyniki(_K)
C = 299792458.0
GPS_UTC = 18
SESJE = {"ogrod": "ogrod 24.10 (siedzac 50 cm, antena 75 cm)",
         "pokoj": "pokoj 01.11 (siedzac 50 cm, antena 75 cm, okno zamkniete)"}
RNX_SYS = {"G": "GPS", "R": "GLO", "E": "GAL", "C": "BDS", "J": "QZSS", "S": "SBAS"}
FREQ = {("G", "1"): 1575.42e6, ("G", "2"): 1227.60e6, ("G", "5"): 1176.45e6,
        ("E", "1"): 1575.42e6, ("E", "5"): 1176.45e6, ("E", "7"): 1207.14e6,
        ("E", "8"): 1191.795e6, ("C", "1"): 1575.42e6, ("C", "2"): 1561.098e6,
        ("C", "5"): 1176.45e6, ("C", "6"): 1268.52e6, ("C", "7"): 1207.14e6,
        ("C", "8"): 1191.795e6, ("J", "1"): 1575.42e6, ("J", "5"): 1176.45e6,
        ("S", "1"): 1575.42e6, ("S", "5"): 1176.45e6}
GLO_F0 = {"1": (1602.0e6, 0.5625e6), "2": (1246.0e6, 0.4375e6)}
LC_SYS = {"GP": "GPS", "GL": "GLO", "GA": "GAL", "GB": "BDS", "GQ": "QZSS"}
MIN_ODC = 60
POKR_REF = 0.95
ZADANIA = [("oddech8", None, "oddech"), ("oddech10", None, "oddech"),
           ("oddech8", 10.0, "test czestotliwosci"), ("oddech10", 8.0, "test czestotliwosci"),
           ("obecnosc", 8.0, "kontrola"), ("obecnosc", 10.0, "kontrola"),
           ("tlo_start", 8.0, "kontrola"), ("tlo_start", 10.0, "kontrola"),
           ("tlo_koniec", 8.0, "kontrola"), ("tlo_koniec", 10.0, "kontrola")]


def ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f").replace(
        tzinfo=dt.timezone.utc).timestamp()


def czytaj_rinex_m(path):
    lines = open(path, errors="replace").read().splitlines()
    typy, glo_k, i, ver, cur = {}, {}, 0, None, None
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
        elif lab == "GLONASS SLOT / FRQ #":
            for prn, k in re.findall(r"R\s?(\d{1,2})\s+(-?\d+)", ln[:60]):
                glo_k[str(int(prn))] = int(k)
        elif lab == "END OF HEADER":
            i += 1
            break
        i += 1
    if ver is None or ver < 3:
        sys.exit("RINEX {}: only RINEX 3 is supported".format(ver))
    out = defaultdict(dict)
    pomin_glo = set()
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
        tk = int(round(t))
        for sl in lines[i + 1:i + 1 + n]:
            s = sl[0]
            if s not in typy:
                continue
            prn = str(int(sl[1:3]))
            for k, ot in enumerate(typy[s]):
                if ot[0] != "L":
                    continue
                try:
                    v = float(sl[3 + 16 * k:3 + 16 * k + 14])
                except ValueError:
                    continue
                if v == 0:
                    continue
                if s == "R":
                    if prn not in glo_k or ot[1] not in GLO_F0:
                        pomin_glo.add(prn)
                        continue
                    f0, df = GLO_F0[ot[1]]
                    fr = f0 + glo_k[prn] * df
                else:
                    fr = FREQ.get((s, ot[1]))
                if fr is None:
                    continue
                kl = (RNX_SYS.get(s, s), prn, ot)
                if tk not in out[kl]:
                    out[kl][tk] = v * C / fr
        i += n + 1
    return {kl: pd.Series(d, dtype=float).sort_index() for kl, d in out.items()}, \
        sorted(pomin_glo, key=int)


def nmea_ok(s):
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


def prn_gsv(sy, prn):
    p = int(prn)
    if sy == "GPS" and p > 32:
        return None
    if sy == "GLO" and p > 64:
        p -= 64
    if sy == "QZSS" and p > 192:
        p -= 192
    return (sy, str(p))


def czytaj_elewacje(path, dzien_utc):
    dzien = dt.datetime(dzien_utc.year, dzien_utc.month, dzien_utc.day,
                        tzinfo=dt.timezone.utc).timestamp()
    t, el = None, defaultdict(dict)
    for line in open(path, "rb").read().split(b"\r\n"):
        cut = line.rfind(b"$")
        if cut < 0:
            continue
        try:
            s = line[cut:].decode("ascii")
        except UnicodeDecodeError:
            continue
        if not nmea_ok(s):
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
        sy = LC_SYS.get(f[0][:2])
        if sy is None:
            continue
        dane = f[4:]
        if len(dane) % 4 == 1:
            dane = dane[:-1]
        for j in range(0, len(dane) - 3, 4):
            prn, e = dane[j], dane[j + 1]
            if not prn or not e:
                continue
            try:
                kl = prn_gsv(sy, prn)
                if kl:
                    el[kl][t] = float(e)
            except ValueError:
                pass
    return pd.DataFrame(el).sort_index()


def odcinki(x, prog_min):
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
            out.append((i0, i))
            i0 = i
    if i0 is not None:
        out.append((i0, len(x)))
    return [(a, b) for a, b in out if b - a >= MIN_ODC], int(skok.sum())


def wielomian(y, okno, stopien):
    L = len(y)
    t = np.arange(L, dtype=float)
    if L <= okno:
        st = max(1, min(stopien, int(round(L * stopien / okno))))
        p = np.polynomial.Polynomial.fit(t, y, st)
        return y - p(t)
    starty = list(range(0, L - okno + 1, max(1, okno // 2)))
    if starty[-1] != L - okno:
        starty.append(L - okno)
    res = np.full(L, np.nan)
    best = np.full(L, np.inf)
    for s0 in starty:
        tt = t[s0:s0 + okno]
        p = np.polynomial.Polynomial.fit(tt, y[s0:s0 + okno], stopien)
        r = y[s0:s0 + okno] - p(tt)
        d = np.abs(tt - (s0 + (okno - 1) / 2))
        m = d < best[s0:s0 + okno]
        res[s0:s0 + okno][m] = r[m]
        best[s0:s0 + okno][m] = d[m]
    return res


def finesat(x, okno, stopien, prog_slip):
    out = np.full(len(x), np.nan)
    odc, nslip = odcinki(x, prog_slip)
    for a, b in odc:
        out[a:b] = wielomian(x[a:b], okno, stopien) * 1000.0
    med = np.nanmedian(out) if np.isfinite(out).any() else 0
    mad = 1.4826 * np.nanmedian(np.abs(out - med)) if np.isfinite(out).any() else 0
    if np.isfinite(mad) and mad > 0:
        out[np.abs(out - med) > 6 * mad] = np.nan
    return out, nslip


def przenoszenie(okno, stopien, f, L=400):
    t = np.arange(L, dtype=float)
    y = np.sin(2 * np.pi * f * t + 0.3)
    r = wielomian(y, okno, stopien)
    return np.std(r) / np.std(y)


def okno_zadania(etap, okres_ud, fz, plik_fazy, zd, czytaj_fazy, cykle_okna):
    if etap.startswith("oddech"):
        if not (fz["etap"] == etap).any():
            return None
        fazy = czytaj_fazy(plik_fazy, etap)
        gr, okres = cykle_okna(fazy, 0)
        if okres_ud is None:
            return gr, okres
        ta, tb = gr[0], gr[-1]
    else:
        w = [z for z in zd if z["etap"] == etap]
        if not w:
            return None
        ta, tb = w[0]["t0"] + 10, w[0]["t1"] - 10
    n = int((tb - ta) // okres_ud)
    if n < 4:
        return None
    return np.array([ta + j * okres_ud for j in range(n + 1)]), okres_ud


def main():
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    ap = argparse.ArgumentParser(description="LC29H phase, FineSat method (A1)")
    ap.add_argument("--skrypty", required=True,
                    help="directory from breathing.py v1.3 and event_analysis.py")
    ap.add_argument("--dane", default=paths.dane_lokalne(_K))
    ap.add_argument("--wyniki", default=os.path.join(TU, "wyniki"))
    ap.add_argument("--sesja", choices=list(SESJE), help="only this session (default: both)")
    ap.add_argument("--okno", type=int, default=120, help="polynomial window [s] (120)")
    ap.add_argument("--stopien", type=int, default=10, help="polynomial degree (10)")
    ap.add_argument("--slip", type=float, default=0.03, help="min. slip threshold [m] (0.03)")
    ap.add_argument("--refy", type=int, default=3, help="number of successive references (3)")
    ap.add_argument("--K", type=int, default=10, help="K in pooled tests (10)")
    ap.add_argument("--pokrycie", type=float, default=0.8)
    a = ap.parse_args()

    sys.path.insert(0, a.skrypty)
    import breathing as od
    from event_analysis import czytaj_zdarzenia
    os.makedirs(a.wyniki, exist_ok=True)
    rap = open(os.path.join(a.wyniki, "raport.txt"), "w", encoding="utf-8")

    def p(s=""):
        print(s)
        rap.write(s + "\n")

    p("phase_finesat.py v1 - LC29H phase, FineSat method (A1); breathing.py from: " + a.skrypty)
    p("polynomial: degree {}, window {} s (step {} s); slip > max({:.0f} mm, 10 MAD); "
      "segments >= {} s; coverage >= {:.0%}; K = {}".format(
          a.stopien, a.okno, a.okno // 2, a.slip * 1000, MIN_ODC, a.pokrycie, a.K))
    p("amplitude transfer through the polynomial (1 = no loss): " + ", ".join(
        "{:.3f} Hz {:.2f}".format(f, przenoszenie(a.okno, a.stopien, f))
        for f in (0.03, 0.05, 0.08, 0.1, 0.125, 0.2)))
    p("VERDICT = test 3 of breathing.py (normal p <= 0.01 in BOTH directions)")

    wiersze = []
    for ses in ([a.sesja] if a.sesja else list(SESJE)):
        k = os.path.join(a.dane, ses)
        if not os.path.isdir(k):
            p("\n### {}: no directory {} - skipping".format(ses, k))
            continue
        zd = czytaj_zdarzenia(os.path.join(k, "zdarzenia.csv"))
        fz = pd.read_csv(os.path.join(k, "fazy.csv"))
        t_prot = min(z["t0"] for z in zd)
        t_kon = max(z["t1"] for z in zd)
        idx = np.arange(int(t_prot) - 120, int(t_kon) + 120)
        p("\n" + "#" * 90 + "\n# {}  ({})\n".format(ses, SESJE[ses]) + "#" * 90)
        rx, pom = czytaj_rinex_m(os.path.join(k, "raw_f3_ex.obs"))
        rx = {kl: s.reindex(idx).to_numpy() for kl, s in rx.items()}
        rx = {kl: x for kl, x in rx.items() if np.isfinite(x).sum() >= MIN_ODC}
        el = czytaj_elewacje(os.path.join(k, "raw.bin"),
                             dt.datetime.fromtimestamp(t_prot, dt.timezone.utc))
        el = el.reindex(idx)
        p("phase signals (>= {} s): {}; GLONASS without channel k (skipped): {}".format(
            MIN_ODC, len(rx), ", ".join(pom) or "brak"))

        pamiec = {}
        for etap, okres_ud, opis in ZADANIA:
            ok = okno_zadania(etap, okres_ud, fz, os.path.join(k, "fazy.csv"), zd,
                              od.czytaj_fazy, od.cykle_okna)
            if ok is None:
                p("\n-- {} {}: no stage - skipping".format(etap, okres_ud or ""))
                continue
            granice, okres = ok
            f0 = 1.0 / okres
            ta, tb = granice[0], granice[-1]
            m = (idx >= ta) & (idx < tb)
            nazwa = etap + ("" if okres_ud is None else " @{:.3f} Hz".format(f0))
            p("\n" + "=" * 90)
            p("{} - {} [{}]: {} - {} UTC, {:.0f} s, cycles {}, f0 = {:.4f} Hz".format(
                ses, nazwa, opis,
                dt.datetime.fromtimestamp(ta, dt.timezone.utc).strftime("%H:%M:%S"),
                dt.datetime.fromtimestamp(tb, dt.timezone.utc).strftime("%H:%M:%S"),
                tb - ta, len(granice) - 1, f0))
            kand = []
            for kl, x in rx.items():
                if kl[0] == "SBAS":
                    continue
                pk = np.isfinite(x[m]).mean()
                e = el[(kl[0], kl[1])][m].median() if (kl[0], kl[1]) in el.columns else np.nan
                if pk >= POKR_REF and np.isfinite(e):
                    kand.append((e, pk, kl))
            najl = {}
            for e, pk, kl in kand:
                if (kl[0], kl[1]) not in najl or pk > najl[(kl[0], kl[1])][1]:
                    najl[(kl[0], kl[1])] = (e, pk, kl)
            refy = sorted(najl.values(), key=lambda v: -v[0])[:a.refy]
            if not refy:
                p("no reference satellite (coverage >= 95% + elevation from GSV) - skipping")
                continue
            warianty = [("ref{}".format(j + 1), r) for j, r in enumerate(refy)] + \
                [("bez_roznic", None)]
            pol = len(granice) // 2
            for wnaz, r in warianty:
                rk = r[2] if r is not None else None
                if rk not in pamiec:
                    syg, nsl = {}, 0
                    for kl, x in rx.items():
                        if rk is not None:
                            if (kl[0], kl[1]) == (rk[0], rk[1]):
                                continue
                            x = x - rx[rk]
                        y, ns = finesat(x, a.okno, a.stopien, a.slip)
                        nsl += ns
                        syg[kl] = pd.Series(y)
                    pamiec[rk] = (syg, nsl)
                syg, nsl = pamiec[rk]
                wyn, progi, fk = od.analizuj_okno(syg, idx, ta, tb, f0, granice,
                                                  a.pokrycie, 8)
                wA, _, fkA = od.analizuj_okno(syg, idx, granice[0], granice[pol], f0,
                                              granice[:pol + 1], a.pokrycie, 8)
                wB, _, fkB = od.analizuj_okno(syg, idx, granice[pol], granice[-1], f0,
                                              granice[pol:], a.pokrycie, 8)
                kAB = od.test_koherentny(wA, wB, fkA, a.K)
                kBA = od.test_koherentny(wB, wA, fkB, a.K)
                ry = od.test_rayleigha(wyn, fk, a.K)
                werd = "TAK" if (kAB and kBA and kAB["p_norm"] <= 0.01
                                 and kBA["p_norm"] <= 0.01) else "nie"
                ref_s = "{} (el {:.0f})".format(" ".join(r[2]), r[0]) if r else "-"
                top = sorted(wyn.items(), key=lambda kv: -kv[1]["snr"])[:5]
                p("\n[{}] reference: {}; signals in window {}; slips (total) {}".format(
                    wnaz, ref_s, len(wyn), nsl))
                if kAB and kBA:
                    p("  test 3: A->B S {:+.2f} p {:.2g}; B->A S {:+.2f} p {:.2g}  => {}".format(
                        kAB["S"], kAB["p_norm"], kBA["S"], kBA["p_norm"], werd))
                    p("  selected on A: " + ", ".join(" ".join(x) for x in kAB["sel"]))
                else:
                    p("  test 3: too few signals (< 3 common in the halves)  => no")
                if ry:
                    p("  Rayleigh K={}: R {:.2f}, emp. p {:.3f} (R close to 1 with similar A "
                      "= suspicion that the reference responds)".format(ry["K"], ry["R"], ry["p_emp"]))
                for kl, w in top:
                    A = w["A"]
                    p("    {:<20} SNR {:5.1f} dB  p_wl {:.2f}  A {:5.2f} mm  peak {:.2f}  "
                      "cov. {:.0%}{}".format(" ".join(kl), w["snr"], w["p_wl"], A,
                                              w["szczyt"], w["pk"],
                                              "  > 99%" if w["snr"] > progi[1] else
                                              ("  > 95%" if w["snr"] > progi[0] else "")))
                wiersze.append([ses, nazwa, opis, wnaz, ref_s, round(tb - ta),
                                len(granice) - 1, len(wyn),
                                "{:+.2f}".format(kAB["S"]) if kAB else "",
                                "{:.3g}".format(kAB["p_norm"]) if kAB else "",
                                "{:+.2f}".format(kBA["S"]) if kBA else "",
                                "{:.3g}".format(kBA["p_norm"]) if kBA else "",
                                "{:.2f}".format(ry["R"]) if ry else "",
                                "{:.3f}".format(ry["p_emp"]) if ry else "", werd,
                                "; ".join("{} {:.1f}dB {:.2f}mm".format(" ".join(kl), w["snr"], w["A"])
                                          for kl, w in top[:3])])
                if opis == "oddech" and wnaz == "ref1" and wyn:
                    wykres(ses, nazwa, wyn, granice, a.wyniki, ref_s)
    with open(os.path.join(a.wyniki, "wyniki.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["sesja", "zadanie", "rodzaj", "wariant", "odniesienie", "okno_s", "cykli",
                    "n_syg", "S_AB", "p_AB_norm", "S_BA", "p_BA_norm", "R_rayl", "p_rayl_emp",
                    "werdykt", "top3"])
        w.writerows(wiersze)
    p("\n" + "#" * 90 + "\nSUMMARY (test 3 verdict)\n" + "#" * 90)
    tab = defaultdict(dict)
    for r in wiersze:
        tab[(r[0], r[1], r[2])][r[3]] = r[14]
    war = ["ref{}".format(j + 1) for j in range(a.refy)] + ["bez_roznic"]
    p("AGREE = YES for >= 2 of {} references (main FineSat verdict). A single reference\n"
      "transfers its noise to ALL differences -> a single YES can be false (synthetic\n"
      "test 02.11); YES only at ref1 = the reference itself probably responds.".format(a.refy))
    p("{:<8}{:<26}{:<22}".format("session", "task", "kind") +
      "".join("{:>11}".format(x) for x in war) + "{:>10}".format("AGREE"))
    for (s, z, o), d in tab.items():
        n_tak = sum(d.get("ref{}".format(j + 1)) == "TAK" for j in range(a.refy))
        p("{:<8}{:<26}{:<22}".format(s, z, o) + "".join("{:>11}".format(d.get(x, "-"))
                                                       for x in war)
          + "{:>10}".format("TAK" if n_tak >= 2 else "nie"))
    rap.close()
    print("\nreport: " + os.path.join(a.wyniki, "raport.txt"))


def wykres(ses, nazwa, wyn, granice, kat, ref_s):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    top = sorted(wyn.items(), key=lambda kv: -kv[1]["snr"])[:3]
    fig, ax = plt.subplots(1, 2, figsize=(12, 3.6), gridspec_kw={"width_ratios": [1, 2]})
    x = (np.arange(8) + 0.5) / 8
    ax[0].axvspan(0, 0.5, color="#2ca02c", alpha=0.12, lw=0)
    for kl, w in top:
        mm = np.array([v[0] for v in w["fold"]])
        ee = np.array([v[1] for v in w["fold"]])
        ax[0].errorbar(x, mm - np.nanmean(mm), yerr=ee, marker=".", capsize=2, lw=1,
                       label="{} ({:.1f} dB)".format(" ".join(kl), w["snr"]))
    ax[0].set_xlabel("cycle phase (green = WDECH)")
    ax[0].set_ylabel("phase residual [mm]")
    ax[0].legend(fontsize=7)
    ax[0].grid(alpha=0.3)
    t0 = granice[0]
    for j, (kl, w) in enumerate(top[:2]):
        ax[1].plot((w["t"] - t0), w["x"] + 6 * j, lw=0.7, label=" ".join(kl))
    for g in granice:
        ax[1].axvline(g - t0, color="#2ca02c", lw=0.4, alpha=0.5)
    ax[1].set_xlabel("time from window start [s]; vertical = WDECH")
    ax[1].set_ylabel("residual [mm] (offset)")
    ax[1].legend(fontsize=7)
    ax[1].grid(alpha=0.3)
    fig.suptitle("{} {} - FineSat, reference {}".format(ses, nazwa, ref_s), fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(kat, "{}_{}.png".format(ses, nazwa.replace(" ", "_")
                                                     .replace("@", ""))), dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
