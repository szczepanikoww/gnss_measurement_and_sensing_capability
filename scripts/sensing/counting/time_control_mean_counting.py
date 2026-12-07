"""People counting in the garden (24.10, 1 vs 2 persons, random order): time control for the
"mean of three signals" classifier, so that every counting result is reported with its time control and
confidence interval.

Two classifiers, both nearest centroid with leave-one-event-out, events and rests prepared exactly as in
counting_csi.py (przygotuj: C/N0 change of every signal against the neighbouring rests, margin 3 s, clip 15 dB):

  mean3   - as described in the thesis (6.2.3): the feature is ONE number per event, the mean change of the three
            signals with the largest drop (median over the training events, signals present in >= 80% of events);
            the three signals are chosen again in every leave-one-out fold;
  qb2     - reproduction of scripts/sensing/counting/counting_all_signals_garden.py, the source of the 70% / 60% in LOG.md (2026-10-24): the feature is
            the vector of the changes of ALL signals present in >= 80% of events (NaN -> 0), unscaled.

Time control = the same classifier applied to the rest periods between the events, labelled as in counting_csi.py
(column `etap` of zdarzenia.csv: the stage of the preceding event). For mean3 the three signals of the control are
the ones chosen on the events (all events), because a rest has no drop to choose them by.

Wilson 95% intervals; permutation p (labels shuffled, 2000 times).
Run with INZ_ROOT=<raw data in the author's layout>. Output: results/sensing/counting_mean_signals/time_control_mean_counting.{csv,txt}
"""
import os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
import counting_csi as C

OUT = os.path.join(paths.REPO, "results", "sensing", "counting_mean_signals")
N_PERM = 2000
rng = np.random.default_rng(0)


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def loo_centroid(X, lab):
    X = np.atleast_2d(np.asarray(X, float))
    if X.shape[0] != len(lab):
        X = X.T
    pr = []
    for i in range(len(lab)):
        m = np.ones(len(lab), bool); m[i] = False
        cls = np.unique(lab[m])
        cen = {k: X[m & (lab == k)].mean(0) for k in cls}
        pr.append(min(cen, key=lambda k: np.linalg.norm(X[i] - cen[k])))
    return float(np.mean(np.array(pr) == lab))


def sel3(E, ok, drop=None):
    rest = E.drop(index=drop) if drop is not None else E
    return rest[ok].median().nsmallest(3).index


def mean3_events(E, lab):
    E = E.reset_index(drop=True)
    ok = E.columns[E.notna().mean() >= 0.8]

    def acc(lb):
        pr = []
        for i in range(len(lb)):
            s = sel3(E, ok, i)
            sc = E[s].mean(axis=1).values
            m = np.ones(len(lb), bool); m[i] = False
            cen = {k: sc[m & (lb == k)].mean() for k in np.unique(lb[m])}
            pr.append(min(cen, key=lambda k: abs(sc[i] - cen[k])))
        return float(np.mean(np.array(pr) == lb))
    return acc, list(sel3(E, ok))


def evaluate(acc_fn, lab):
    a = acc_fn(lab)
    perm = np.array([acc_fn(rng.permutation(lab)) for _ in range(N_PERM)])
    p = (1 + np.sum(perm >= a - 1e-12)) / (1 + N_PERM)
    k = int(round(a * len(lab))); lo, hi = wilson(k, len(lab))
    return dict(acc=a, k=k, n=len(lab), lo=lo, hi=hi, p=p)


def main():
    rows, txt = [], []
    for dev in ("LC29H", "Pixel"):
        R = C.przygotuj("b2", dev)
        E, lab = R["E"].reset_index(drop=True), R["lab"]
        K, klab = R["K"].reset_index(drop=True), R["klab"]
        ok = E.columns[E.notna().mean() >= 0.8]

        acc_ev, s_all = mean3_events(E, lab)
        Ksc = K[s_all].mean(axis=1).values
        acc_k = lambda lb: loo_centroid(Ksc[:, None], lb)
        Xq = E[ok].fillna(0).values; Kq = K[ok].fillna(0).values

        res = {("mean3", "number of persons"): evaluate(acc_ev, lab),
               ("mean3", "time control"): evaluate(acc_k, klab),
               ("qb2", "number of persons"): evaluate(lambda lb: loo_centroid(Xq, lb), lab),
               ("qb2", "time control"): evaluate(lambda lb: loo_centroid(Kq, lb), klab)}
        txt.append(f"{dev}: {len(lab)} events (N1 {sum(lab == 1)}, N2 {sum(lab == 2)}), {len(klab)} rests "
                   f"(labels {dict(zip(*np.unique(klab, return_counts=True)))}), {len(ok)} signals in >= 80% of events; "
                   f"three signals chosen on all events: {s_all}")
        for (meth, item), r in res.items():
            rows.append(dict(device=dev, method=meth, item=item, **r))
            txt.append(f"  {meth:5s} {item:17s} {r['acc']:.0%} ({r['k']}/{r['n']}, Wilson {r['lo']:.0%}-{r['hi']:.0%}), "
                       f"perm p {r['p']:.3f}")
    df = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    df.to_csv(os.path.join(OUT, "time_control_mean_counting.csv"), index=False)
    head = ("Counting, garden 24.10 (1 vs 2 persons, random order, chance 50%): time control for the\n"
            "mean-of-three-signals classifier. mean3 = method as described in the thesis; qb2 = reproduction of\n"
            "counting_all_signals_garden.py (all-signal change vector), the source of the 70% / 60% used so far.\n")
    open(os.path.join(OUT, "time_control_mean_counting.txt"), "w", encoding="utf-8").write(head + "\n".join(txt) + "\n")
    print(head + "\n".join(txt))


if __name__ == "__main__":
    main()
