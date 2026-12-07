import math, os, csv
import paths
OUT = paths.stary("wyniki", "cel2_wewnatrz", "cel2_spp")
os.makedirs(OUT, exist_ok=True)
RTK = (50.8013255, 21.4182796, 262.518)
OKNA = {'ref': ('19:01:13', '19:54:25'), 'pok_zamk': ('20:52:15', '21:01:58'),
        'pok_otw': ('21:02:31', '21:12:13'), 'pok_kontr': ('21:12:44', '21:17:15'),
        'glab': ('21:29:06', '21:39:06'), 'piw': ('21:53:23', '22:03:23')}
ODC = list(OKNA); DEV = ['lc29h', 'pixel']; MASKI = [10, 20, 30]; WAR = ['bez', 'snr']

def sek(t):
    h, m, s = map(int, t.split(':')); return h * 3600 + m * 60 + s

def wczytaj(p):
    r = []
    if not os.path.exists(p): return r
    for l in open(p):
        if l.startswith('%') or not l.strip(): continue
        x = l.split()
        r.append((float(x[2]), float(x[3]), float(x[4]), int(x[6])))
    return r

def enu(lat, lon, h, ref):
    a, e2 = 6378137.0, 6.69437999014e-3
    s = math.sin(math.radians(ref[0]))
    M = a * (1 - e2) / (1 - e2 * s * s) ** 1.5; N = a / math.sqrt(1 - e2 * s * s)
    return (math.radians(lon - ref[1]) * N * math.cos(math.radians(ref[0])),
            math.radians(lat - ref[0]) * M, h - ref[2])

def med(x):
    x = sorted(x); n = len(x)
    return x[n // 2] if n % 2 else (x[n // 2 - 1] + x[n // 2]) / 2

def fm(v, p=2): return '-' if v is None else f'{v:.{p}f}'

wyn = {}
for o in ODC:
    nexp = sek(OKNA[o][1]) - sek(OKNA[o][0]) + 1
    for d in DEV:
        for m in MASKI:
            for w in WAR:
                r = wczytaj(f'{OUT}/{o}_{d}_m{m}_{w}.pos')
                z = {'n': len(r), 'proc': 100 * len(r) / nexp}
                if len(r) >= 2:
                    sr = tuple(sum(x[i] for x in r) / len(r) for i in range(3))
                    e = [enu(x[0], x[1], x[2], sr) for x in r]
                    d2 = sorted(math.hypot(a, b) for a, b, c in e)
                    z.update(ns=sum(x[3] for x in r) / len(r),
                             rms2d=math.sqrt(sum(a * a + b * b for a, b, c in e) / len(e)),
                             rmsu=math.sqrt(sum(c * c for a, b, c in e) / len(e)),
                             cep50=med(d2), p95=d2[int(0.95 * (len(d2) - 1))],
                             med=tuple(med([x[i] for x in r]) for i in range(3)))
                wyn[(o, d, m, w)] = z

def roznica(k1, k2):
    a, b = wyn[k1].get('med'), wyn[k2].get('med')
    if not a or not b: return None
    E, N, U = enu(a[0], a[1], a[2], b); return (N, E, U)

def pisz3(v): return 'brak' if v is None else f'{v[0]:7.2f}{v[1]:7.2f}{v[2]:7.2f}'

print('=== PRECISION: scatter around its own mean [m] ===')
print(f'{"segment":10}{"dev":7}{"m":>3}{"C/N0":>5}{"epochs":>6}{"%":>6}{"ns":>6}'
      f'{"CEP50":>7}{"P95":>7}{"RMS2D":>7}{"RMSU":>7}')
wiersze = []
for (o, d, m, w), z in wyn.items():
    print(f'{o:10}{d:7}{m:>3}{w:>5}{z["n"]:>6}{z["proc"]:>6.1f}{fm(z.get("ns"), 1):>6}'
          f'{fm(z.get("cep50")):>7}{fm(z.get("p95")):>7}{fm(z.get("rms2d")):>7}{fm(z.get("rmsu")):>7}')
    wiersze.append([o, d, m, w, z['n'], round(z['proc'], 1)] +
                   [None if z.get(k) is None else round(z[k], 3) for k in ('ns', 'cep50', 'p95', 'rms2d', 'rmsu')])

print('\n=== MEDIAN SHIFT: with C/N0 mask minus without [m]  (dN dE dU) ===')
for o in ODC:
    for d in DEV:
        for m in MASKI:
            print(f'{o:10}{d:7}{m:>3}  ' + pisz3(roznica((o, d, m, 'snr'), (o, d, m, 'bez'))))

print('\n=== ROOM: segment median minus pok_zamk median [m]  (dN dE dU) ===')
for d in DEV:
    for m in MASKI:
        for w in WAR:
            for o in ('pok_otw', 'pok_kontr'):
                print(f'{o:10}{d:7}{m:>3}{w:>5}  ' + pisz3(roznica((o, d, m, w), ('pok_zamk', d, m, w))))

print('\n=== REFERENCE: median minus RTK Fix point [m]  (dN dE dU) ===')
for d in DEV:
    for m in MASKI:
        for w in WAR:
            a = wyn[('ref', d, m, w)].get('med')
            v = None
            if a:
                E, N, U = enu(a[0], a[1], a[2], RTK); v = (N, E, U)
            print(f'ref       {d:7}{m:>3}{w:>5}  ' + pisz3(v))

with open(f'{OUT}/precyzja.csv', 'w', newline='') as fh:
    c = csv.writer(fh)
    c.writerow(['odcinek', 'urzadzenie', 'maska', 'cn0', 'epok', 'proc', 'ns', 'cep50', 'p95', 'rms2d', 'rmsu'])
    c.writerows(wiersze)
print(f'\nCSV: {OUT}/precyzja.csv')
