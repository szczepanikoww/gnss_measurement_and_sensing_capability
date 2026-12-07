import numpy as np, pandas as pd, json
from scipy import stats
from common import *

MARG, CLIP, M = 3, 15.0, 3
rng = np.random.default_rng(0)


def med_in(mat, t0, t1):
    w = mat.loc[t0 + MARG: t1 - MARG]
    return w.median(), w.notna().mean()


def delty(mat, ev, bazy):
    me, pe = med_in(mat, *ev)
    mb = pd.concat([mat.loc[a + MARG: b - MARG] for a, b in bazy]).median()
    d = (me - mb).clip(-CLIP, CLIP)
    d[(pe < 0.2) & mb.notna()] = -CLIP
    return d


def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    return float(np.mean([(p < n) + 0.5 * (p == n) for p in pos for n in neg]))


def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0, c - h), min(1, c + h))


def analiza(mat, z, nazwa):
    T = z[z.stan == "PUSTY_POKOJ"]
    tlo = [(r.t0, r.t1) for r in T.itertuples()]
    obec = pd.concat([mat.loc[a:b] for a, b in tlo]).notna().mean()
    sig = obec[obec >= 0.9].index
    mat = mat[sig]
    ev = []
    zz = z.reset_index(drop=True)
    for i, r in zz.iterrows():
        if r.stan in ("N1", "N2", "N3"):
            b = [(zz.t0[j], zz.t1[j]) for j in (i - 1, i + 1) if 0 <= j < len(zz) and zz.stan[j] == "SPOCZYNEK"]
            ev.append(dict(stan=r.stan, n=int(r.stan[1]), t0=r.t0, t1=r.t1, d=delty(mat, (r.t0, r.t1), b)))
    D = pd.DataFrame([e["d"] for e in ev])
    lab = np.array([e["n"] for e in ev])
    ps = []
    for a, b in tlo:
        for s in np.arange(a + 30, b - 60 + 1, 5):
            ps.append(delty(mat, (s, s + 30), [(s - 30, s), (s + 30, s + 60)]))
    P = pd.DataFrame(ps)
    score = []; wyb = []
    for i in range(len(ev)):
        rest = D.drop(index=i)
        ok = rest.notna().mean() >= 0.8
        sel = rest.loc[:, ok].median().nsmallest(M).index
        wyb.append(list(sel)); score.append(D.loc[i, sel].mean())
    score = np.array(score)
    sel_all = D.loc[:, D.notna().mean() >= 0.8].median().nsmallest(M).index
    tlo_score = P[sel_all].mean(axis=1).dropna().values
    prog = np.percentile(tlo_score, 5)
    res = dict(nazwa=nazwa, n_syg=len(sig), sel_all=list(sel_all), prog=float(prog),
               fa=float(np.mean(tlo_score <= prog)), n_tlo=len(tlo_score), klasy={})
    for n in (1, 2, 3):
        s = score[lab == n]; k = int(np.sum(s <= prog))
        res["klasy"][n] = dict(med=float(np.median(s)), wyk=k, n=len(s), ci=wilson(k, len(s)),
                               auc=auc(s, tlo_score), wyniki=[round(float(x), 2) for x in s])
    rho, p_rho = stats.spearmanr(lab, score)
    kw = stats.kruskal(*[score[lab == n] for n in (1, 2, 3)])
    res["spearman"] = (float(rho), float(p_rho)); res["kruskal_p"] = float(kw.pvalue)
    ok = D.notna().mean() >= 0.8
    X = D.loc[:, ok].fillna(0).values
    pred = []
    for i in range(len(X)):
        m = np.ones(len(X), bool); m[i] = False
        cents = {n: X[m & (lab == n)].mean(0) for n in (1, 2, 3)}
        pred.append(min(cents, key=lambda n: np.linalg.norm(X[i] - cents[n])))
    pred = np.array(pred)
    acc = float(np.mean(pred == lab))
    perm = []
    for _ in range(500):
        lp = rng.permutation(lab); pp = []
        for i in range(len(X)):
            m = np.ones(len(X), bool); m[i] = False
            cents = {n: X[m & (lp == n)].mean(0) for n in (1, 2, 3)}
            pp.append(min(cents, key=lambda n: np.linalg.norm(X[i] - cents[n])))
        perm.append(np.mean(np.array(pp) == lp))
    res["klasyf"] = dict(acc=acc, p=float((1 + np.sum(np.array(perm) >= acc)) / 501),
                         cm=pd.crosstab(lab, pred).to_dict())
    res["_D"] = D; res["_lab"] = lab; res["_score"] = score; res["_tlo"] = tlo_score; res["_mat"] = mat
    return res


def adr_b(adr, z):
    n = adr.fillna(0).sum(axis=1)
    out = []
    zz = z.reset_index(drop=True)
    for i, r in zz.iterrows():
        if r.stan in ("N1", "N2", "N3"):
            b = [(zz.t0[j], zz.t1[j]) for j in (i - 1, i + 1) if zz.stan.get(j) == "SPOCZYNEK"]
            e = n.loc[r.t0 + MARG:r.t1 - MARG].mean()
            bb = pd.concat([n.loc[a + MARG:c - MARG] for a, c in b]).mean()
            out.append((int(r.stan[1]), e - bb))
    return out


if __name__ == "__main__":
    z = zdarzenia("b")
    lc, el, az = lc29h("b"); px, adr, raw = pixel("b")
    wyn = {}
    for nm, mat in (("LC29H", lc), ("Pixel", px)):
        r = analiza(mat, z, nm); wyn[nm] = r
        print(f"\n== {nm}: signals after filter {r['n_syg']}, selection (all ev.) {r['sel_all']}, threshold {r['prog']:.2f} dB, FA {r['fa']:.0%} (background n {r['n_tlo']})")
        for n, k in r["klasy"].items():
            print(f"  N{n}: med {k['med']:+.2f} dB, detected {k['wyk']}/{k['n']} (CI {k['ci'][0]:.0%}-{k['ci'][1]:.0%}), AUC {k['auc']:.2f}  {k['wyniki']}")
        print(f"  Spearman score~N: rho {r['spearman'][0]:+.2f} p {r['spearman'][1]:.3f}; Kruskal p {r['kruskal_p']:.3f}")
        print(f"  classification N1/N2/N3 (LOO, centroid): {r['klasyf']['acc']:.0%} (chance 33%), perm p {r['klasyf']['p']:.3f}")
    a = adr_b(adr, z)
    for n in (1, 2, 3):
        v = [d for k, d in a if k == n]
        print(f"ADR Pixel N{n}: mean {np.mean(v):+.2f} signals, drops {sum(x<0 for x in v)}/{len(v)}")
    pickle.dump((wyn, a), open(CACHE + "/b_wyniki.pkl", "wb"))
