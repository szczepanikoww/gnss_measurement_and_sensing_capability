import os
import re
from math import sqrt

import numpy as np
import pandas as pd
import paths

Z = 1.959964
BG_SECONDS = 480.0
STAGE_LEN = {"negatyw": 30, "odl10": 30, "odl15": 30, "czas10": 10, "czas5": 5, "czas3": 3, "czas1": 1}
STAGE_EN = {"negatyw": "person aside (control)", "odl10": "person 1.0 m", "odl15": "person 1.5 m",
            "czas10": "occlusion 10 s", "czas5": "occlusion 5 s", "czas3": "occlusion 3 s", "czas1": "occlusion 1 s"}
CLS = {"MACHNIJ_LEWA": "Wave L", "MACHNIJ_PRAWA": "Wave R", "PODNIES_REKE": "Arm up", "PODNIES_NOGE": "Knee up",
       "KUCNIJ": "Squat", "WSTAN": "Stand up", "OBROT": "Turn", "IDZ": "Walk"}
PLACE = {"pokoj": "Indoor", "ogrod": "Outdoor"}
METHOD = {"sygnal = podnosna": "signal = subcarrier", "sygnał = podnośna": "signal = subcarrier",
          "GPSense 1:1": "GPSense 1:1"}


def wilson(p, n):
    if not n or not np.isfinite(p):
        return np.nan, np.nan
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(c - h, 0.0), min(c + h, 1.0)


def hanley(a, n_pos, n_neg):
    if not (np.isfinite(a) and n_pos and n_neg):
        return np.nan, np.nan
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    se = sqrt(max(a * (1 - a) + (n_pos - 1) * (q1 - a * a) + (n_neg - 1) * (q2 - a * a), 0.0) / (n_pos * n_neg))
    return max(a - Z * se, 0.0), min(a + Z * se, 1.0)


