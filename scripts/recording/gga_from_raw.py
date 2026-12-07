import argparse
import collections
import csv
import os
import re
import sys

GGA_RE = re.compile(rb"\$(G[A-Z]GGA),([^*\r\n$]*)\*([0-9A-Fa-f]{2})")
NAGLOWEK = ["t_rel_s", "utc", "quality", "numsv", "hdop", "age_s", "stacja", "lat", "ns", "lon", "ew", "alt_m"]
QUALITY = {"0": "brak fixa", "1": "SPP", "2": "DGPS/SBAS", "3": "PPS", "4": "RTK FIXED", "5": "RTK FLOAT",
           "6": "dead reckoning"}


def suma_ok(nazwa, pola, cs):
    c = 0
    for b in nazwa + b"," + pola:
        c ^= b
    return c == int(cs, 16)


def sek_utc(s):
    try:
        return int(s[0:2]) * 3600 + int(s[2:4]) * 60 + float(s[4:])
    except (ValueError, IndexError):
        return None


def czytaj(path):
    dane = open(path, "rb").read()
    rows, zle = [], 0
    for m in GGA_RE.finditer(dane):
        if not suma_ok(m.group(1), m.group(2), m.group(3)):
            zle += 1
            continue
        f = m.group(2).decode("ascii", "replace").split(",")
        if len(f) < 14:
            continue
        rows.append(dict(utc=f[0], lat=f[1], ns=f[2], lon=f[3], ew=f[4], quality=f[5], numsv=f[6], hdop=f[7],
                         alt=f[8], age=f[12], statid=f[13]))
    return rows, zle


def czasy_wzgledne(rows):
    out, t0, prev, doba = [], None, None, 0.0
    for r in rows:
        s = sek_utc(r["utc"])
        if s is None:
            out.append(None)
            continue
        if prev is not None and s + doba < prev - 43200:
            doba += 86400.0
        s += doba
        if t0 is None:
            t0 = s
        prev = s
        out.append(s - t0)
    return out


def zapisz(rows, path):
    tr = czasy_wzgledne(rows)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(NAGLOWEK) + "\n")
        for t, g in zip(tr, rows):
            f.write("{},{},{},{},{},{},{},{},{},{},{},{}\n".format(
                "" if t is None else "{:.1f}".format(t), g["utc"], g["quality"], g["numsv"], g["hdop"],
                g["age"], g["statid"], g["lat"], g["ns"], g["lon"], g["ew"], g["alt"]))


def regresja(nowy, stary):
    def klucze(p):
        with open(p, encoding="utf-8") as f:
            return [(r["utc"], r["quality"], r["lat"], r["lon"]) for r in csv.DictReader(f)]
    a, b = klucze(nowy), klucze(stary)
    wsp = sum((collections.Counter(a) & collections.Counter(b)).values())
    return len(a), len(b), wsp


def main():
    ap = argparse.ArgumentParser(description="gga.csv from raw.bin (LC29H)")
    ap.add_argument("katalogi", nargs="+", help="session directories with raw.bin")
    a = ap.parse_args()
    bledy = 0
    for k in a.katalogi:
        raw = os.path.join(k, "raw.bin")
        print("=" * 80 + "\n" + k)
        if not os.path.isfile(raw):
            print("  NO raw.bin - skipping")
            bledy += 1
            continue
        rows, zle = czytaj(raw)
        if not rows:
            print(f"  no GGA sentences in raw.bin (bad checksums: {zle})")
            bledy += 1
            continue
        stary = os.path.join(k, "gga.csv")
        cel = os.path.join(k, "gga_z_raw.csv") if os.path.exists(stary) else stary
        zapisz(rows, cel)
        q = collections.Counter(r["quality"] for r in rows)
        tr = [t for t in czasy_wzgledne(rows) if t is not None]
        print(f"  written: {cel}")
        print(f"  GGA sentences: {len(rows)} (bad checksums: {zle}); from {rows[0]['utc']} to {rows[-1]['utc']} UTC "
              f"({tr[-1] / 60:.1f} min)")
        print("  quality: " + ", ".join(f"{QUALITY.get(k_, k_)} {v} ({100 * v / len(rows):.1f}%)"
                                       for k_, v in sorted(q.items())))
        sv = [int(r["numsv"]) for r in rows if r["numsv"].isdigit()]
        if sv:
            sv.sort()
            print(f"  numsv: median {sv[len(sv) // 2]}, min {sv[0]}, max {sv[-1]}")
        if cel != stary:
            n_n, n_s, w = regresja(cel, stary)
            ok = n_n == n_s == w
            print(f"  REGRESSION vs existing gga.csv: new {n_n} rows, old {n_s}, common {w} -> "
                  f"{'IDENTICAL' if ok else 'DIFFERENT - check (e.g. interrupted session, old file incomplete)'}")
    sys.exit(1 if bledy else 0)


if __name__ == "__main__":
    main()
