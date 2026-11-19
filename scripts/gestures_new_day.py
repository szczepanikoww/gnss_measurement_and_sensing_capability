import os, sys, math, time, warnings, argparse
import paths
warnings.filterwarnings("ignore")
_K = 'gesty_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE); sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
import gpsense_gestures as GG

DG = GG.DG
STARE = {"1710": "pokoj", "2410": "ogrod"}
STARE_OPIS = {"1710": "pokoj 17.10", "2410": "ogrod 24.10"}
TERENY = ("pokoj", "ogrod")
N_PERM = 10000
WYN = os.path.join(TU, "wyniki_nowy_dzien")
rng = np.random.default_rng(13)
PARY = {"g1": "machniecie L / P", "g2": "reka / kolano", "g3": "przysiad / wstawanie", "g4": "obrot / chodzenie"}


def binom_p(k, n, p0):
    return float(sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(k, n + 1)))


def cechy_X(dane, tryb="sektory", pola=("z",)):
    X, y, _ = GG.zbierz(dane, tryb, pola)
    return X, y


def klasyfikuj(X, y, trm, tem, y_tr=None):
    yf = y.copy()
    if y_tr is not None:
        yf[trm] = y_tr
    klasy = sorted(set(yf[trm]))
    C, w = GG.srodki(X, yf, trm, klasy)
    pred = []
    for x in X[tem]:
        uz = np.isfinite(x).all(0) & (w > 0)
        if not uz.any():
            pred.append(None)
            continue
        dd = [np.sum(w[uz] * np.sum((x[:, uz] - C[k][:, uz]) ** 2, 0)) for k in range(len(klasy))]
        pred.append(klasy[int(np.argmin(dd))])
    pred = np.array(pred, dtype=object)
    return pred == y[tem], pred, y[tem]


def maski(trening, test):
    n_s = sum(len(d["y"]) for d in trening)
    n = n_s + sum(len(d["y"]) for d in test)
    trm = np.arange(n) < n_s
    grupy = np.concatenate([np.char.add(f"{j}_", np.asarray(d["rnd"], dtype=str)) for j, d in enumerate(test)])
    return trm, ~trm, grupy


def permutacja(pred, prawda, grupy, n_perm):
    acc0 = np.mean(pred == prawda)
    accs = np.empty(n_perm)
    for b in range(n_perm):
        yp = prawda.copy()
        for g in np.unique(grupy):
            m = grupy == g
            yp[m] = rng.permutation(prawda[m])
        accs[b] = np.mean(pred == yp)
    return float((1 + np.sum(accs >= acc0)) / (1 + n_perm)), float(np.percentile(accs, 95))


def wczytaj(dz, s, dev, log):
    try:
        d = DG.sesja(dz, s, dev)
    except (IndexError, FileNotFoundError, KeyError, ValueError) as e:
        log(f"  {DG.DNI.get(dz, dz)} {dev} {s}: no data / data error ({e!r}) - skipping")
        return None
    if d is None:
        return None
    GG.przygotuj(d)
    return d


