import argparse
import datetime as dt
import math
import os
import sys

import numpy as np
import paths

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from event_analysis import czytaj_zdarzenia, czytaj_lc29h, czytaj_pixel
from zebra import siatka

ZDARZENIE = {"kontrola": "PRZED", "negatyw": "BOK10", "odl10": "O10", "odl15": "O15",
             "czas10": "O10", "czas5": "O10", "czas3": "O10", "czas1": "O10"}
KOLEJNOSC = ["kontrola", "negatyw", "odl10", "odl15", "czas10", "czas5", "czas3", "czas1"]
TLO = ("tlo_start", "tlo_koniec", "tlo_srodek")
CLIP = 15.0
FA_CEL = 0.05

LC = "LC29H"
PX = "Pixel 8 Pro"

LC_PASMO = {("GPS", "sig1"): "L1", ("GPS", "sig8"): "L5",
            ("GAL", "sig7"): "L1", ("GAL", "sig1"): "L5",
            ("BDS", "sig1"): "L1", ("BDS", "sig5"): "L5",
            ("GLO", "sig1"): "L1", ("GLO", ""): "L1"}
SYSTEMY = ("GPS", "GAL", "BDS", "GLO")

WARIANTY = [("wlasny", "each device its own M best"),
            ("A_LC", "selection by LC29H, common signals, evaluation on both"),
            ("B_PX", "selection by Pixel, common signals, evaluation on both"),
            ("C_oba", "selection by the worse of two deltas, common signals")]


def okno(y, idx, a, b):
    w = y[(idx >= a) & (idx <= b)]
    return w[~np.isnan(w)]


def delta(y, idx, t0, t1, sasiedzi, marg):
    baza = []
    for s0, s1 in sasiedzi:
        if s1 <= t0 + 0.5:
            s0 = max(s0, t0 - 30)
        else:
            s1 = min(s1, t1 + 30)
        baza.append(okno(y, idx, s0 + marg, s1 - marg))
    baza = np.concatenate(baza) if baza else np.array([])
    if len(baza) < 5:
        return None
    mb = np.median(baza)
    if t1 - t0 >= 9.5:
        w = okno(y, idx, t0 + marg, t1 - marg)
        v = np.median(w) if len(w) else None
    else:
        w = okno(y, idx, t0 - 1, t1 + 1)
        v = np.min(w) if len(w) else None
    if v is None:
        return -CLIP
    return float(np.clip(v - mb, -CLIP, CLIP))


def zdarzenia_a(zd):
    out = []
    for i, z in enumerate(zd):
        st = ZDARZENIE.get(z["etap"])
        if st is None or z["stan"] != st:
            continue
        sas = [(zd[j]["t0"], zd[j]["t1"]) for j in (i - 1, i + 1)
               if 0 <= j < len(zd) and zd[j]["stan"] != st]
        out.append((z["etap"], z["t0"], z["t1"], sas))
    return out


def pseudo(zd, dl, rest, krok):
    out = []
    for z in zd:
        if z["etap"] not in TLO:
            continue
        c = z["t0"] + rest
        while c + dl + rest <= z["t1"]:
            out.append((c, c + dl, [(c - rest, c), (c + dl, c + dl + rest)]))
            c += krok
    return out


def wynik(syg, idx, t0, t1, sas, marg):
    ds = [delta(y, idx, t0, t1, sas, marg) for y in syg]
    ds = [d for d in ds if d is not None]
    return float(np.mean(ds)) if ds else None


def wilson(x, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = x / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, c - h), min(1.0, c + h))


def auc(zd_w, tlo_w):
    if not zd_w or not tlo_w:
        return float("nan")
    e = np.array(zd_w)[:, None]
    b = np.array(tlo_w)[None, :]
    return float(np.mean(e < b) + 0.5 * np.mean(e == b))


