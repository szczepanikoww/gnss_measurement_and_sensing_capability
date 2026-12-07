import os, sys, glob, io
import paths
_K = 'analiza_2410'
TU = paths.wyniki(_K)
sys.path.insert(0, os.path.join(TU, "..", "analiza_1710"))
import numpy as np, pandas as pd
import common as W

U = os.environ.get("INZ_2410", os.path.join(paths.inz_root(), "dane", "2410"))
if not os.path.isdir(U):
    U = os.path.join(paths.inz_root(), "dane", "2410")
W.M = U + "/malina"
W.CACHE = paths.cache(_K); os.makedirs(W.CACHE, exist_ok=True)
kat = sorted(glob.glob(f"{W.M}/*_og-b2")); px = sorted(glob.glob(f"{U}/b2/gnss_log_*.txt"))
if not kat:
    sys.exit("Directory not found " + W.M + "/*_og-b2")
W.SES = {"b2": (os.path.basename(kat[-1]), px[-1] if px else None)}

MARG, CLIP, M, PROG_REAK = 3, 15.0, 3, -3.0
rng = np.random.default_rng(0)


def delty(mat, ev, bazy):
    w = mat.loc[ev[0] + MARG: ev[1] - MARG]
    me, pe = w.median(), w.notna().mean()
    mb = pd.concat([mat.loc[a + MARG: b - MARG] for a, b in bazy]).median()
    d = (me - mb).clip(-CLIP, CLIP)
    d[(pe < 0.2) & mb.notna()] = -CLIP
    return d


def auc(pos, neg):
    return float(np.mean([(p < n) + 0.5 * (p == n) for p in pos for n in neg]))


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


def perm_p(a, b, n=2000):
    a, b = np.asarray(a, float), np.asarray(b, float); x = np.r_[a, b]; obs = abs(a.mean() - b.mean())
    c = 0
    for _ in range(n):
        p = rng.permutation(x); c += abs(p[:len(a)].mean() - p[len(a):].mean()) >= obs - 1e-12
    return (c + 1) / (n + 1)