def presence(FT, root):
    v = FT._parse_v3(paths.stary("dane", "1710", "malina", "20261017_150004_sw-a", "tabela_a_v3.txt"))
    rows = []
    for (dev, st), (a, k, n) in v.items():
        if st not in STAGE_LEN:
            continue
        nn = int(BG_SECONDS // STAGE_LEN[st])
        lo, hi = hanley(a, n, nn)
        rows.append(dict(section="presence", place="Indoor 17.10", device=dev, item=STAGE_EN[st], key=st,
                         measure="AUC", value=a, lo=lo, hi=hi, n=n, n_neg=nn, chance=0.5,
                         source="tabela_a_v3.txt (M = 3)"))
    return rows


def counting(FT, root):
    path = paths.stary("skrypty", "zliczanie_podnosne", "wyniki", "raport.txt")
    r = FT._parse_podnosne(path)
    ev, ses, dev = {}, None, None
    for line in open(path, encoding="utf-8", errors="ignore"):
        m = re.match(r"^(b2?): ", line)
        ses = m.group(1) if m else ses
        m = re.match(r"^--- (LC29H|Pixel):.*zdarzen (\d+),.*spoczynkow do kontroli (\d+)", line)
        if m and ses:
            ev[(ses, m.group(1))] = (int(m.group(2)), int(m.group(3)))
    rows = []
    for (ses, dev), d in r.items():
        n, nc = ev[(ses, dev)]
        for item, val, nn in (("number of persons", d["acc"] / 100, n), ("time control", d["ctrl"] / 100, nc)):
            lo, hi = wilson(val, nn)
            rows.append(dict(section="counting", place="Indoor 17.10, 1/2/3" if ses == "b" else "Outdoor 24.10, 1/2",
                             device=dev, item=item, key=ses, measure="accuracy", value=val, lo=lo, hi=hi, n=nn,
                             n_neg=np.nan, chance=1 / 3 if ses == "b" else 0.5, source="zliczanie_podnosne/wyniki/raport.txt"))
    return rows


def gestures_auc(root):
    d = pd.read_csv(paths.stary("skrypty", "gesty_podnosne", "wyniki_obrot", "wyniki_klasy.csv"))
    rows = []
    for r in d.itertuples():
        nn = int(d[(d.sesja == r.sesja) & (d.urz == r.urz) & (d.klasa != r.klasa)].n.sum())
        for col, item in (("auc_in", "class vs other classes"), ("auc_lv", "level control")):
            a = getattr(r, col)
            lo, hi = hanley(a, int(r.n), nn)
            rows.append(dict(section="gestures, within the day", place=("Indoor 17.10" if r.dzien == 1710 else "Outdoor 24.10"),
                             device=r.urz, item=f"{CLS[r.klasa]}: {item}", key=f"{r.klasa}|{col}", measure="AUC",
                             value=a, lo=lo, hi=hi, n=int(r.n), n_neg=nn, chance=0.5,
                             source="gesty_podnosne/wyniki_obrot/wyniki_klasy.csv"))
    return rows


def gestures_acc(root, out):
    rows = []
    f = os.path.join(out, "gestures", "confusion_matrices", "macierze_procent.csv")
    if os.path.isfile(f):
        d = pd.read_csv(f)
        g = d[d.zestaw == "pierwsze"].groupby(["teren", "dzien", "urz", "metoda"]).agg(n=("liczba", "sum"), acc=("trafnosc", "first"))
        for (teren, dz, urz, met), r in g.iterrows():
            lo, hi = wilson(r.acc, r.n)
            rows.append(dict(section="gestures, 8 classes, within the day", place=f"{PLACE[teren]} {dz}", device=urz,
                             item=METHOD.get(met, met), key="within", measure="accuracy", value=r.acc, lo=lo, hi=hi,
                             n=int(r.n), n_neg=np.nan, chance=0.125, source="confusion_matrices/macierze_procent.csv"))
    G = paths.stary("skrypty", "gesty_nowy_dzien")
    for sub, pref in (("wyniki_3metody", "B "), ("wyniki_1411", "S3"), ("wyniki_1511", "S3")):
        p = os.path.join(G, sub, "wyniki.csv")
        if not os.path.isfile(p):
            continue
        d = pd.read_csv(p)
        d = d[d.trening.astype(str).str.startswith(pref) & d.metoda.isin(["sygnal = podnosna", "GPSense 1:1"])]
        for r in d.itertuples():
            teren, dz = str(r.nowy_dzien).split()
            lo, hi = wilson(float(r.trafnosc), int(r.n))
            rows.append(dict(section="gestures, 8 classes, another day", place=f"{PLACE[teren]} {dz}", device=r.urz,
                             item=METHOD[r.metoda], key="transfer", measure="accuracy", value=float(r.trafnosc), lo=lo,
                             hi=hi, n=int(r.n), n_neg=np.nan, chance=0.125,
                             source=f"gesty_nowy_dzien/{sub}/wyniki.csv (training: all other sessions)"))
    return rows


def breathing(out):
    rows = []
    f = os.path.join(out, "breathing", "gpsense_1511", "etapy.csv")
    if os.path.isfile(f):
        d = pd.read_csv(f)
        for col, item in (("czestosc_py_trafia", "combined spectrum (blind rate)"), ("gpsense_trafia", "GPSense 1:1")):
            k, n = int(d[col].sum()), len(d)
            lo, hi = wilson(k / n, n)
            rows.append(dict(section="breathing, stages within 1 /min", place="15.11, indoor + outdoor", device="both",
                             item=item, key=col, measure="share of stages", value=k / n, lo=lo, hi=hi, n=n, n_neg=np.nan,
                             chance=np.nan, source="breathing/gpsense_1511/etapy.csv"))
    lo, hi = wilson(15 / 16, 16)
    rows.append(dict(section="breathing, stages within 1 /min", place="14.11, indoor + outdoor", device="both",
                     item="combined spectrum (blind rate)", key="1411", measure="share of stages", value=15 / 16, lo=lo,
                     hi=hi, n=16, n_neg=np.nan, chance=np.nan, source="LOG.md, entry 2026-11-14 (15/16)"))
    return rows


def build(FT, root, out):
    rows = presence(FT, root) + counting(FT, root) + gestures_auc(root) + gestures_acc(root, out) + breathing(out)
    T = pd.DataFrame(rows)
    d = os.path.join(out, "tables")
    os.makedirs(d, exist_ok=True)
    T.drop(columns="key").to_csv(os.path.join(d, "t3_sensing_ci.csv"), index=False, encoding="utf-8-sig")
    L = ["# Table: sensing results with 95% confidence intervals (ci_sensing.py v1)\n",
         "Accuracy and shares: Wilson interval. AUC: Hanley & McNeil (1982). The intervals are nominal: repetitions "
         "of one session are treated as independent; they describe that session (one person, one day), not other "
         "days. Presence: 6 events per stage; negatives counted as non-overlapping background windows. An interval "
         "that contains the chance level means the result cannot be told from guessing.\n"]
    for sec, g in T.groupby("section", sort=False):
        L += [f"\n## {sec}\n", "| Place | Device | Item | Measure | Value | 95% CI | n | Chance |", "|---|---|---|---|---|---|---|---|"]
        for r in g.itertuples():
            pct = r.measure != "AUC"
            f = (lambda v: f"{100 * v:.0f}%") if pct else (lambda v: f"{v:.2f}")
            nn = f"{r.n}" + (f" / {int(r.n_neg)}" if np.isfinite(r.n_neg) else "")
            L.append(f"| {r.place} | {r.device} | {r.item} | {r.measure} | {f(r.value)} | {f(r.lo)}-{f(r.hi)} | {nn} | "
                     f"{f(r.chance) if np.isfinite(r.chance) else '-'} |")
    open(os.path.join(d, "t3_sensing_ci.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    return T
