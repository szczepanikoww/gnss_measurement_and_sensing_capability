import argparse
import csv
import os

import numpy as np
import paths

REPO = paths.REPO
R_EARTH = 6378137.0
GROUND_TRUTH = (50.0803865, 19.9201733, 256.858)


def load_fix(path):
    lat, lon, h = [], [], []
    for line in open(path, encoding="utf-8"):
        if line.startswith("%"):
            continue
        p = line.split()
        if len(p) > 5 and p[5] == "1":
            lat.append(float(p[2]))
            lon.append(float(p[3]))
            h.append(float(p[4]))
    return np.array(lat), np.array(lon), np.array(h)


def errors(v, ref):
    dn = np.radians(v[0] - ref[0]) * R_EARTH
    de = np.radians(v[1] - ref[1]) * R_EARTH * np.cos(np.radians(ref[0]))
    return np.hypot(dn, de), v[2] - ref[2]


def main():
    ap = argparse.ArgumentParser(description="LC29H live RTK Fix epochs in Krakow vs ground truth, other-day and same-day median")
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    base = os.path.join(a.repo, "measurement_accuracy", "krakow_urban")
    days = {"05": "2026-10-05", "06": "2026-10-06"}
    data = {d: load_fix(os.path.join(base, folder, "lc29h", "rtk_live", f"rtk_{d}10.pos")) for d, folder in days.items()}
    med = {d: tuple(float(np.median(x)) for x in v) for d, v in data.items()}
    rows = []
    for d, other in (("05", "06"), ("06", "05")):
        for label, ref in (("ground truth (mean of both days)", GROUND_TRUTH),
                           (f"median of {other}.10 only (other day)", med[other]),
                           (f"median of {d}.10 only (same day)", med[d])):
            H, du = errors(data[d], ref)
            rows.append([f"{d}.10", label, len(H), f"{np.percentile(H, 50):.4f}", f"{np.percentile(H, 95):.4f}",
                         f"{H.mean():.4f}", f"{100 * np.mean(H < 0.1):.1f}", f"{np.percentile(np.abs(du), 50):.4f}",
                         f"{np.percentile(np.abs(du), 95):.4f}"])
    out = a.out or os.path.join(a.repo, "results", "measurement_accuracy", "receiver_positioning", "lc29h",
                                "reference_cross_day.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["day", "reference", "n_fix", "H50_m", "H95_m", "mean_H_m", "below_10cm_pct", "U50_m", "U95_m"])
        w.writerows(rows)
    dn = np.radians(med["05"][0] - med["06"][0]) * R_EARTH
    de = np.radians(med["05"][1] - med["06"][1]) * R_EARTH * np.cos(np.radians(GROUND_TRUTH[0]))
    print(f"daily medians differ: N {100 * dn:.1f} cm, E {100 * de:.1f} cm, U {100 * (med['05'][2] - med['06'][2]):.1f} cm")
    for r in rows:
        print("  ".join(str(x) for x in r))
    print("written:", out)


if __name__ == "__main__":
    main()
