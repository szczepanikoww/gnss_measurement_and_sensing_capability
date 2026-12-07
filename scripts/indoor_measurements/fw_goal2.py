import csv, datetime as dt, math, os, re, sys
import paths

S = paths.sesje_malina()
OUT = paths.stary("wyniki", "cel2_wewnatrz", "cel2_spp")
os.makedirs(OUT, exist_ok=True)
RTK = (50.8013255, 21.4182796, 262.518)
LEAP = 18
ODC = [
    ('ref', '20261003_185554_rown-vrs-pixel-statyw', 'gnss_log_2026_10_03_20_49_05', '19:01:13', '19:54:25'),
    ('pok_zamk', '20261003_204656_b1_pokoj_zamk-otw', 'gnss_log_2026_10_03_22_46_41', '20:52:15', '21:01:58'),
    ('pok_otw', '20261003_204656_b1_pokoj_zamk-otw', 'gnss_log_2026_10_03_22_46_41', '21:02:31', '21:12:13'),
    ('pok_kontr', '20261003_204656_b1_pokoj_zamk-otw', 'gnss_log_2026_10_03_22_46_41', '21:12:44', '21:17:15'),
    ('glab', '20261003_212346_b1_glab_domu', 'gnss_log_2026_10_03_23_23_22', '21:29:06', '21:39:06'),
    ('piw', '20261003_214803_b1_piwnica', 'gnss_log_2026_10_03_23_45_09', '21:53:23', '22:03:23'),
]
PIX_KOL = ['Provider', 'LatitudeDegrees', 'LongitudeDegrees', 'AltitudeMeters', 'UnixTimeMillis']
GGA_RE = re.compile(rb'\$(G[A-Z]GGA),([^*\r\n$]*)\*([0-9A-Fa-f]{2})')

def sek(t):
    h, m, s = map(int, t.split(':')); return h * 3600 + m * 60 + s

def enu(lat, lon, h, ref):
    a, e2 = 6378137.0, 6.69437999014e-3
    s = math.sin(math.radians(ref[0]))
    M = a * (1 - e2) / (1 - e2 * s * s) ** 1.5; N = a / math.sqrt(1 - e2 * s * s)
    return (math.radians(lon - ref[1]) * N * math.cos(math.radians(ref[0])),
            math.radians(lat - ref[0]) * M, h - ref[2])