def metryki(L, ze, tl):
    if len(tl) < 10 or not ze:
        return None
    prog = float(np.percentile(tl, 100 * FA_CEL))
    x = sum(1 for w in ze if w <= prog)
    lo, hi = wilson(x, len(ze))
    return {"L": L, "med": float(np.median(ze)), "prog": prog, "x": x, "n": len(ze),
            "lo": lo, "hi": hi, "fa": float(np.mean(np.array(tl) <= prog)),
            "auc": auc(ze, tl), "ntl": len(tl), "ze": ze, "tl": tl}


def ocen(U, klucze, zd, a):
    syg = [U["syg"][k]["y"] for k in klucze]
    idx = U["idx"]
    out = {}
    if not syg:
        return out
    cache = {}
    for etap in KOLEJNOSC:
        ev = [e for e in U["zda"] if e[0] == etap]
        if not ev:
            continue
        L = round(float(np.median([e[2] - e[1] for e in ev])))
        rest = 30 if L >= 30 else 20
        ze = [wynik(syg, idx, e[1], e[2], e[3], a.margines) for e in ev]
        ze = [w for w in ze if w is not None]
        if (L, rest) not in cache:
            tl = [wynik(syg, idx, q[0], q[1], q[2], a.margines)
                  for q in pseudo(zd, L, rest, a.krok)]
            cache[(L, rest)] = [w for w in tl if w is not None]
        out[etap] = metryki(L, ze, cache[(L, rest)])
    return out


def px_pasmo(syg):
    try:
        f = int(str(syg).replace("MHz", ""))
    except ValueError:
        return None
    if 1170 <= f <= 1180:
        return "L5"
    if 1555 <= f <= 1610:
        return "L1"
    return None


def klucz_wsp(urz, k):
    system, prn, syg = k
    if system not in SYSTEMY:
        return None
    try:
        n = int(prn)
    except (TypeError, ValueError):
        return None
    if urz == LC:
        pas = LC_PASMO.get((system, syg))
        if system == "GLO":
            n = n - 64 if 65 <= n <= 96 else None
        elif system == "GPS" and n > 32:
            n = None
    else:
        pas = px_pasmo(syg)
        if system == "GLO" and not 1 <= n <= 24:
            n = None
    if pas is None or n is None:
        return None
    return (system, n, pas)


def maska_tla(idx, zd, etapy, marg):
    m = np.zeros(len(idx), bool)
    for z in zd:
        if z["etap"] in etapy:
            m |= (idx >= z["t0"] + marg) & (idx <= z["t1"] - marg)
    return m


def przygotuj(nazwa, obs, zd, a):
    t0 = min(z["t0"] for z in zd)
    t1 = max(z["t1"] for z in zd)
    idx, siat = siatka(obs, t0, t1, 0.2)
    zda = zdarzenia_a(zd)
    kontr = [e for e in zda if e[0] == "kontrola"]
    m_all = maska_tla(idx, zd, TLO, a.margines)
    m_s = maska_tla(idx, zd, TLO[:1], a.margines)
    m_k = maska_tla(idx, zd, TLO[1:], a.margines)

    def ob(y, m):
        return float(np.mean(~np.isnan(y[m]))) if m.any() else float("nan")

    syg = {}
    for k, s in siat.items():
        y = s.to_numpy()
        ds = [delta(y, idx, e[1], e[2], e[3], a.margines) for e in kontr]
        ds = [d for d in ds if d is not None]
        syg[k] = {"y": y, "n": len(ds), "d": float(np.median(ds)) if ds else float("nan"),
                  "ok_k": bool(kontr) and len(ds) >= min(6, len(kontr)),
                  "ob": ob(y, m_all), "ob_s": ob(y, m_s), "ob_k": ob(y, m_k),
                  "wsp": klucz_wsp(nazwa, k)}
    U = {"nazwa": nazwa, "idx": idx, "zda": zda, "syg": syg, "kontr": len(kontr),
         "tlo_s": int(m_all.sum())}
    U["wlasne"] = [k for _, k in sorted((s["d"], k) for k, s in syg.items()
                                        if dopuszczony(s, a.obecnosc))]
    return U


