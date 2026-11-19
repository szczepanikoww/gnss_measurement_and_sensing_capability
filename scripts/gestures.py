import numpy as np, pandas as pd, pickle, warnings
warnings.filterwarnings('ignore')
from common import *

L = 6
K = 8
KLASA = {"MACHNIJ_LEWA": "machniecie L", "MACHNIJ_PRAWA": "machniecie P",
         "PODNIES_REKE": "reka w gore", "PODNIES_NOGE": "kolano w gore",
         "KUCNIJ": "przysiad", "WSTAN": "wstawanie",
         "OBROT_W_LEWO": "obrot", "OBROT_W_PRAWO": "obrot", "IDZ": "chodzenie"}
PARY = {"g1": ("machniecie L", "machniecie P"), "g2": ("reka w gore", "kolano w gore"),
        "g3": ("przysiad", "wstawanie"), "g4": ("obrot", "chodzenie")}
rng = np.random.default_rng(1)


def wytnij(mat, t):
    i = int(np.floor(t))
    w = mat.reindex(np.arange(i - 1, i + L + 1))
    base = w.iloc[:2].mean()
    x = w.iloc[2:2 + L] - base
    return x.values


def segmenty(sesja, mat):
    f = fazy(sesja)
    f = f[f.etap.str.startswith("r")]
    X = np.stack([wytnij(mat, t) for t in f.t])
    return X, np.asarray(f.etap.str[:2], dtype=object), np.asarray(f.faza.map(KLASA), dtype=object), f.t.values


def spokoj(sesja, mat):
    z = zdarzenia(sesja)
    out = []
    for r in z[z.stan.isin(["STOJ_G", "PUSTKA"])].itertuples():
        for t in np.arange(r.t0 + 8, r.t1 - L - 2, 3):
            out.append(wytnij(mat, t))
    return np.stack(out)


def energia(X):
    return np.sqrt(np.nanmean(X ** 2, axis=1))


def dtw(a, b):
    n, m = len(a), len(b)
    D = np.full((n + 1, m + 1), np.inf); D[0, 0] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            c = np.nansum(np.abs(a[i - 1] - b[j - 1]))
            D[i, j] = c + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])
    return D[n, m]


def wybierz(Xtr, Xsp, valid, k=K):
    e_tr = np.nanmedian(energia(Xtr), axis=0)
    e_sp = np.nanmedian(energia(Xsp), axis=0) + 0.25
    r = e_tr / e_sp
    r[~valid] = -np.inf
    return np.argsort(r)[::-1][:k], r


def knn(Xtr, ytr, Xte, jeden=False):
    if jeden:
        idx = [np.flatnonzero(ytr == c)[0] for c in np.unique(ytr)]
        Xtr, ytr = Xtr[idx], ytr[idx]
    pred = []
    for x in Xte:
        d = [dtw(x, t) for t in Xtr]
        pred.append(ytr[int(np.argmin(d))])
    return np.array(pred)


def auc(pos, neg):
    pos, neg = np.asarray(pos)[:, None], np.asarray(neg)[None, :]
    return float(np.mean((pos > neg) + 0.5 * (pos == neg)))


def binom_p(k, n, p0):
    from scipy.stats import binomtest
    return binomtest(k, n, p0, alternative="greater").pvalue


def sesja_dane(sesja, dev):
    if dev == "LC29H":
        mat = lc29h(sesja)[0]
    else:
        mat = pixel(sesja)[0]
    X, rnd, y, t = segmenty(sesja, mat)
    Xs = spokoj(sesja, mat)
    obec = np.mean(~np.isnan(X[:, 0, :]), axis=0)
    return dict(X=X, rnd=rnd, y=y, t=t, Xs=Xs, obec=obec, syg=list(mat.columns), mat=mat)


def pixel_ok(sesja, t):
    px = pixel(sesja)[0]
    n = px.notna().sum(axis=1)
    return np.array([n.reindex([int(x)]).fillna(0).iloc[0] >= 20 for x in t])


def para(d, kier="r1->r2"):
    tr, te = ("r1", "r2") if kier == "r1->r2" else ("r2", "r1")
    mtr, mte = d["rnd"] == tr, d["rnd"] == te
    valid = (np.mean(~np.isnan(d["X"][mtr, 0, :]), 0) >= 0.9) & (np.mean(~np.isnan(d["X"][mte, 0, :]), 0) >= 0.9)
    sel, r = wybierz(d["X"][mtr], d["Xs"], valid)
    Xtr = np.nan_to_num(d["X"][mtr][:, :, sel]); Xte = np.nan_to_num(d["X"][mte][:, :, sel])
    p_all = knn(Xtr, d["y"][mtr], Xte)
    p_one = knn(Xtr, d["y"][mtr], Xte, jeden=True)
    return dict(acc_all=np.mean(p_all == d["y"][mte]), acc_one=np.mean(p_one == d["y"][mte]),
                n=int(mte.sum()), k_all=int(np.sum(p_all == d["y"][mte])), sel=[d["syg"][i] for i in sel],
                y=d["y"][mte], p=p_all)


def detekcja(d):
    mtr, mte = d["rnd"] == "r1", d["rnd"] == "r2"
    valid = np.mean(~np.isnan(d["X"][:, 0, :]), 0) >= 0.9
    sel, _ = wybierz(d["X"][mtr], d["Xs"][: len(d["Xs"]) // 2], valid)
    sc = lambda X: np.nanmean(energia(X[:, :, sel]), axis=1)
    s_te = sc(d["X"][mte]); s_sp = sc(d["Xs"][len(d["Xs"]) // 2:])
    s_sp = s_sp[~np.isnan(s_sp)]
    out = {}
    for c in np.unique(d["y"][mte]):
        out[c] = auc(s_te[d["y"][mte] == c], s_sp)
    prog = np.percentile(s_sp, 95)
    det = {c: (int(np.sum(s_te[d["y"][mte] == c] > prog)), int(np.sum(d["y"][mte] == c))) for c in out}
    return out, det, s_te, d["y"][mte], s_sp, sel


if __name__ == "__main__":
    W = {}
    for dev in ("LC29H", "Pixel"):
        for s in ("g1", "g2", "g3", "g4"):
            d = sesja_dane(s, dev)
            if dev == "Pixel":
                ok = pixel_ok(s, d["t"])
                print(f"{dev} {s}: repetitions with Pixel >= 20 signals {ok.sum()}/{len(ok)} (session counted as a whole)")
            a, det, s_te, y_te, s_sp, sel = detekcja(d)
            r12 = para(d, "r1->r2"); r21 = para(d, "r2->r1")
            k = r12["k_all"] + r21["k_all"]; n = r12["n"] + r21["n"]
            W[(dev, s)] = dict(auc=a, det=det, r12=r12, r21=r21, acc=k / n, k=k, n=n, p=binom_p(k, n, 0.5),
                               s_te=s_te, y_te=y_te, s_sp=s_sp, sel_det=[d["syg"][i] for i in sel])
            print(f"{dev} {s}: detection AUC {{{', '.join(f'{c}: {v:.2f}' for c, v in a.items())}}} detected (FA5%) {det}")
            print(f"   pair {PARY[s]}: r1->r2 {r12['acc_all']:.0%} (1 template {r12['acc_one']:.0%}), r2->r1 {r21['acc_all']:.0%} (1 template {r21['acc_one']:.0%}); total {k}/{n} = {k/n:.0%}, p {binom_p(k, n, 0.5):.2g}")
            print(f"   signals r1: {r12['sel'][:5]}")
    pickle.dump(W, open(CACHE + "/gesty_W.pkl", "wb"))
