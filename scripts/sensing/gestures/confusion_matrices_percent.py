import argparse
import os
import sys
import time
import warnings
import paths

warnings.filterwarnings("ignore")
_K = 'gesty_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
sys.path.insert(0, paths.CODE)

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

WYN = os.path.join(TU, "wyniki_macierze_procent")
NO_DEC = "brak decyzji"
KOLEJNOSC = ["MACHNIJ_LEWA", "MACHNIJ_PRAWA", "PODNIES_REKE", "PODNIES_NOGE", "KUCNIJ", "WSTAN",
             "OBROT", "OBROT_W_LEWO", "OBROT_W_PRAWO", "IDZ"]
NAZWY = {
    "pl": {"MACHNIJ_LEWA": "machnięcie L", "MACHNIJ_PRAWA": "machnięcie P", "PODNIES_REKE": "ręka w górę",
           "PODNIES_NOGE": "kolano w górę", "KUCNIJ": "przysiad", "WSTAN": "wstawanie", "OBROT": "obrót",
           "OBROT_W_LEWO": "obrót L", "OBROT_W_PRAWO": "obrót P", "IDZ": "chodzenie", NO_DEC: "brak decyzji"},
    "en": {"MACHNIJ_LEWA": "Wave L", "MACHNIJ_PRAWA": "Wave R", "PODNIES_REKE": "Arm up",
           "PODNIES_NOGE": "Knee up", "KUCNIJ": "Squat", "WSTAN": "Stand up", "OBROT": "Turn",
           "OBROT_W_LEWO": "Turn L", "OBROT_W_PRAWO": "Turn R", "IDZ": "Walk", NO_DEC: "No decision"},
}
METODY = {
    "podnosna": ("sygnal = podnosna", "sygnał = podnośna", "signal = subcarrier"),
    "najlepszy": ("NAJLEPSZY", "NAJLEPSZY (metoda główna)", "NAJLEPSZY (main method)"),
    "gpsense": ("GPSense 1:1", "GPSense 1:1", "GPSense 1:1"),
}
ZESTAWY = {
    "1411": dict(pl="test 14.11, trening S3 (wszystko poza testowaną sesją)",
                 en="test 14.11, training S3 (all sessions except the tested one)"),
    "1511": dict(pl="test 15.11, trening S3 (wszystko poza testowaną sesją)",
                 en="test 15.11, training S3 (all sessions except the tested one)"),
    "pierwsze": dict(pl="pierwsze sesje: pokój 17.10, ogród 24.10 — w obrębie dnia (r1 ↔ r2)",
                     en="first sessions: indoor 17.10, outdoor 24.10 — within the day (r1 ↔ r2)"),
}
PIERWSZE = {"pokoj": "1710", "ogrod": "2410"}
DZIEN = {"1710": "17.10", "2410": "24.10"}
TERENY = ("pokoj", "ogrod")
TEREN_OPIS = {"pl": {"pokoj": "pokój", "ogrod": "ogród"}, "en": {"pokoj": "indoor", "ogrod": "outdoor"}}
URZ = ("LC29H", "Pixel")
GPS_METODA_DECYZJE = {"najlepszy": "NAJLEPSZY", "gpsense": "GPSense 1:1 (szablon nr 1)"}


def pct(x, nd=1):
    return f"{100 * x:.{nd}f}".replace(".", ",")


def uloz(prawda, pred, liczba):
    T = pd.DataFrame({"prawda": prawda, "pred": pred, "liczba": np.asarray(liczba, float)})
    T["pred"] = T["pred"].where(T["pred"].notna(), NO_DEC).astype(str)
    T.loc[T["pred"].isin(["None", "nan", ""]), "pred"] = NO_DEC
    T["prawda"] = T["prawda"].astype(str)
    lab = set(T["prawda"]) | (set(T["pred"]) - {NO_DEC})
    klasy = [c for c in KOLEJNOSC if c in lab] + sorted(c for c in lab if c not in KOLEJNOSC)
    M = T.pivot_table(index="prawda", columns="pred", values="liczba", aggfunc="sum", fill_value=0.0)
    M = M.reindex(index=klasy, columns=klasy + [NO_DEC], fill_value=0.0).fillna(0.0)
    if M[NO_DEC].sum() == 0:
        M = M.drop(columns=NO_DEC)
    return M