def dopuszczony(s, prog):
    if not s["ok_k"]:
        return False
    return np.isnan(s["ob"]) or s["ob"] >= prog


def wybory(U, a):
    wyb = {"wlasny": {n: u["wlasne"] for n, u in U.items()}}
    pary = []
    if LC in U and PX in U:
        mapa = {}
        for n in (LC, PX):
            mapa[n] = {s["wsp"]: k for k, s in U[n]["syg"].items()
                       if s["wsp"] and dopuszczony(s, a.obecnosc)}
        for w in sorted(set(mapa[LC]) & set(mapa[PX])):
            kl, kp = mapa[LC][w], mapa[PX][w]
            pary.append((w, kl, kp, U[LC]["syg"][kl]["d"], U[PX]["syg"][kp]["d"]))
        for war, klucz in (("A_LC", lambda r: r[3]), ("B_PX", lambda r: r[4]),
                           ("C_oba", lambda r: max(r[3], r[4]))):
            r = sorted(pary, key=klucz)
            wyb[war] = {LC: [x[1] for x in r], PX: [x[2] for x in r]}
    return wyb, pary


def nazwa_k(k):
    return " ".join(str(x) for x in k)


def proc(x):
    return "  -" if np.isnan(x) else "{:3.0f}".format(100 * x)


def drukuj_ranking(U, a, p):
    p("\n" + "=" * 110 + "\n{} - ranking on the PRZED control\n".format(U["nazwa"]) + "=" * 110 + "\n")
    if not U["kontr"]:
        p("no stage kontrola\n")
        return
    if U["tlo_s"] == 0:
        p("WARNING: no segments {} in zdarzenia.csv - presence filter does NOT work\n".format(
            " / ".join(TLO)))
    rank = sorted((s["d"], k) for k, s in U["syg"].items() if s["ok_k"])
    dop = sum(1 for s in U["syg"].values() if dopuszczony(s, a.obecnosc))
    p("Signals with control in >= {} reps: {}; admitted (presence in background >= {:.0f}%): {}\n".format(
        min(6, U["kontr"]), len(rank), 100 * a.obecnosc, dop))
    p("Presence = % of seconds with a measurement in the background: whole (tlo_start / tlo_koniec). "
      "'*' = used in the own variant.\n\n")
    p("  {:<22}{:>9}{:>6} {:>10}{:>11}  {:<14}{}\n".format(
        "signal", "delta", "powt", "presence", "(st/kon)", "common", "status"))
    uzyte = set(U["wlasne"][:a.m])
    for d, k in rank[:12]:
        s = U["syg"][k]
        st = "*" if k in uzyte else ("odrzucony: obecnosc" if not dopuszczony(s, a.obecnosc) else "")
        p("  {:<22}{:>+8.1f} {:>6} {:>9}%  ({}/{})   {:<14}{}\n".format(
            nazwa_k(k), d, s["n"], proc(s["ob"]), proc(s["ob_s"]), proc(s["ob_k"]),
            nazwa_k(s["wsp"]) if s["wsp"] else "-", st))
    if dop < a.m:
        p("WARNING: fewer than M = {} admitted - mean over fewer signals\n".format(a.m))


def drukuj_wspolne(U, pary, a, p):
    p("\n" + "=" * 110 + "\nCommon signals (same satellite and band, admitted on both)\n" + "=" * 110 + "\n")
    nieznane = sorted({(k[0], k[2]) for k in U[LC]["syg"]
                       if k[0] in SYSTEMY and (k[0], k[2]) not in LC_PASMO})
    p("LC29H signals without an assigned band: {}\n".format(
        ", ".join("{} {}".format(*x) for x in nieznane) if nieznane
        else "none (the LC_PASMO table covers everything)"))
    for pas in ("L1", "L5"):
        p("  band {}: {} pairs\n".format(pas, sum(1 for r in pary if r[0][2] == pas)))
    p("\nBest by C_oba (the worse of two deltas):\n")
    p("  {:<14}{:<22}{:<22}{:>8}{:>8}\n".format("common", "LC29H", "Pixel", "d_LC", "d_PX"))
    for w, kl, kp, dl, dp in sorted(pary, key=lambda r: max(r[3], r[4]))[:10]:
        p("  {:<14}{:<22}{:<22}{:>+8.1f}{:>+8.1f}\n".format(nazwa_k(w), nazwa_k(kl),
                                                         nazwa_k(kp), dl, dp))