def analiza(mat, z, nazwa, el=None, az=None):
    T = z[z.stan == "PUSTY_POKOJ"]; tlo = [(r.t0, r.t1) for r in T.itertuples()]
    obec = pd.concat([mat.loc[a:b] for a, b in tlo]).notna().mean()
    mat = mat[obec[obec >= 0.9].index]
    zz = z.reset_index(drop=True); ev = []
    for i, r in zz.iterrows():
        if r.stan in ("N1", "N2"):
            b = [(zz.t0[j], zz.t1[j]) for j in (i - 1, i + 1) if 0 <= j < len(zz) and zz.stan[j] == "SPOCZYNEK"]
            ev.append(dict(n=int(r.stan[1]), d=delty(mat, (r.t0, r.t1), b)))
    D = pd.DataFrame([e["d"] for e in ev]); lab = np.array([e["n"] for e in ev])
    ps = [delty(mat, (s, s + 30), [(s - 30, s), (s + 30, s + 60)])
          for a, b in tlo for s in np.arange(a + 30, b - 60 + 1, 5)]
    P = pd.DataFrame(ps)
    print(f"\n=== {nazwa}: signals after background filter {mat.shape[1]}, events N1 {sum(lab == 1)}, N2 {sum(lab == 2)}, background pseudo-events {len(P)}")
    score = []
    for i in range(len(ev)):
        rest = D.drop(index=i); ok = rest.notna().mean() >= 0.8
        sel = rest.loc[:, ok].median().nsmallest(M).index; score.append(D.loc[i, sel].mean())
    score = np.array(score)
    sel_all = D.loc[:, D.notna().mean() >= 0.8].median().nsmallest(M).index
    tlo_s = P[sel_all].mean(axis=1).dropna().values; prog = np.percentile(tlo_s, 5)
    print(f"  presence DETECTION (3 signals {list(sel_all)}), threshold {prog:+.2f} dB (FA 5%):")
    for n in (1, 2):
        s = score[lab == n]; k = int(np.sum(s <= prog)); lo, hi = wilson(k, len(s))
        print(f"    N{n}: median delta {np.median(s):+.2f} dB, detected {k}/{len(s)} (CI {lo:.0%}-{hi:.0%}), AUC vs background {auc(s, tlo_s):.2f}")
    print(f"    does the score grow with the number of people: N1 {score[lab == 1].mean():+.2f} vs N2 {score[lab == 2].mean():+.2f} dB, "
          f"perm p {perm_p(score[lab == 1], score[lab == 2]):.3f}")
    nre = (D <= PROG_REAK).sum(axis=1).values; nre_t = (P <= PROG_REAK).sum(axis=1).values
    print(f"  NUMBER OF SIGNALS with a drop <= {PROG_REAK:.0f} dB: background {np.mean(nre_t):.1f} (95th percentile {np.percentile(nre_t, 95):.0f}), "
          f"N1 {nre[lab == 1].mean():.1f} {list(nre[lab == 1])}, N2 {nre[lab == 2].mean():.1f} {list(nre[lab == 2])}; "
          f"N1 vs N2 perm p {perm_p(nre[lab == 1], nre[lab == 2]):.3f}")
    ok = D.notna().mean() >= 0.8; X = D.loc[:, ok].fillna(0).values

    def loo(lb):
        pr = []
        for i in range(len(X)):
            m = np.ones(len(X), bool); m[i] = False
            c = {n: X[m & (lb == n)].mean(0) for n in (1, 2)}
            pr.append(min(c, key=lambda n: np.linalg.norm(X[i] - c[n])))
        return np.mean(np.array(pr) == lb)
    acc = loo(lab); perm = [loo(rng.permutation(lab)) for _ in range(500)]
    p = (1 + np.sum(np.array(perm) >= acc)) / 501
    print(f"  CLASSIFICATION 1 vs 2 people (LOO, centroid, {X.shape[1]} signals): {acc:.0%} "
          f"({int(round(acc * len(X)))}/{len(X)}), chance 50%, perm p {p:.3f}")
    m1, m2 = D[lab == 1].median(), D[lab == 2].median()
    tab = pd.DataFrame({"N1": m1, "N2": m2}); tab["N2-N1"] = tab.N2 - tab.N1
    if el is not None:
        tab["el"] = [el[c].median() if c in el else np.nan for c in tab.index]
        tab["az"] = [az[c].median() if c in az else np.nan for c in tab.index]
    print("  largest drop at N1 (A on the axis):")
    print("    " + tab.sort_values("N1").head(5).round(1).to_string().replace("\n", "\n    "))
    print("  signals responding more at N2 than N1 (B at BOK10?):")
    print("    " + tab.sort_values("N2-N1").head(5).round(1).to_string().replace("\n", "\n    "))
    return D, lab


buf = io.StringIO()


class Tee:
    def write(self, x): sys.__stdout__.write(x); buf.write(x)
    def flush(self): sys.__stdout__.flush()


sys.stdout = Tee()
print(f"b2: {W.SES['b2'][0]} | Pixel: {os.path.basename(W.SES['b2'][1]) if W.SES['b2'][1] else 'NONE'}")
print("room 17.10 (b, blocks): presence is visible (AUC 0.72-0.96), people count is not (B and C outside the window cone)")
z = W.zdarzenia("b2")
lc, el, az = W.lc29h("b2")
analiza(lc, z, "LC29H", el, az)
if W.SES["b2"][1]:
    pxc, adr, raw = W.pixel("b2")
    analiza(pxc, z, "Pixel")
    n = adr.fillna(0).sum(axis=1); zz = z.reset_index(drop=True); out = {1: [], 2: []}
    for i, r in zz.iterrows():
        if r.stan in ("N1", "N2"):
            b = [(zz.t0[j], zz.t1[j]) for j in (i - 1, i + 1) if zz.stan.get(j) == "SPOCZYNEK"]
            out[int(r.stan[1])].append(n.loc[r.t0 + MARG:r.t1 - MARG].mean()
                                       - pd.concat([n.loc[a + MARG:c - MARG] for a, c in b]).mean())
    for k in (1, 2):
        print(f"ADR Pixela N{k}: mean {np.mean(out[k]):+.2f} signals with valid ADR vs rest, "
              f"drops {sum(x < 0 for x in out[k])}/{len(out[k])}")
o = os.path.join(paths.sesja(os.path.join(W.M, W.SES["b2"][0])), "szybka_b2.txt")
open(o, "w", encoding="utf-8").write(buf.getvalue()); sys.stdout = sys.__stdout__
print("\nSaved: " + o)