def procenty(M):
    return M.div(M.sum(axis=1).replace(0, np.nan), axis=0) * 100.0


def trafnosc(M):
    kl = [c for c in M.index if c in M.columns]
    return float(sum(M.loc[c, c] for c in kl) / M.values.sum()) if M.values.sum() else np.nan


def czytaj_csv(tag, plik, log):
    p = os.path.join(TU, f"wyniki_{tag}", plik)
    if os.path.isfile(p):
        return pd.read_csv(p), p
    cz, zr = [], []
    for t in ("sw", "og"):
        q = os.path.join(TU, f"wyniki_{tag}_{tag}{t}", plik)
        if os.path.isfile(q):
            cz.append(pd.read_csv(q))
            zr.append(q)
    if not cz:
        log(f"  MISSING {plik} for {tag} (searched {p} and wyniki_{tag}_{tag}sw|og) - skipping")
        return None, None
    return pd.concat(cz, ignore_index=True), " + ".join(zr)


def z_csv(tag, metody, log):
    T, zr = czytaj_csv(tag, "macierze_8x8.csv", log)
    if T is None:
        return {}
    log(f"\n=== {tag}: {zr}")
    W, zw = czytaj_csv(tag, "wyniki.csv", log)
    T = T[T["trening"].astype(str).str.startswith("S3")]
    out = {}
    for m in metody:
        csv_m = METODY[m][0]
        for (nd, urz), g in T[T["metoda"] == csv_m].groupby(["nowy_dzien", "urz"], sort=False):
            teren = str(nd).split()[0]
            M = uloz(g["prawda"], g["pred"], g["liczba"])
            acc = trafnosc(M)
            spr = ""
            if W is not None:
                w = W[(W["nowy_dzien"] == nd) & (W["urz"] == urz) & (W["metoda"] == csv_m)
                      & W["trening"].astype(str).str.startswith("S3")]
                if len(w):
                    a0 = float(w["trafnosc"].iloc[0])
                    spr = (f"; wyniki.csv {pct(a0)}% -> " + ("ZGODNE" if abs(a0 - acc) < 1e-3 else "ROZNE! sprawdzic"))
            log(f"  {nd} | {urz} | {METODY[m][1]}: n {M.values.sum():.0f}, accuracy from matrix {pct(acc)}%{spr}")
            out[(teren, urz, m)] = dict(M=M, dzien=str(nd).split()[-1], acc=acc, n=float(M.values.sum()))
    return out


def pred_najlepszy(GG, dane):
    X, y, rnd = GG.zbierz(dane, "sektory", ("z",))
    klasy = sorted(set(y))
    yt, yp = [], []
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        trm, tem = rnd == tr, rnd == te
        C, w = GG.srodki(X, y, trm, klasy, True)
        for x, yy in zip(X[tem], y[tem]):
            uz = np.isfinite(x).all(0) & (w > 0)
            yt.append(yy)
            if not uz.any():
                yp.append(NO_DEC)
                continue
            dd = [np.sum(w[uz] * np.sum((x[:, uz] - C[k][:, uz]) ** 2, 0)) for k in range(len(klasy))]
            yp.append(klasy[int(np.argmin(dd))])
    return np.array(yt, dtype=object), np.array(yp, dtype=object)


def pred_gpsense(GG, dane, os_, k_sz=0):
    yt, yp = [], []
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        sz = {}
        for d in dane:
            for c in np.unique(d["y"]):
                idx = np.flatnonzero((np.asarray(d["rnd"]) == tr) & (np.asarray(d["y"]) == c))
                if len(idx):
                    sz[c] = (d, idx[min(k_sz, len(idx) - 1)])
        for d in dane:
            for nr in np.flatnonzero(np.asarray(d["rnd"]) == te):
                p, _, _ = GG.gpsense_klasyfikuj(d, nr, sz, os_)
                yt.append(d["y"][nr])
                yp.append(NO_DEC if p is None else p)
    return np.array(yt, dtype=object), np.array(yp, dtype=object)


