# -*- coding: utf-8 -*-
"""ppk_stats.py (03.12.2026) - statistics of the PPK runs of scripts/measurement_accuracy/ppk_rtklib.ps1 (goal 1, chapter 4).

References as in chapter 4: Krakow = ground truth of measurement_accuracy/reference/reference.md; 03.10 = median of
the LC29H live RTK Fix epochs of the session. Horizontal error, H50 / H95 with 95% CI from a moving-block bootstrap
(900 s blocks, 500 resamples, percentile). PPK statistics use all epochs of each .pos file. The chipset fix of the
Pixel is trimmed to the session window (first..last LC29H live RTK epoch), as in table 4.1.
Reads and reference computation come from figures_goal1_v4/v5.py (goal-1 figure code of the thesis, not part of
this repository; set GOAL1_FIGURES to its folder).
Output: results/measurement_accuracy/rtklib_ppk/ppk_stats.csv + printout.

Run:  GOAL1_FIGURES=<folder> python scripts/run.py ppk_stats
"""
import csv
import os
import sys

import numpy as np

sys.path.insert(0, os.environ.get("GOAL1_FIGURES", ""))
import figures_goal1_v4 as v4  # noqa: E402  (read_pos, herr, block_ci)
import figures_goal1_v5 as v5  # noqa: E402  (load: references + trimmed chipset fix)

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
M = os.path.join(REPO, "measurement_accuracy")
OUT = os.path.join(REPO, "results", "measurement_accuracy", "rtklib_ppk")
DAYS = {"0310": ("Open sky, first session", r"open_sky_swietokrzyskie\2026-10-03"),
        "0510": ("Urban, first session", r"krakow_urban\2026-10-05"),
        "0610": ("Urban, second session", r"krakow_urban\2026-10-06")}
RUNS = (("lc29h", "ppk_lc29h"), ("lc29h", "ppk_lc29h_l1e1"), ("pixel", "ppk_pixel_mask35"),
        ("pixel", "ppk_pixel_float_mask25"), ("pixel", "ppk_pixel_float_nomask"))
BLOCK = 900


def stats(h):
    r = dict(n=len(h))
    for nm, f in (("H50", np.median), ("H95", lambda x: np.percentile(x, 95))):
        lo, hi = v4.block_ci(h, f, block=BLOCK)
        r[nm], r[nm + "_lo"], r[nm + "_hi"] = float(f(h)), lo, hi
    r["below10_pct"] = 100 * float(np.mean(h < 0.1))
    return r


def header(p):
    opts = {}
    for line in open(p, encoding="utf-8", errors="ignore"):
        if not line.startswith("%"):
            break
        if ":" in line:
            k, v = line[1:].split(":", 1)
            opts[k.strip()] = v.strip()
    return opts


def main():
    S = {s["name"]: s for s in v5.load()}
    rows = []
    for d, (name, folder) in DAYS.items():
        s = S[name]
        rows.append(dict(session=name, run="pixel_chipset_fix", subset="all", fix_share_pct="", **stats(s["hp"])))
        for dev, run in RUNS:
            p = os.path.join(M, folder, dev, "rtklib_ppk", f"{run}_{d}.pos")
            o = header(p)
            t, la, lo, q = v4.read_pos(p)
            h = v4.herr(la, lo, s["ref"])
            fix = q == 1
            info = dict(fix_share_pct=round(100 * fix.mean(), 1), mean_sats=round(float(np.mean(
                [int(l.split()[6]) for l in open(p, encoding="utf-8", errors="ignore") if not l.startswith("%")])), 1),
                freqs=o.get("freqs", ""), navsys=o.get("navi sys", ""), ambres=o.get("amb res", ""))
            rows.append(dict(session=name, run=run, subset="all", **stats(h), **info))
            if fix.sum() > BLOCK:
                rows.append(dict(session=name, run=run, subset="fix", **stats(h[fix]), **info))
            elif fix.any():
                rows.append(dict(session=name, run=run, subset="fix", n=int(fix.sum()), H50=float(np.median(h[fix])),
                                 below10_pct=100 * float(np.mean(h[fix] < 0.1)), **info))
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(os.path.join(OUT, "ppk_stats.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    for r in rows:
        ci = lambda k: f"[{r[k + '_lo']:.3f}, {r[k + '_hi']:.3f}]" if k + "_lo" in r else ""
        h95 = f"H95 {r['H95']:8.3f} {ci('H95')}" if "H95" in r else ""
        print(f"{r['session']:24s} {r['run']:24s} {r['subset']:3s} n {r['n']:6d} fix {r.get('fix_share_pct', '')!s:>5}% "
              f"sats {r.get('mean_sats', '')!s:>4}  H50 {r['H50']:8.3f} {ci('H50')}  {h95}  <10cm {r['below10_pct']:5.1f}%")


if __name__ == "__main__":
    main()
