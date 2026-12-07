import bisect, csv, os, re
from collections import defaultdict
import paths

S = paths.sesje_malina()
OUT = paths.stary("wyniki", "cel2_wewnatrz", "cel2_spp")
os.makedirs(OUT, exist_ok=True)
LEAP = 18
MIN_REF = 30
ODC = [
    ('ref', '20261003_185554_rown-vrs-pixel-statyw', 'gnss_log_2026_10_03_20_49_05', '19:01:13', '19:54:25'),
    ('pok_zamk', '20261003_204656_b1_pokoj_zamk-otw', 'gnss_log_2026_10_03_22_46_41', '20:52:15', '21:01:58'),
    ('pok_otw', '20261003_204656_b1_pokoj_zamk-otw', 'gnss_log_2026_10_03_22_46_41', '21:02:31', '21:12:13'),
    ('pok_kontr', '20261003_204656_b1_pokoj_zamk-otw', 'gnss_log_2026_10_03_22_46_41', '21:12:44', '21:17:15'),
    ('glab', '20261003_212346_b1_glab_domu', 'gnss_log_2026_10_03_23_23_22', '21:29:06', '21:39:06'),
    ('piw', '20261003_214803_b1_piwnica', 'gnss_log_2026_10_03_23_45_09', '21:53:23', '22:03:23'),
]
KONST = {1: 'G', 3: 'R', 5: 'C', 6: 'E'}
TALKER = {'GP': 'G', 'GL': 'R', 'GA': 'E', 'GB': 'C'}
NMEA_RE = re.compile(rb'\$(G[A-Z])(GGA|GSV),([^*\r\n$]*)\*([0-9A-Fa-f]{2})')

def sek(t):
    h, m, s = map(int, t.split(':')); return h * 3600 + m * 60 + s