def komorka(m):
    if m is None:
        return "{:^42}".format("-")
    return "{:>7.1f}{:>7.1f}{:>6}{:>10}{:>5.0f}%{:>6.2f}".format(
        m["med"], m["prog"], "{}/{}".format(m["x"], m["n"]),
        "{:.0f}-{:.0f}%".format(100 * m["lo"], 100 * m["hi"]), 100 * m["fa"], m["auc"])


def drukuj_wariant(war, opis, wyb, res, U, a, p):
    p("\n" + "=" * 110 + "\nVariant {} - {} (M = {})\n".format(war, opis, a.m) + "=" * 110 + "\n")
    for n in U:
        kl = wyb[war][n][:a.m]
        p("  {:<12} {}\n".format(n + ":", ", ".join(
            "{} ({:+.1f})".format(nazwa_k(k), U[n]["syg"][k]["d"]) for k in kl) or "brak sygnalow"))
    p("\n{:<9}{:<7}{:>5}".format("etap", "stan", "L[s]"))
    for n in U:
        p(" | {:^42}".format(n))
    p("\n{:<21}".format(""))
    for _ in U:
        p(" | {:>7}{:>7}{:>6}{:>10}{:>6}{:>6}".format("med", "thr", "det", "95% CI", "FA", "AUC"))
    p("\n")
    for etap in KOLEJNOSC:
        ms = [res[(war, n, a.m)].get(etap) for n in U]
        L = next((m["L"] for m in ms if m), None)
        if L is None and all(etap not in res[(war, n, a.m)] for n in U):
            continue
        p("{:<9}{:<7}{:>5}".format(etap, ZDARZENIE[etap], L if L is not None else "-"))
        for m in ms:
            p(" | " + komorka(m))
        p("\n")


def drukuj_zbiorczo(wyb, res, U, a, p):
    kol = [(war, n) for war, _ in WARIANTY if war in wyb for n in U]
    skrot = {LC: "LC", PX: "PX"}

    def naglowek(szer):
        p("{:<9}".format("etap") + "".join(
            "{:>{}}".format("{}/{}".format(w, skrot[n]), szer) for w, n in kol) + "\n")

    p("\n" + "=" * 110 + "\nPooled - AUC at M = {} (0.5 = coin toss, 1 = perfect)\n".format(a.m)
      + "=" * 110 + "\n")
    naglowek(10)
    for etap in KOLEJNOSC:
        p("{:<9}".format(etap))
        for w, n in kol:
            m = res[(w, n, a.m)].get(etap)
            p("{:>10}".format("{:.2f}".format(m["auc"]) if m else "-"))
        p("\n")

    p("\nRobustness - AUC x 100 for M = 1 / 3 / 5:\n")
    naglowek(12)
    for etap in KOLEJNOSC:
        p("{:<9}".format(etap))
        for w, n in kol:
            cz = []
            for M in (1, 3, 5):
                m = res[(w, n, M)].get(etap)
                cz.append("{:.0f}".format(100 * m["auc"]) if m else "-")
            p("{:>12}".format("/".join(cz)))
        p("\n")
    p("\nNote: 'kontrola' was used to select the signals - the result is inflated by definition. "
      "'negatyw' (person outside the cone) should give AUC about 0.5.\n")