def pred_podnosna(M3, dane):
    rnd = np.concatenate([np.asarray(d["rnd"]).astype(str) for d in dane])
    y = np.concatenate([np.asarray(d["y"], dtype=object) for d in dane])
    yt, yp = [], []
    for tr, te in (("r1", "r2"), ("r2", "r1")):
        trm, tem = rnd == tr, rnd == te
        _, pred, _ = M3.klasyfikuj_rozklad(dane, trm, tem, "z")
        pm = np.asarray(pred, dtype=object)
        if pm.ndim > 1:
            pm = np.array([pd.Series(pm[:, i]).mode(dropna=False).iloc[0] for i in range(pm.shape[1])], dtype=object)
        yt += list(y[tem])
        yp += [NO_DEC if (p is None or (isinstance(p, float) and np.isnan(p))) else p for p in pm]
    return np.array(yt, dtype=object), np.array(yp, dtype=object)


def plik_decyzji():
    for p in (os.path.join(TU, "..", "gpsense_gesty", "wyniki", "decyzje.csv"),
              os.path.join(TU, "wyniki", "decyzje.csv"),
              os.path.join(paths.inz_root(), "gpsense_gesty", "wyniki", "decyzje.csv")):
        if os.path.isfile(p):
            return os.path.normpath(p)
    return None


def regresja(dz, dev, met_csv, ok, plik):
    if plik is None:
        return "decyzje.csv (gpsense_gestures) not found - regression skipped"
    d = pd.read_csv(plik, dtype={"dzien": str})
    q = d[(d.dzien == dz) & (d.urz == dev) & (d.zadanie == "8 klas") & (d.metoda == met_csv)].sort_values("nr")
    if len(q) != len(ok):
        return f"REGRESSION: different number of decisions ({len(q)} in decyzje.csv vs {len(ok)}) - check"
    same = int((q.ok.to_numpy() == ok.astype(int)).sum())
    return f"regresja vs decyzje.csv: {same}/{len(ok)} zgodnych" + ("" if same == len(ok) else "  <-- SPRAWDZIC")


def pierwsze(metody, log):
    import gestures_new_day_3methods as M3
    N, GG, DG = M3.N, M3.GG, M3.DG
    plik = plik_decyzji()
    log(f"\n=== first sessions (within a day); decyzje.csv for regression: {plik}")
    out = {}
    for teren, dz in PIERWSZE.items():
        for dev in URZ:
            dane = [N.wczytaj(dz, s, dev, log) for s in DG.SESJE]
            if any(d is None for d in dane):
                log(f"  {teren} {DZIEN[dz]} {dev}: some sessions missing - skipping")
                continue
            os_ = getattr(GG, "OS_OSOBY", {}).get(dz, M3.OS_TEREN[teren])
            for m in metody:
                t0 = time.time()
                try:
                    if m == "najlepszy":
                        yt, yp = pred_najlepszy(GG, dane)
                    elif m == "gpsense":
                        yt, yp = pred_gpsense(GG, dane, os_)
                    else:
                        yt, yp = pred_podnosna(M3, dane)
                except Exception as e:
                    log(f"  {teren} {DZIEN[dz]} {dev} {METODY[m][1]}: ERROR {type(e).__name__}: {e}")
                    continue
                ok = np.array([a == b for a, b in zip(yt, yp)])
                reg = regresja(dz, dev, GPS_METODA_DECYZJE[m], ok, plik) if m in GPS_METODA_DECYZJE else \
                    "nowe (brak wczesniejszego wyniku w obrebie dnia)"
                M = uloz(yt, yp, np.ones(len(yt)))
                log(f"  {teren} {DZIEN[dz]} | {dev} | {METODY[m][1]}: n {len(yt)}, accuracy {pct(ok.mean())}%, "
                    f"no decision {int(np.sum(yp == NO_DEC))}; {reg}  [{time.time() - t0:.0f} s]")
                out[(teren, dev, m)] = dict(M=M, dzien=DZIEN[dz], acc=float(ok.mean()), n=float(len(yt)))
    return out


