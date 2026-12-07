"""Summary statistics of the sensing results: no new model, only summaries of the existing per-day /
per-window result files in results/sensing/, with confidence intervals.

- gestures, 8 classes on another day: mean over all test days (not only the last day), t-interval over days,
    and the pooled accuracy with a Wilson interval.
- breathing, 60 s windows (and whole stages): mean / median absolute error, hit rate with a Wilson interval,
    bootstrap interval of the mean error; false detections split into the empty background (tlo_*) and free
    breathing (obecnosc*, the person sits in front of the antennas without the metronome).
- counting, garden 24.10: accuracy with Wilson interval next to the time control, both methods.

Output: results/sensing/additional_analyses/ (CSV + results.txt). Run: python scripts/run.py aggregate_sensing_results
"""
import os
import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RES = os.path.join(ROOT, "results", "sensing")
OUT = os.path.join(RES, "additional_analyses")
os.makedirs(OUT, exist_ok=True)
DEV = {"lc29h": "LC29H", "pixel": "Pixel"}
rng = np.random.default_rng(3)
lines = []


def log(s=""):
    print(s)
    lines.append(s)


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def t_ci(x):
    x = np.asarray(x, float)
    m = x.mean()
    if len(x) < 2:
        return m, np.nan, np.nan
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return m, m - h, m + h


def boot_mean(x, n=10000):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return np.nan, np.nan
    b = rng.choice(x, (n, len(x))).mean(1)
    return np.percentile(b, 2.5), np.percentile(b, 97.5)


# ---------------------------------------------------------------- A1
log("Gestures, 8 classes on another day: all test days (17.10 excluded), model frozen before the test day")
log("    mean over days = mean of the per-day accuracies, 95% t-interval with days as units;")
log("    pooled = all repetitions of all test days together, Wilson interval (repetitions are not independent")
log("    within a day, so the pooled interval is nominal). Chance 12.5%.")
rows = []
for meth_dir, meth in (("gestures_wifi_csi", "all-signal pattern"), ("gestures_gpsense", "reconstructed GPSense")):
    for d, dev in DEV.items():
        a = pd.read_csv(os.path.join(RES, meth_dir, d, "accuracy_8_classes.csv"))
        a = a[a["main"] == True]
        for sc in ("S1", "S3"):
            s = a[a.scenario == sc].sort_values("test_day")
            m, lo, hi = t_ci(s.accuracy)
            k, n = s.correct.sum(), s.n.sum()
            plo, phi = wilson(k, n)
            for place in ("Outdoor", "Indoor"):
                sp = s[s.test_day.str.startswith(place)]
                mp, lop, hip = t_ci(sp.accuracy)
                rows.append(dict(method=meth, device=dev, scenario=sc, subset=place.lower(), n_days=len(sp),
                                 mean_over_days=mp, t_lo=lop, t_hi=hip,
                                 pooled=sp.correct.sum() / sp.n.sum(), min_day=sp.accuracy.min(),
                                 max_day=sp.accuracy.max(), n_significant=int(sp.significant_bonferroni_72_per_day.sum())))
            rows.append(dict(method=meth, device=dev, scenario=sc, subset="all", n_days=len(s), mean_over_days=m,
                             t_lo=lo, t_hi=hi, pooled=k / n, pooled_lo=plo, pooled_hi=phi,
                             min_day=s.accuracy.min(), max_day=s.accuracy.max(),
                             n_significant=int(s.significant_bonferroni_72_per_day.sum()),
                             per_day="; ".join(f"{t} {v:.1%}" for t, v in zip(s.test_day, s.accuracy))))
A1 = pd.DataFrame(rows)
A1.to_csv(os.path.join(OUT, "gestures_8_classes_all_test_days.csv"), index=False)
for r in A1[A1.subset == "all"].itertuples():
    log(f"  {r.method:22s} {r.device:6s} {r.scenario}: mean over {r.n_days} days {r.mean_over_days:.1%} "
        f"(t-CI {r.t_lo:.1%}-{r.t_hi:.1%}), pooled {r.pooled:.1%} ({r.pooled_lo:.1%}-{r.pooled_hi:.1%}), "
        f"range {r.min_day:.1%}-{r.max_day:.1%}, significant days {r.n_significant}")
    log(f"      {r.per_day}")
for r in A1[(A1.subset != "all") & (A1.scenario == "S3")].itertuples():
    log(f"  {r.method:22s} {r.device:6s} S3 {r.subset:7s}: mean over {r.n_days} days {r.mean_over_days:.1%} "
        f"(t-CI {r.t_lo:.1%}-{r.t_hi:.1%}), pooled {r.pooled:.1%}")

# ---------------------------------------------------------------- A2
log("")
log("Breathing (windows.csv of breathing_periodicity.py). Hit = |error| <= 1 /min; Wilson interval.")
log("    Mean-error interval = bootstrap over windows (60 s windows overlap by 30 s, so it is nominal).")
log("    Control windows are scored against both paced rates (one row per rate, as in breathing_periodicity.py).")
log("    empty background = stages tlo_start / tlo_koniec (nobody in front of the antennas);")
log("    free breathing    = stages obecnosc (the person sits in front of the antennas, no metronome).")
METH = {"M0 GPSense (reimplementation from the paper description), peak counting": "M0 reconstructed GPSense",
        "M1 periodicity selection + spectrum peak (main)": "M1 periodicity selection",
        "M2 periodicity selection + narrow filter + peak counting": "M2 periodicity + peak counting",
        "reference: summed whitened spectrum of all signals (breathing_rate)": "combined spectrum"}