def rysuj_roc(wyb, res, U, a, plik):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    wiersze = [w for w in ("wlasny", "C_oba") if w in wyb]
    fig, axes = plt.subplots(len(wiersze), len(U), figsize=(6 * len(U), 5 * len(wiersze)),
                             squeeze=False)
    kol = plt.get_cmap("tab10")
    for i, war in enumerate(wiersze):
        for j, n in enumerate(U):
            ax = axes[i][j]
            for etap, m in res[(war, n, a.m)].items():
                if etap == "kontrola" or m is None:
                    continue
                ze, tl = np.array(m["ze"]), np.array(m["tl"])
                progi = np.sort(np.unique(np.concatenate([ze, tl, [-CLIP - 1, CLIP + 1]])))
                ax.step([np.mean(tl <= t) for t in progi], [np.mean(ze <= t) for t in progi],
                        where="post", color=kol(KOLEJNOSC.index(etap)),
                        ls=":" if etap == "negatyw" else "-",
                        label="{} (AUC {:.2f})".format(etap, m["auc"]))
            ax.plot([0, 1], [0, 1], ":", color="grey", lw=0.8)
            ax.axvline(FA_CEL, color="grey", lw=0.6, ls="--")
            ax.set_xlim(-0.02, 1.02)
            ax.set_ylim(-0.02, 1.02)
            ax.set_xlabel("false-alarm rate (background)")
            ax.set_ylabel("detection rate")
            ax.set_title("{} - variant {}, M = {}, presence >= {:.0f}%".format(
                n, war, a.m, 100 * a.obecnosc), fontsize=10)
            ax.grid(alpha=0.3)
            ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(plik, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="Detections vs false alarms - protocol a (v3.1)")
    ap.add_argument("katalog")
    ap.add_argument("--pixel")
    ap.add_argument("--m", type=int, default=3, help="how many best signals to average (3)")
    ap.add_argument("--obecnosc", type=float, default=0.9,
                    help="min. presence of the signal in the background, 0-1 (0.9; 0 = no filter)")
    ap.add_argument("--margines", type=float, default=3.0, help="transition margin [s] (3)")
    ap.add_argument("--krok", type=float, default=5.0, help="step of background pseudo-events [s] (5)")
    a = ap.parse_args()

    k = a.katalog
    zd = czytaj_zdarzenia(os.path.join(k, "zdarzenia.csv"))
    data = dt.datetime.fromtimestamp(zd[0]["t0"], dt.timezone.utc)
    print("LC29H: reading raw.bin ...")
    U = {LC: przygotuj(LC, czytaj_lc29h(os.path.join(k, "raw.bin"), data), zd, a)}
    if a.pixel:
        print("Pixel: reading log (large file - may take about a minute) ...")
        U[PX] = przygotuj(PX, czytaj_pixel(a.pixel), zd, a)

    wyb, pary = wybory(U, a)
    Ms = sorted({1, 3, 5, a.m})
    print("computing variants ...")
    res = {(war, n, M): ocen(U[n], wyb[war][n][:M], zd, a)
           for war in wyb for n in U for M in Ms}

    with open(os.path.join(paths.sesja(k), "tabela_a_v3.txt"), "w") as out:
        def p(s):
            sys.stdout.write(s)
            out.write(s)
        p("Session {}; tabela_a v3.1: M = {}, presence in background >= {:.0f}%, margin {:g} s, "
          "background step {:g} s, FA target {:.0f}%\n".format(
              os.path.basename(os.path.normpath(k)), a.m, 100 * a.obecnosc, a.margines,
              a.krok, 100 * FA_CEL))
        for u in U.values():
            drukuj_ranking(u, a, p)
        if pary or PX in U:
            drukuj_wspolne(U, pary, a, p)
        for war, opis in WARIANTY:
            if war in wyb:
                drukuj_wariant(war, opis, wyb, res, U, a, p)
        drukuj_zbiorczo(wyb, res, U, a, p)

    plik = os.path.join(paths.sesja(k), "roc_a_v3.png")
    rysuj_roc(wyb, res, U, a, plik)
    print("\nplot: " + plik + "\ntable: " + os.path.join(paths.sesja(k), "tabela_a_v3.txt"))


if __name__ == "__main__":
    main()