def med(x):
    x = sorted(x); n = len(x)
    return x[n // 2] if n % 2 else (x[n // 2 - 1] + x[n // 2]) / 2

def fm(v, p=2):
    return '-' if v is None else f'{v:.{p}f}'

def wczytaj_gga(path):
    dane = open(path, 'rb').read()
    out = []
    for m in GGA_RE.finditer(dane):
        c = 0
        for b in m.group(1) + b',' + m.group(2):
            c ^= b
        if c != int(m.group(3), 16):
            continue
        f = m.group(2).decode('ascii', 'replace').split(',')
        try:
            if f[5] in ('', '0') or not f[1]:
                continue
            s = int(f[0][0:2]) * 3600 + int(f[0][2:4]) * 60 + int(float(f[0][4:]))
            lat = int(f[1][:2]) + float(f[1][2:]) / 60
            lon = int(f[3][:3]) + float(f[3][3:]) / 60
            if f[2] == 'S': lat = -lat
            if f[4] == 'W': lon = -lon
            h = float(f[8]) + float(f[10] or 0)
            out.append((s, lat, lon, h, f[5], None))
        except (ValueError, IndexError):
            continue
    return out

def wczytaj_fix(path):
    kol, out = None, []
    for line in open(path, errors='replace'):
        if line.startswith('#'):
            s = line.lstrip('#').strip()
            if s.startswith('Fix,'):
                kol = {n: i for i, n in enumerate(s.split(','))}
                brak = [k for k in PIX_KOL if k not in kol]
                if brak:
                    sys.exit(f'Missing columns {brak} in the Fix header:\n{s}')
            continue
        if not line.startswith('Fix,') or kol is None:
            continue
        f = line.rstrip('\r\n').split(',')
        try:
            if f[kol['Provider']].strip().upper() != 'GPS':
                continue
            u = dt.datetime.fromtimestamp(int(f[kol['UnixTimeMillis']]) / 1000, dt.timezone.utc)
            s = u.hour * 3600 + u.minute * 60 + u.second
            acc = None
            if 'AccuracyMeters' in kol and f[kol['AccuracyMeters']]:
                acc = float(f[kol['AccuracyMeters']])
            out.append((s, float(f[kol['LatitudeDegrees']]), float(f[kol['LongitudeDegrees']]),
                        float(f[kol['AltitudeMeters']] or 'nan'), 'GPS', acc))
        except (ValueError, IndexError):
            continue
    if kol is None:
        sys.exit(f'No "# Fix," header in {path}')
    return out

def statystyki(r, nexp):
    z = {'n': len(r), 'proc': 100 * len(r) / nexp}
    if len(r) < 2:
        return z
    sr = tuple(sum(x[i] for x in r) / len(r) for i in (1, 2, 3))
    e = [enu(x[1], x[2], x[3], sr) for x in r]
    d2 = sorted(math.hypot(a, b) for a, b, c in e)
    q = {}
    for x in r:
        q[x[4]] = q.get(x[4], 0) + 1
    acc = [x[5] for x in r if x[5] is not None]
    z.update(rms2d=math.sqrt(sum(a * a + b * b for a, b, c in e) / len(e)),
             rmsu=math.sqrt(sum(c * c for a, b, c in e) / len(e)),
             cep50=med(d2), p95=d2[int(0.95 * (len(d2) - 1))],
             med=tuple(med([x[i] for x in r]) for i in (1, 2, 3)),
             q=' '.join(f'q{k}:{100 * v / len(r):.0f}%' for k, v in sorted(q.items())),
             acc=med(acc) if acc else None)
    return z

rtklib = {}
try:
    for w in csv.DictReader(open(f'{OUT}/precyzja.csv')):
        if w['maska'] == '10' and w['cn0'] == 'bez':
            rtklib[(w['odcinek'], w['urzadzenie'])] = (w['proc'], w['cep50'])
except FileNotFoundError:
    pass

cache, wyn = {}, {}
for o, kat, pix, t0, t1 in ODC:
    a, b = sek(t0) - LEAP, sek(t1) - LEAP
    for d, p in (('lc29h', f'{S}/{kat}/raw.bin'), ('pixel', f'{S}/{kat}/pixel/{pix}.txt')):
        if p not in cache:
            cache[p] = wczytaj_gga(p) if d == 'lc29h' else wczytaj_fix(p)
        wyn[(o, d)] = statystyki([x for x in cache[p] if a <= x[0] <= b], b - a + 1)

print('=== FIRMWARE: precision around its own mean [m]  (next to: RTKLIB, mask 10, no C/N0) ===')
print(f'{"segment":10}{"dev":7}{"epochs":>6}{"%":>6}{"CEP50":>8}{"P95":>8}{"RMS2D":>8}{"RMSU":>8}'
      f'  {"q / med. AccuracyMeters":24}{"RTKLIB %":>9}{"CEP50":>8}')
wiersze = []
for (o, d), z in wyn.items():
    dod = z.get('q', '') if d == 'lc29h' else f'acc {fm(z.get("acc"), 1)} m'
    rk = rtklib.get((o, d), ('-', '-'))
    print(f'{o:10}{d:7}{z["n"]:>6}{z["proc"]:>6.1f}{fm(z.get("cep50")):>8}{fm(z.get("p95")):>8}'
          f'{fm(z.get("rms2d")):>8}{fm(z.get("rmsu")):>8}  {dod:24}{rk[0]:>9}{rk[1]:>8}')
    wiersze.append([o, d, z['n'], round(z['proc'], 1)] +
                   [None if z.get(k) is None else round(z[k], 3)
                    for k in ('cep50', 'p95', 'rms2d', 'rmsu', 'acc')] + [z.get('q', '')])

def pisz3(v):
    return 'brak' if v is None else f'{v[0]:8.2f}{v[1]:8.2f}{v[2]:8.2f}'

def roznica(k1, k2):
    a, b = wyn[k1].get('med'), wyn[k2].get('med')
    if not a or not b:
        return None
    E, N, U = enu(a[0], a[1], a[2], b)
    return (N, E, U)

print('\n=== ROOM: segment median minus pok_zamk median [m]  (dN dE dU) ===')
for d in ('lc29h', 'pixel'):
    for o in ('pok_otw', 'pok_kontr'):
        print(f'{o:10}{d:7}' + pisz3(roznica((o, d), ('pok_zamk', d))))

print('\n=== REFERENCE: median minus RTK Fix point [m]  (dN dE dU) ===')
print('    LC29H = live RTK (control); Pixel: dU uncertain (height datum undetermined)')
for d in ('lc29h', 'pixel'):
    m = wyn[('ref', d)].get('med')
    v = None
    if m:
        E, N, U = enu(m[0], m[1], m[2], RTK)
        v = (N, E, U)
    print(f'ref       {d:7}' + pisz3(v))

with open(f'{OUT}/firmware.csv', 'w', newline='') as fh:
    c = csv.writer(fh)
    c.writerow(['odcinek', 'urzadzenie', 'epok', 'proc', 'cep50', 'p95', 'rms2d', 'rmsu', 'acc_med', 'q'])
    c.writerows(wiersze)
print(f'\nCSV: {OUT}/firmware.csv')