def regresja(log):
    log("REGRESSION: classify(training r1, test r2) vs first half of GG.najlepszy_zadanie (r1 -> r2)")
    zle = 0
    for dz in STARE:
        for dev in ("LC29H", "Pixel"):
            for s in DG.SESJE:
                d = wczytaj(dz, s, dev, log)
                if d is None:
                    continue
                for tryb in ("sektory", "sygnaly"):
                    ref = GG.najlepszy_zadanie([d], tryb=tryb)
                    rnd = np.asarray(d["rnd"])
                    ok, _, _ = klasyfikuj(*cechy_X([d], tryb), rnd == "r1", rnd == "r2")
                    zg = np.array_equal(ok, ref[:len(ok)])
                    zle += not zg
                    log(f"  {STARE_OPIS[dz]} {dev} {s} {tryb}: {ok.mean():.1%} vs {ref[:len(ok)].mean():.1%} "
                        f"{'consistent' if zg else 'DIFFERENT!'}")
    log(f"Regression: {'all consistent' if zle == 0 else f'{zle} inconsistent - do NOT use the results'}")


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--nowy", nargs="+", default=[], metavar="DDMM=teren",
                    help="new days: folder in dane\\ = room / garden, e.g. 2011=garden 2111=room")
    ap.add_argument("--szybko", action="store_true", help="no permutations")
    ap.add_argument("--regresja", action="store_true", help="only a consistency test on the old data")
    a = ap.parse_args()
    os.makedirs(WYN, exist_ok=True)
    lines = []

    def log(x=""):
        print(x, flush=True)
        lines.append(x)

    t0 = time.time()
    log("gestures_new_day.py v1 - " + time.strftime("%Y-%m-%d %H:%M"))
    if a.regresja:
        regresja(log)
        open(os.path.join(WYN, "raport_regresja.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
        return
    if not a.nowy:
        sys.exit("Give --nowy DDMM=terrain (e.g. --nowy 2011=ogrod) or --regresja")
    nowe_dni = {}
    for x in a.nowy:
        dz, _, ter = x.partition("=")
        if ter not in TERENY:
            sys.exit(f"--nowy {x}: terrain must be pokoj or ogrod")
        if not os.path.isdir(os.path.join(DG.DANE, dz)):
            sys.exit(f"Missing folder {os.path.join(DG.DANE, dz)}")
        nowe_dni[dz] = ter
        DG.DNI[dz] = f"{ter} {dz[:2]}.{dz[2:]}"
    n_perm = 0 if a.szybko else N_PERM
    log(f"old: {', '.join(STARE_OPIS.values())}; new: {', '.join(DG.DNI[d] for d in nowe_dni)}; "
        f"permutacje {n_perm}")

    D = {}
    for dz in list(STARE) + list(nowe_dni):
        for dev in ("LC29H", "Pixel"):
            for s in DG.SESJE:
                d = wczytaj(dz, s, dev, log)
                if d is not None:
                    D[(dz, dev, s)] = d
                    kl = pd.Series(d["y"]).value_counts().to_dict()
                    log(f"  {DG.DNI.get(dz, dz)} {dev} {s}: {len(d['y'])} reps {kl}, signals {len(d['syg'])}")

    ZAD = [(f"{s} {PARY[s]}", (s,), 0.5) for s in DG.SESJE] + [("4 klasy (g3+g4)", ("g3", "g4"), 0.25),
                                                                 ("8 klas (g1-g4)", DG.SESJE, 0.125)]
    METODY = [("NAJLEPSZY", "sektory", ("z",)), ("wariant (3') per sygnal", "sygnaly", ("z",)),
              ("kontrola: poziom C/N0 przed gestem", "sektory", ("lev",))]
    wiersze, decyzje, macierze = [], [], []
    for dz_n, ter in nowe_dni.items():
        for dev in ("LC29H", "Pixel"):
            for zad, ss, szansa in ZAD:
                nowe = [D.get((dz_n, dev, s)) for s in ss]
                if any(x is None for x in nowe):
                    continue
                ZR = {"ten sam teren": [dz for dz, t in STARE.items() if t == ter], "oba stare dni": list(STARE)}
                log(f"\n{DG.DNI[dz_n]} | {dev} | {zad}  (test n {sum(len(d['y']) for d in nowe)}, chance {szansa:.0%})")
                for zr, dni in ZR.items():
                    stare = [D[(dz, dev, s)] for dz in dni for s in ss if (dz, dev, s) in D]
                    if len(stare) < len(ss) * len(dni):
                        log(f"  training '{zr}': some old sessions missing - skipping")
                        continue
                    dane = stare + nowe
                    trm, tem, grupy = maski(stare, nowe)
                    for met, tryb, pola in METODY:
                        X, y = cechy_X(dane, tryb, pola)
                        ok, pred, prawda = klasyfikuj(X, y, trm, tem)
                        k, n = int(ok.sum()), len(ok)
                        pp = p95 = np.nan
                        if n_perm:
                            pp, p95 = permutacja(pred, prawda, grupy, n_perm)
                        glowne = met == "NAJLEPSZY" and zr == "ten sam teren"
                        wiersze.append(dict(nowy_dzien=DG.DNI[dz_n], urz=dev, zadanie=zad, trening=zr,
                                            trening_dni=" + ".join(STARE_OPIS[x] for x in dni), metoda=met,
                                            kierunek="stare -> nowe", k=k, n=n, trafnosc=k / n, szansa=szansa,
                                            p_dwumian=binom_p(k, n, szansa), p_perm=pp, perm95=p95,
                                            brak_decyzji=int(sum(x is None for x in pred)), glowne=glowne))
                        for j, (pr, pw) in enumerate(zip(pred, prawda)):
                            decyzje.append(dict(nowy_dzien=dz_n, urz=dev, zadanie=zad, trening=zr, metoda=met,
                                                nr=j, prawda=pw, pred=pr, ok=int(pr == pw)))
                        if met == "NAJLEPSZY":
                            cm = pd.crosstab(pd.Series(prawda, name="prawda"),
                                             pd.Series([str(x) for x in pred], name="pred"))
                            for pw_, r in cm.iterrows():
                                for pr_, v in r.items():
                                    macierze.append(dict(nowy_dzien=dz_n, urz=dev, zadanie=zad, trening=zr,
                                                         prawda=pw_, pred=pr_, liczba=int(v)))
                        extra = f"   [perm p {pp:.2g}, 95% rozkladu {p95:.0%}]" if np.isfinite(pp) else ""
                        log(f"  training {zr:<14} {met:<38} {k:>3}/{n:<3} {k / n:6.1%}  "
                            f"(binomial p {binom_p(k, n, szansa):.3g}){extra}")
                stare = [D[(dz, dev, s)] for dz in ZR["ten sam teren"] for s in ss if (dz, dev, s) in D]
                if len(stare) == len(ss) * len(ZR["ten sam teren"]):
                    trm, tem, _ = maski(nowe, stare)
                    ok, _, _ = klasyfikuj(*cechy_X(nowe + stare), trm, tem)
                    wiersze.append(dict(nowy_dzien=DG.DNI[dz_n], urz=dev, zadanie=zad, trening="nowy dzien",
                                        trening_dni=DG.DNI[dz_n], metoda="NAJLEPSZY", kierunek="nowe -> stare",
                                        k=int(ok.sum()), n=len(ok), trafnosc=ok.mean(), szansa=szansa,
                                        p_dwumian=binom_p(int(ok.sum()), len(ok), szansa), glowne=False))
                    log(f"  reversed (new -> old)  BEST {int(ok.sum()):>3}/{len(ok):<3} {ok.mean():6.1%}")
                ok = GG.najlepszy_zadanie(nowe)
                wiersze.append(dict(nowy_dzien=DG.DNI[dz_n], urz=dev, zadanie=zad, trening="r1<->r2 nowej sesji",
                                    trening_dni=DG.DNI[dz_n], metoda="NAJLEPSZY", kierunek="w nowej sesji",
                                    k=int(ok.sum()), n=len(ok), trafnosc=ok.mean(), szansa=szansa,
                                    p_dwumian=binom_p(int(ok.sum()), len(ok), szansa), glowne=False))
                log(f"  in the new session r1 <-> r2    BEST {int(ok.sum()):>3}/{len(ok):<3} {ok.mean():6.1%}")
                pd.DataFrame(wiersze).to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8")

    T = pd.DataFrame(wiersze)
    pd.DataFrame(decyzje).to_csv(os.path.join(WYN, "decyzje.csv"), index=False, encoding="utf-8")
    pd.DataFrame(macierze).to_csv(os.path.join(WYN, "macierze.csv"), index=False, encoding="utf-8")
    if len(T):
        G_ = T[T.glowne == True]
        prog = 0.05 / max(len(G_), 1)
        log(f"\n== Main tests (BEST, training from the same terrain): {len(G_)}; Bonferroni threshold {prog:.1e}")
        for r in G_.itertuples():
            pt, nz = (r.p_perm, "perm") if np.isfinite(r.p_perm) else (r.p_dwumian, "dwumian")
            ist = "ISTOTNE" if pt <= prog else "nieistotne"
            ctl = T[(T.nowy_dzien == r.nowy_dzien) & (T.urz == r.urz) & (T.zadanie == r.zadanie)
                    & (T.trening == r.trening) & T.metoda.str.startswith("kontrola")]
            kp = f"{ctl.trafnosc.iloc[0]:.0%}" if len(ctl) else "-"
            log(f"  {r.nowy_dzien} | {r.urz} | {r.zadanie}: {r.trafnosc:.0%} (chance {r.szansa:.0%}, {nz} p "
                f"{pt:.2g}) {ist}; level control {kp}")
        log("Note: the result transfers to a new day when BEST is significant AND the level control is close to chance.")
    log(f"\nTime: {time.time() - t0:.0f} s")
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
