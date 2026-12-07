import sys, math
import numpy as np
A = 6378137.0; F = 1 / 298.257223563; E2 = F * (2 - F)
def ecef(la, lo, h):
    la, lo = np.radians(la), np.radians(lo); n = A / np.sqrt(1 - E2 * np.sin(la) ** 2)
    return (n + h) * np.cos(la) * np.cos(lo), (n + h) * np.cos(la) * np.sin(lo), (n * (1 - E2) + h) * np.sin(la)
lat0, lon0, h0 = map(float, sys.argv[1].split(','))
x0, y0, z0 = ecef(lat0, lon0, h0); a, b = math.radians(lat0), math.radians(lon0)
print('%-26s %-4s %6s %7s %7s %7s %7s %7s %6s %6s %6s' % ('file', 'rng', 'n', 'H50', 'H68', 'H95',
      '|U|50', '|U|95', '<10cm', '<1m', '<5m'))
for f in sys.argv[2:]:
    R = np.array([[float(c) for c in l.split()[2:6]] for l in open(f)
                  if not l.startswith('%') and len(l.split()) >= 7])
    if len(R) == 0: print(f, 'no epochs'); continue
    x, y, z = ecef(R[:, 0], R[:, 1], R[:, 2]); dx, dy, dz = x - x0, y - y0, z - z0
    e = -math.sin(b) * dx + math.cos(b) * dy
    n = -math.sin(a) * math.cos(b) * dx - math.sin(a) * math.sin(b) * dy + math.cos(a) * dz
    u = math.cos(a) * math.cos(b) * dx + math.cos(a) * math.sin(b) * dy + math.sin(a) * dz
    hz = np.hypot(e, n)
    for zakr, m in (('wsz', np.ones(len(R), bool)), ('fix', R[:, 3] == 1)):
        if m.sum() < 2: continue
        H, U = hz[m], np.abs(u[m]); p = np.percentile
        print('%-26s %-4s %6d %7.2f %7.2f %7.2f %7.2f %7.2f %5.1f%% %5.1f%% %5.1f%%' % (
            f.split('/')[-1][:26], zakr, m.sum(), p(H, 50), p(H, 68), p(H, 95), p(U, 50), p(U, 95),
            100 * (H < 0.1).mean(), 100 * (H < 1).mean(), 100 * (H < 5).mean()))