def rysuj(r, zestaw, teren, dev, m, jez, dpi):
    R = procenty(r["M"]).fillna(0.0)
    R = R.drop(columns=NO_DEC, errors="ignore")
    nz = NAZWY[jez]
    with plt.rc_context(matplotlib.rcParamsDefault):
        fig, ax = plt.subplots(figsize=(6.2, 6))
        ax.imshow(R.values, cmap="Blues", vmin=0, vmax=100)
        for a in range(R.shape[0]):
            for b in range(R.shape[1]):
                v = R.values[a, b]
                ax.text(b, a, f"{v:.0f}%", ha="center", va="center", color="white" if v > 50 else "black")
        ax.set_xticks(range(R.shape[1]))
        ax.set_xticklabels([nz.get(c, c) for c in R.columns], rotation=45, ha="right")
        ax.set_yticks(range(R.shape[0]))
        ax.set_yticklabels([nz.get(c, c) for c in R.index])
        if jez == "pl":
            ax.set_xlabel("Rozpoznany gest")
            ax.set_ylabel("Prawdziwy gest")
            ax.set_title(f"{dev}, trafność {pct(r['acc'])}%")
        else:
            ax.set_xlabel("Predicted gesture")
            ax.set_ylabel("True gesture")
            ax.set_title(f"{dev}, accuracy {100 * r['acc']:.1f}%")
        fig.tight_layout()
        p = os.path.join(WYN, f"macierz_{zestaw}_{m}_{teren}_{dev}.png")
        fig.savefig(p, dpi=dpi)
        plt.close(fig)
    return p


def tabela_md(r, teren, dev, m, zestaw):
    R = procenty(r["M"]).fillna(0.0)
    nz = NAZWY["pl"]
    gl = [f"**{METODY[m][1]} — {TEREN_OPIS['pl'][teren]} {r['dzien']} — {dev}** "
          f"(trafność {pct(r['acc'])}%, n = {r['n']:.0f}; {ZESTAWY[zestaw]['pl']})", "",
          "| prawdziwy \\ rozpoznany | " + " | ".join(nz.get(c, c) for c in R.columns) + " |",
          "|---|" + "---|" * R.shape[1]]
    for k, row in R.iterrows():
        gl.append(f"| {nz.get(k, k)} | " + " | ".join(f"{v:.0f}%" for v in row.values) + " |")
    return "\n".join(gl) + "\n"


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--zestawy", nargs="+", choices=list(ZESTAWY), default=list(ZESTAWY))
    ap.add_argument("--metody", nargs="+", choices=list(METODY), default=list(METODY))
    ap.add_argument("--ang", action="store_true", help="figure captions in English")
    ap.add_argument("--dpi", type=int, default=200)
    a = ap.parse_args()
    jez = "en" if a.ang else "pl"
    os.makedirs(WYN, exist_ok=True)
    lines = []

    def log(x=""):
        print(x, flush=True)
        lines.append(x)

    t0 = time.time()
    log(f"confusion_matrices_percent.py v1.3 - {time.strftime('%Y-%m-%d %H:%M')}; sets {a.zestawy}; methods {a.metody}")
    md, dl = ["# Gesture confusion matrices (% of repetitions of the true class; row = 100%)\n"], []
    for z in a.zestawy:
        wyn = pierwsze(a.metody, log) if z == "pierwsze" else z_csv(z, a.metody, log)
        if not wyn:
            continue
        md.append(f"\n## {ZESTAWY[z]['pl']}\n")
        for m in a.metody:
            if not any(k[2] == m for k in wyn):
                continue
            for teren in TERENY:
                for dev in URZ:
                    r = wyn.get((teren, dev, m))
                    if r is None:
                        continue
                    log(f"  figure: {rysuj(r, z, teren, dev, m, jez, a.dpi)}")
                    md.append(tabela_md(r, teren, dev, m, z))
                    R = procenty(r["M"])
                    for k in R.index:
                        for c in R.columns:
                            dl.append(dict(zestaw=z, teren=teren, dzien=r["dzien"], urz=dev, metoda=METODY[m][1],
                                           prawda=k, rozpoznany=c, procent=round(float(R.loc[k, c]), 2),
                                           liczba=round(float(r["M"].loc[k, c]), 3), trafnosc=round(r["acc"], 4)))
    open(os.path.join(WYN, "tabele.md"), "w", encoding="utf-8").write("\n".join(md))
    pd.DataFrame(dl).to_csv(os.path.join(WYN, "macierze_procent.csv"), index=False, encoding="utf-8-sig")
    log(f"\nTime: {time.time() - t0:.0f} s; results: {WYN}")
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()