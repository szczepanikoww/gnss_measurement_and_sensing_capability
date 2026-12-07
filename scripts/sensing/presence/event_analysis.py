import argparse
import csv
import datetime as dt
import glob
import os
import statistics
import sys
from collections import defaultdict
import paths

LC_SYS = {"GP": "GPS", "GL": "GLO", "GA": "GAL", "GB": "BDS", "GQ": "QZSS"}
PX_SYS = {"1": "GPS", "2": "SBAS", "3": "GLO", "4": "QZSS",
          "5": "BDS", "6": "GAL", "7": "NavIC"}
ZDARZENIA = ("PRZED", "LINIA")
SPOCZYNEK = ("SPOCZYNEK", "PUSTKA")
KOLOR = {"PRZED": "#d62728", "LINIA": "#ff7f0e"}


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


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def czytaj_zdarzenia(path):
    out = []
    with open(path) as fh:
        for r in csv.DictReader(fh):
            t0 = dt.datetime.strptime(r["start_utc"], "%Y-%m-%d %H:%M:%S.%f")
            t1 = dt.datetime.strptime(r["koniec_utc"], "%Y-%m-%d %H:%M:%S.%f")
            out.append({"etap": r["etap"], "powt": r["powt"], "stan": r["stan"],
                        "t0": t0.replace(tzinfo=dt.timezone.utc).timestamp(),
                        "t1": t1.replace(tzinfo=dt.timezone.utc).timestamp()})
    return out


def czytaj_lc29h(path, data_utc):
    dzien = dt.datetime(data_utc.year, data_utc.month, data_utc.day,
                        tzinfo=dt.timezone.utc).timestamp()
    t = None
    obs = defaultdict(list)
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
            hms = f[1]
            if len(hms) >= 6:
                t = dzien + int(hms[0:2]) * 3600 + int(hms[2:4]) * 60 + float(hms[4:])
            continue
        if typ != "GSV" or t is None:
            continue
        system = LC_SYS.get(f[0][:2], f[0][:2])
        dane = f[4:]
        syg = ""
        if len(dane) % 4 == 1:
            syg = "sig" + dane[-1]
            dane = dane[:-1]
        for i in range(0, len(dane) - 3, 4):
            prn, _, _, cn = dane[i:i + 4]
            cn = num(cn)
            if prn and cn is not None and cn > 0:
                obs[(system, prn, syg)].append((t, cn))
    return obs


def czytaj_pixel(path):
    kol = None
    obs = defaultdict(list)
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if line.startswith("# Raw,"):
                kol = line[2:].split(",")
                continue
            if kol is None or not line.startswith("Raw,"):
                continue
            f = dict(zip(kol, line.split(",")))
            t = num(f.get("utcTimeMillis"))
            cn = num(f.get("Cn0DbHz"))
            fr = num(f.get("CarrierFrequencyHz"))
            if t is None or cn is None or cn <= 0:
                continue
            syg = "{:.0f}MHz".format(fr / 1e6) if fr else "?"
            system = PX_SYS.get(f.get("ConstellationType"), f.get("ConstellationType"))
            obs[(system, f.get("Svid"), syg)].append((t / 1000.0, cn))
    if kol is None:
        print("WARNING: no '# Raw,' header in {}".format(path))
    return obs


def w_przedziale(seria, t0, t1, marg):
    return [cn for t, cn in seria if t0 + marg <= t <= t1 - marg]


def analiza(nazwa, obs, zd, marg, prog, out):
    p = out.write
    p("\n" + "=" * 92 + "\n{}\n".format(nazwa) + "=" * 92 + "\n")
    if not obs:
        p("no data\n")
        return {}
    t_min = min(z["t0"] for z in zd)
    t_max = max(z["t1"] for z in zd)
    wyniki = {}
    for klucz, seria in obs.items():
        seria = [(t, c) for t, c in seria if t_min <= t <= t_max]
        if len(seria) < 0.3 * (t_max - t_min):
            continue
        per_stan = defaultdict(list)
        for i, z in enumerate(zd):
            if z["stan"] not in ZDARZENIA:
                continue
            w_zd = w_przedziale(seria, z["t0"], z["t1"], marg)
            baza = []
            for j in (i - 1, i + 1):
                if 0 <= j < len(zd) and zd[j]["stan"] in SPOCZYNEK:
                    baza += w_przedziale(seria, zd[j]["t0"], zd[j]["t1"], marg)
            if not baza:
                continue
            mb = statistics.median(baza)
            if w_zd:
                d = statistics.median(w_zd) - mb
                zanik = False
            else:
                d, zanik = None, True
            per_stan[z["stan"]].append((d, zanik, mb))
        if per_stan:
            wyniki[klucz] = per_stan

    p("delta = median C/N0 in the event - median in neighbouring rests [dB]; "
      "drop: delta <= -{} dB or fade\n\n".format(prog))
    p("{:<5}{:>5} {:<8}{:>8} | {:>6}{:>9}{:>10} | {:>6}{:>9}{:>10}\n".format(
        "sys", "PRN", "sygnal", "base", "PRZED", "med.d", "drops", "LINIA", "med.d", "drops"))

    def opis(lst):
        if not lst:
            return ("-", "-", "-")
        ds = [d for d, z, _ in lst if d is not None]
        sp = sum(1 for d, z, _ in lst if z or (d is not None and d <= -prog))
        return (str(len(lst)),
                "{:+.1f}".format(statistics.median(ds)) if ds else "zanik",
                "{}/{}".format(sp, len(lst)))

    def klucz_sort(kv):
        lst = kv[1].get("PRZED", [])
        ds = [d for d, z, _ in lst if d is not None]
        return statistics.median(ds) if ds else (-99 if lst else 99)

    for (system, prn, syg), ps in sorted(wyniki.items(), key=klucz_sort):
        bazy = [mb for st in ps.values() for _, _, mb in st]
        a, b = opis(ps.get("PRZED")), opis(ps.get("LINIA"))
        p("{:<5}{:>5} {:<8}{:>8.1f} | {:>6}{:>9}{:>10} | {:>6}{:>9}{:>10}\n".format(
            system, prn, syg, statistics.median(bazy), *a, *b))

    for stan in ZDARZENIA:
        n_powt = sum(1 for z in zd if z["stan"] == stan)
        if not n_powt:
            continue
        trafione = 0
        idx = [i for i, z in enumerate(zd) if z["stan"] == stan]
        for k in range(n_powt):
            hit = False
            for ps in wyniki.values():
                lst = ps.get(stan, [])
                if k < len(lst):
                    d, zan, _ = lst[k]
                    if zan or (d is not None and d <= -prog):
                        hit = True
            trafione += hit
        p("\n{}: repetitions with a drop on >= 1 signal: {}/{}".format(stan, trafione, n_powt))
    p("\n")
    return wyniki


