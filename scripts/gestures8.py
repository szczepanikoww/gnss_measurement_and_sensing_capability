import numpy as np, pandas as pd, pickle, warnings
warnings.filterwarnings("ignore")
import gestures as G
from common import *

KLASY8 = ["machniecie L", "machniecie P", "reka w gore", "kolano w gore",
          "przysiad", "wstawanie", "obrot", "chodzenie"]


def kontrola_poziomu(d):
    mat = d["mat"]
    lv = np.stack([mat.reindex([int(np.floor(t)) - 1, int(np.floor(t))]).values for t in d["t"]])
    k = n = 0
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        mtr, mte = d["rnd"] == tr, d["rnd"] == te
        valid = (np.mean(~np.isnan(d["X"][:, 0, :]), 0) >= 0.9)
        sel, _ = G.wybierz(d["X"][mtr], d["Xs"], valid)
        A = np.nan_to_num(lv[mtr][:, :, sel].reshape(mtr.sum(), -1) - np.nanmean(lv[:, :, sel]))
        B = np.nan_to_num(lv[mte][:, :, sel].reshape(mte.sum(), -1) - np.nanmean(lv[:, :, sel]))
        dist = ((B[:, None, :] - A[None, :, :]) ** 2).sum(-1)
        p = d["y"][mtr][dist.argmin(1)]
        k += int(np.sum(p == d["y"][mte])); n += int(mte.sum())
    return k, n


def profil(X, sel):
    x = np.nan_to_num(X[:, :, sel])
    return np.stack([x.mean(2), np.abs(x).mean(2), x.min(2), x.max(2)], axis=2)


def wieloklasowo(dev, sesje):
    F, Y, R, S = [], [], [], []
    for s in sesje:
        d = G.sesja_dane(s, dev)
        mtr = d["rnd"] == "r1"
        valid = np.mean(~np.isnan(d["X"][:, 0, :]), 0) >= 0.9
        sel, _ = G.wybierz(d["X"][mtr], d["Xs"], valid)
        F.append(profil(d["X"], sel)); Y += list(d["y"]); R += list(d["rnd"]); S += [s] * len(d["y"])
    F = np.concatenate(F); Y = np.array(Y); R = np.array(R); S = np.array(S)
    wyn = {}
    for tryb in ("wszystkie", "1 szablon"):
        P, T, SS = [], [], []
        for tr, te in (("r1", "r2"), ("r2", "r1")):
            mtr, mte = R == tr, R == te
            p = G.knn(F[mtr], Y[mtr], F[mte], jeden=(tryb == "1 szablon"))
            P += list(p); T += list(Y[mte]); SS += list(S[mte])
        P, T = np.array(P), np.array(T)
        wyn[tryb] = dict(acc=float(np.mean(P == T)), n=len(T), P=P, T=T)
    return wyn


if __name__ == "__main__":
    out = {}
    print("Control: class from the C/N0 level alone before the gesture (expected ~50% for g1/g2/g4 thanks to ABBA)")
    for dev, ss in (("LC29H", ("g1", "g2", "g3", "g4")), ("Pixel", ("g1", "g2", "g3", "g4"))):
        for s in ss:
            d = G.sesja_dane(s, dev)
            k, n = kontrola_poziomu(d)
            out[("kontrola", dev, s)] = (k, n)
            print(f"  {dev} {s}: {k}/{n} = {k/n:.0%}")
    for dev, ss, nk in (("LC29H", ("g1", "g2", "g3", "g4"), 8), ("Pixel", ("g1", "g2", "g3", "g4"), 8), ("LC29H", ("g3", "g4"), 4), ("Pixel", ("g3", "g4"), 4)):
        w = wieloklasowo(dev, ss)
        out[("multi", dev, nk)] = w
        for tryb, r in w.items():
            print(f"{dev} {nk} classes ({tryb}): {r['acc']:.1%} (n {r['n']}, chance {1/nk:.1%})")
        cm = pd.crosstab(pd.Series(w["wszystkie"]["T"], name="prawda"), pd.Series(w["wszystkie"]["P"], name="pred"))
        print(cm)
    pickle.dump(out, open(CACHE + "/gesty8.pkl", "wb"))
