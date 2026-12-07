"""One summary table: every gesture method x every upsampling method (1 Hz -> 25 Hz), LC29H and Pixel.

Reads accuracy_by_method_pooled.csv from the two folders in results/sensing/upsampling_methods/ and writes
results/sensing/upsampling_methods/TABLE.md. Values = accuracy over all pairs pooled (960 decisions per receiver;
GPSense: template k = 0); * = difference vs raw 1 Hz significant (McNemar, Bonferroni).
"""
import os

import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "results", "sensing", "upsampling_methods")
METODY = [("upsampling_gestures", "GPSense"),
          ("upsampling_gestures_subcarrier", "signal = subcarrier")]
DEV = ("LC29H", "Pixel")


def pct(r):
    return f"{r.accuracy * 100:.1f}%" + ("*" if bool(r.significant_vs_raw_bonf) else "")


def main():
    kol, kolejnosc, etyk = {}, None, None
    for folder, nazwa in METODY:
        P = pd.read_csv(os.path.join(ROOT, folder, "accuracy_by_method_pooled.csv"))
        if kolejnosc is None:
            kolejnosc = list(dict.fromkeys(P.method))
            etyk = dict(zip(P.method, P.method_label))
        for dev in DEV:
            Q = P[P.device == dev].set_index("method")
            kol[f"{nazwa}, {dev}"] = [pct(Q.loc[m]) for m in kolejnosc]
    naglowek = ["Upsampling"] + list(kol)
    lines = ["# Gestures: accuracy by classifier and by upsampling method (1 Hz -> 25 Hz)", "",
             "| " + " | ".join(naglowek) + " |", "|" + "---|" * len(naglowek)]
    for i, m in enumerate(kolejnosc):
        lines.append("| " + " | ".join([etyk[m]] + [v[i] for v in kol.values()]) + " |")
    lines += ["", "Pooled accuracy of the 24 pairs within a recording (6 sessions x 4 recordings, 960 decisions per "
              "receiver; GPSense: template k = 0). * = difference vs raw 1 Hz significant (McNemar, Bonferroni). "
              "Details (CI, mean of pairs, outdoor / indoor) in accuracy_by_method_pooled.csv in each folder.", ""]
    out = os.path.join(ROOT, "TABLE.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("written", out)


if __name__ == "__main__":
    main()