W = pd.concat([pd.read_csv(os.path.join(RES, "breathing_gpsense", d, "windows.csv")) for d in DEV])
W = W[W.method.isin(METH)].copy()
W["method"] = W.method.map(METH)
W["ctrl"] = np.where(W.kind == "breathing", "paced",
                     np.where(W.stage.str.startswith("tlo"), "empty background",
                              np.where(W.stage.str.startswith("obecnosc"), "free breathing", "other")))
rows = []
for (place, window, dev, meth, ctrl), g in W.groupby(["place", "window", "device", "method", "ctrl"]):
    k, n = int(g.hit.sum()), len(g)
    lo, hi = wilson(k, n)
    e = g.abs_error_per_min
    blo, bhi = boot_mean(e)
    rows.append(dict(place=place, window=window, device=dev, method=meth, kind=ctrl, n=n,
                     n_no_estimate=int(e.isna().sum()), hits=k, hit_rate=k / n, hit_lo=lo, hit_hi=hi,
                     mean_error=e.mean(), mean_error_lo=blo, mean_error_hi=bhi, median_error=e.median()))
A2 = pd.DataFrame(rows)
A2.to_csv(os.path.join(OUT, "breathing_windows.csv"), index=False)
for place in ("outdoor", "indoor"):
    for window in ("60 s", "whole stage"):
        log(f"  -- {place}, window {window}")
        s = A2[(A2.place == place) & (A2.window == window)]
        for (meth, dev), g in s.groupby(["method", "device"]):
            p = g[g.kind == "paced"]
            if p.empty:
                continue
            p = p.iloc[0]
            txt = (f"  {meth:31s} {dev:6s} n {p.n:3d}  mean {p.mean_error:5.2f} ({p.mean_error_lo:4.2f}-"
                   f"{p.mean_error_hi:4.2f})  median {p.median_error:5.2f} /min  hits {p.hit_rate:4.0%} "
                   f"({p.hit_lo:.0%}-{p.hit_hi:.0%})")
            for c in ("empty background", "free breathing"):
                q = g[g.kind == c]
                if len(q):
                    q = q.iloc[0]
                    txt += f" | {c}: {q.hit_rate:.0%} ({q.hit_lo:.0%}-{q.hit_hi:.0%}, n {q.n})"
            log(txt)

# ---------------------------------------------------------------- A3
log("")
log("Combined spectrum, whole stages, per session (same windows.csv; replaces the 15/16 for 14.11 typed into")
log("    ci_sensing.py from LOG.md 2026-11-14, whose script oddech_1411.py is not in this repository).")
c = W[(W.method == "combined spectrum") & (W.kind == "breathing") & (W.window == "whole stage")]
A3 = c.groupby(["session", "device"]).agg(stages=("hit", "size"), hits=("hit", "sum"),
                                          max_abs_error=("abs_error_per_min", "max")).reset_index()
A3.to_csv(os.path.join(OUT, "breathing_whole_stage_per_session.csv"), index=False)
for r in A3.itertuples():
    log(f"  {r.session:17s} {r.device:6s} {r.hits}/{r.stages}  max |error| {r.max_abs_error:.2f} /min")
for lab, pat in (("14.11 (both devices, both sites)", "14.11"), ("15.11 (both devices, both sites)", "15.11")):
    s = A3[A3.session.str.contains(pat)]
    k, n = int(s.hits.sum()), int(s.stages.sum())
    lo, hi = wilson(k, n)
    log(f"  {lab}: {k}/{n} (Wilson {lo:.0%}-{hi:.0%})")

# ---------------------------------------------------------------- A5
log("")
log("Bonferroni denominators (read from the code):")
log("  144 = 6 sessions with random order x 4 pairs x 2 devices x 3 methods (gestures_pairs_in_recording.py:199;")
log("        methods: all-signal pattern, reconstructed GPSense, 'NAJLEPSZY' - the third is not in the thesis)")
log("   72 = 6 test days x 2 training sets (S1, S3) x 3 methods x 2 devices, over ALL test days together")
log("        (gestures_scenarios.py:116 via gestures_8class_without_first_session.py); the column name")
log("        'significant_bonferroni_72_per_day' in accuracy_8_classes.csv is misleading - it is 72 in total.")

# ---------------------------------------------------------------- A10
log("")
log("Counting, garden 24.10 (1 vs 2 persons, random order, 10 events, chance 50%).")
for d, dev in DEV.items():
    c = pd.read_csv(os.path.join(RES, "counting_wifi_csi", d, "counting_accuracy.csv"))
    for r in c.itertuples():
        log("  all-signal (CSI)  " + dev + "  " + "  ".join(f"{k}={v}" for k, v in r._asdict().items() if k != "Index"))
    t = pd.read_csv(os.path.join(RES, "counting_mean_signals", d, "number_of_persons_tests.csv"))
    for r in t.itertuples():
        log("  mean of 3 signals " + dev + "  " + "  ".join(f"{k}={v}" for k, v in r._asdict().items() if k != "Index"))
tc = pd.read_csv(os.path.join(RES, "counting_mean_signals", "time_control_mean_counting.csv"))
for r in tc[tc.method == "mean3"].itertuples():
    log(f"  mean of 3 signals {r.device}  {r.item}: {r.acc:.0%} ({r.k}/{r.n}, Wilson {r.lo:.0%}-{r.hi:.0%}), "
        f"permutation p {r.p:.2f}")

with open(os.path.join(OUT, "results.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