def med(x):
    x = sorted(x); n = len(x)
    return x[n // 2] if n % 2 else (x[n // 2 - 1] + x[n // 2]) / 2

def kwantyl(x, q):
    x = sorted(x); return x[int(q * (len(x) - 1))]

def elewacje_gsv(path):
    el, t = defaultdict(list), None
    for m in NMEA_RE.finditer(open(path, 'rb').read()):
        c = 0
        for b in m.group(1) + m.group(2) + b',' + m.group(3):
            c ^= b
        if c != int(m.group(4), 16):
            continue
        f = m.group(3).decode('ascii', 'replace').split(',')
        if m.group(2) == b'GGA':
            try:
                t = (int(f[0][:2]) * 3600 + int(f[0][2:4]) * 60 + int(float(f[0][4:])) + LEAP) % 86400
            except (ValueError, IndexError):
                pass
            continue
        sid = TALKER.get(m.group(1).decode())
        if sid is None or t is None:
            continue
        g = f[3:]
        if len(g) % 4 == 1:
            g = g[:-1]
        for i in range(0, len(g) - 3, 4):
            if not g[i] or not g[i + 1]:
                continue
            try:
                n, e = int(g[i]), float(g[i + 1])
            except ValueError:
                continue
            if sid == 'R':
                n -= 64
            el[f'{sid}{n:02d}'].append((t, e))
    return {s: ([a for a, _ in sorted(v)], [b for _, b in sorted(v)]) for s, v in el.items()}

def znajdz_el(el, sat, t):
    if sat not in el:
        return None
    ts, es = el[sat]
    i = bisect.bisect_left(ts, t)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(ts) and abs(ts[j] - t) <= 30:
            if best is None or abs(ts[j] - t) < abs(ts[best] - t):
                best = j
    return None if best is None else es[best]

def czytaj_rinex(path):
    typy, obs, sys_, t = {}, [], None, None
    with open(path) as fh:
        for line in fh:
            if 'SYS / # / OBS TYPES' in line:
                if line[0] != ' ':
                    sys_ = line[0]; typy[sys_] = line[7:58].split()
                else:
                    typy[sys_] += line[7:58].split()
            if 'END OF HEADER' in line:
                break
        for line in fh:
            if line.startswith('>'):
                p = line[1:].split()
                t = int(p[3]) * 3600 + int(p[4]) * 60 + int(round(float(p[5])))
                continue
            if t is None or len(line) < 4:
                continue
            sat = line[0:3].replace(' ', '0')
            for i, k in enumerate(typy.get(sat[0], [])):
                if not k.startswith('S'):
                    continue
                pole = line[3 + 16 * i: 3 + 16 * i + 14]
                if pole.strip():
                    try:
                        v = float(pole)
                    except ValueError:
                        continue
                    if v > 0:
                        obs.append((t, sat, sat[0] + k[1:], v))
    return obs

def czytaj_status(path):
    kr = ks = None; t = None; out = []
    for line in open(path, errors='replace'):
        if line.startswith('#'):
            s = line.lstrip('#').strip()
            if s.startswith('Raw,'):
                kr = {n: i for i, n in enumerate(s.split(','))}
            elif s.startswith('Status,'):
                ks = {n: i for i, n in enumerate(s.split(','))}
            continue
        if line.startswith('Raw,') and kr:
            f = line.split(',')
            try:
                t = int(round((int(f[kr['TimeNanos']]) - int(f[kr['FullBiasNanos']])
                               - float(f[kr['BiasNanos']] or 0)) / 1e9)) % 86400
            except (ValueError, IndexError):
                pass
        elif line.startswith('Status,') and ks and t is not None:
            f = line.rstrip('\r\n').split(',')
            try:
                kon = KONST.get(int(f[ks['ConstellationType']]))
                cn0, e = float(f[ks['Cn0DbHz']]), float(f[ks['ElevationDegrees']])
                if not kon or cn0 <= 0 or e <= 0:
                    continue
                pasmo = '5' if float(f[ks['CarrierFrequencyHz']]) < 1.3e9 else '1'
                out.append((t, f'{kon}{int(f[ks["Svid"]]):02d}', kon + pasmo, cn0, e))
            except (ValueError, IndexError, KeyError):
                continue
    return out

cache, dane = {}, {}
for o, kat, pix, t0, t1 in ODC:
    a, b = sek(t0), sek(t1)
    k = f'{S}/{kat}'
    if ('lc29h', kat) not in cache:
        el = elewacje_gsv(f'{k}/raw.bin')
        cache[('lc29h', kat)] = [(t, s, g, c, znajdz_el(el, s, t))
                                 for t, s, g, c in czytaj_rinex(f'{k}/raw_f3_251.obs')]
    if ('pixel', kat) not in cache:
        cache[('pixel', kat)] = czytaj_status(f'{k}/pixel/{pix}.txt')
    for d in ('lc29h', 'pixel'):
        wsz = [x for x in cache[(d, kat)] if a <= x[0] <= b]
        dane[(d, o)] = [x for x in wsz if x[4] is not None and x[4] > 0]
        dane[(d, o, 'bez_el')] = len(wsz) - len(dane[(d, o)])

krz = defaultdict(list)
for d in ('lc29h', 'pixel'):
    for t, s, g, c, e in dane[(d, 'ref')]:
        krz[(d, g, int(e // 10))].append(c)
ref = {kk: med(v) for kk, v in krz.items() if len(v) >= MIN_REF}

print('=== REFERENCE CURVE: median C/N0 [dB-Hz] in elevation bins ===')
print(f'{"dev":7}{"signal":7}' + ''.join(f'{f"{10*i}-{10*i+10}":>7}' for i in range(9)))
for d in ('lc29h', 'pixel'):
    for g in sorted({kk[1] for kk in ref if kk[0] == d}):
        print(f'{d:7}{g:7}' + ''.join(f'{ref[(d, g, i)]:>7.1f}' if (d, g, i) in ref else f'{"-":>7}'
                                      for i in range(9)))

print('\n=== ATTENUATION: reference curve minus C/N0 [dB]; ref = control (~0) ===')
print(f'{"segment":10}{"dev":7}{"signal":7}{"obs":>7}{"SV/ep":>7}{"C/N0":>7}'
      f'{"att.med":>8}{"p25":>7}{"p75":>7}{"out%":>7}')
wiersze = []
for o, *_ in ODC:
    for d in ('lc29h', 'pixel'):
        x = dane[(d, o)]
        for g in sorted({r[2] for r in x}) + ['RAZEM']:
            xs = x if g == 'RAZEM' else [r for r in x if r[2] == g]
            if not xs:
                continue
            tl = [ref[(d, r[2], int(r[4] // 10))] - r[3] for r in xs if (d, r[2], int(r[4] // 10)) in ref]
            ep = len({r[0] for r in xs})
            sv = len({(r[0], r[1]) for r in xs}) / ep
            poza = 100 * (len(xs) - len(tl)) / len(xs)
            m = med(tl) if tl else None
            p25 = kwantyl(tl, 0.25) if tl else None
            p75 = kwantyl(tl, 0.75) if tl else None
            f = lambda v: f'{v:>7.1f}' if v is not None else f'{"-":>7}'
            print(f'{o:10}{d:7}{g:7}{len(xs):>7}{sv:>7.1f}{med([r[3] for r in xs]):>7.1f}'
                  f' {f(m)}{f(p25)}{f(p75)}{poza:>7.1f}')
            wiersze.append([o, d, g, len(xs), round(sv, 2), med([r[3] for r in xs]), m, p25, p75, round(poza, 1)])
        print(f'{"":17}(observations without elevation, skipped: {dane[(d, o, "bez_el")]})')

with open(f'{OUT}/tlumienie.csv', 'w', newline='') as fh:
    c = csv.writer(fh)
    c.writerow(['odcinek', 'urzadzenie', 'sygnal', 'obs', 'sv_ep', 'cn0_med', 'tl_med', 'tl_p25', 'tl_p75', 'poza_krzywa_proc'])
    c.writerows(wiersze)
print(f'\nCSV: {OUT}/tlumienie.csv')

PASMA = [(0, 20), (20, 40), (40, 60), (60, 91)]
print('\n=== ELEVATIONS: satellites (unique sat-epoch), median elevation and share per band [%] ===')
print(f'{"odcinek":10}{"urz":7}{"med.el":>7}' + ''.join(f'{f"{a}-{min(b, 90)}":>8}' for a, b in PASMA))
for o, *_ in ODC:
    for d in ('lc29h', 'pixel'):
        el = {}
        for r in dane[(d, o)]:
            el[(r[0], r[1])] = r[4]
        v = list(el.values())
        if not v:
            continue
        udz = [100 * sum(a <= e < b for e in v) / len(v) for a, b in PASMA]
        print(f'{o:10}{d:7}{med(v):>7.1f}' + ''.join(f'{u:>8.1f}' for u in udz))

print('\n=== ATTENUATION by elevation band: median [dB] (number of observations) ===')
print(f'{"odcinek":10}{"urz":7}' + ''.join(f'{f"{a}-{min(b, 90)}":>16}' for a, b in PASMA))
for o, *_ in ODC:
    if o == 'ref':
        continue
    for d in ('lc29h', 'pixel'):
        kom = []
        for a, b in PASMA:
            tl = [ref[(d, r[2], int(r[4] // 10))] - r[3] for r in dane[(d, o)]
                  if a <= r[4] < b and (d, r[2], int(r[4] // 10)) in ref]
            kom.append(f'{med(tl):.1f} ({len(tl)})' if tl else '-')
        print(f'{o:10}{d:7}' + ''.join(f'{k:>16}' for k in kom))