def wykres(nazwa, obs, zd, wyniki, plik, ile):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("no matplotlib - skipping the plot")
        return
    if not wyniki:
        return

    def mediana_d(ps):
        ds = [d for d, z, _ in ps.get("PRZED", []) if d is not None]
        return statistics.median(ds) if ds else 0
    klucze = sorted(wyniki, key=lambda k: mediana_d(wyniki[k]))[:ile]
    t_ref = min(z["t0"] for z in zd)
    fig, axes = plt.subplots(len(klucze), 1, figsize=(12, 1.6 * len(klucze) + 1),
                             sharex=True, squeeze=False)
    for ax, k in zip(axes[:, 0], klucze):
        for z in zd:
            if z["stan"] in KOLOR:
                ax.axvspan((z["t0"] - t_ref) / 60, (z["t1"] - t_ref) / 60,
                           color=KOLOR[z["stan"]], alpha=0.18, lw=0)
        ser = sorted(obs[k])
        ax.plot([(t - t_ref) / 60 for t, _ in ser], [c for _, c in ser],
                lw=0.8, color="#1f3b73", marker=".", ms=2)
        ax.set_ylabel("{} {}\n{}".format(*k), fontsize=8, rotation=0,
                      ha="right", va="center")
        ax.tick_params(labelsize=7)
        ax.grid(alpha=0.3)
    axes[-1, 0].set_xlabel("time from protocol start [min]")
    fig.suptitle("{} - C/N0 [dB-Hz]; red background = PRZED, orange = LINIA".format(nazwa),
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(plik, dpi=110)
    plt.close(fig)
    print("plot: " + plik)


def main():
    ap = argparse.ArgumentParser(description="Event analysis in C/N0")
    ap.add_argument("katalog", nargs="?", default=".")
    ap.add_argument("--pixel", help="GnssLogger .txt file (default pixel/*.txt)")
    ap.add_argument("--margines", type=float, default=3.0,
                    help="seconds to trim at the start and end of each interval (3)")
    ap.add_argument("--prog", type=float, default=2.0, help="drop threshold in dB (2)")
    ap.add_argument("--ile", type=int, default=10, help="number of signals in the plot (10)")
    a = ap.parse_args()

    k = a.katalog
    zd_plik = os.path.join(k, "zdarzenia.csv")
    if not os.path.exists(zd_plik):
        sys.exit("Missing " + zd_plik)
    zd = czytaj_zdarzenia(zd_plik)
    data = dt.datetime.fromtimestamp(zd[0]["t0"], dt.timezone.utc)

    px = a.pixel
    if px is None:
        kand = [f for f in glob.glob(os.path.join(k, "pixel", "*.txt"))
                if not f.endswith("_rnx_data.txt")]
        if len(kand) == 1:
            px = kand[0]
        elif len(kand) > 1:
            print("Several Pixel files - choose one with --pixel:\n  " + "\n  ".join(kand))
    elif not os.path.isabs(px) and not os.path.exists(px):
        px = os.path.join(k, px)

    with open(os.path.join(paths.sesja(k), "analiza.txt"), "w") as out:
        class Tee:
            def write(self, s):
                sys.stdout.write(s)
                out.write(s)
        tee = Tee()
        tee.write("Events: {} intervals, from {} UTC\n".format(
            len(zd), data.strftime("%Y-%m-%d %H:%M:%S")))

        lc = czytaj_lc29h(os.path.join(k, "raw.bin"), data)
        w_lc = analiza("LC29H (C/N0 z GSV, krok 1 dB)", lc, zd, a.margines, a.prog, tee)
        wykres("LC29H", lc, zd, w_lc, os.path.join(paths.sesja(k), "analiza_lc29h.png"), a.ile)

        if px:
            pxo = czytaj_pixel(px)
            w_px = analiza("Pixel 8 Pro ({})".format(os.path.basename(px)), pxo, zd,
                           a.margines, a.prog, tee)
            wykres("Pixel 8 Pro", pxo, zd, w_px, os.path.join(paths.sesja(k), "analiza_pixel.png"), a.ile)
        else:
            tee.write("\nPixel: no file - skipped\n")
    print("\ntable: " + os.path.join(paths.sesja(k), "analiza.txt"))


if __name__ == "__main__":
    main()
