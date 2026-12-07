import os, sys, time, warnings, argparse
import paths
warnings.filterwarnings("ignore")
_K = 'gesty_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE); sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
import gestures_new_day_3methods as M
N, GG, DG = M.N, M.GG, M.DG

WYN = os.path.join(TU, "wyniki_1411")
TEREN = {"1710": "pokoj", "2410": "ogrod", "1311": "pokoj", "1411sw": "pokoj", "1411og": "ogrod"}
OPIS = {"1710": "pokoj 17.10", "2410": "ogrod 24.10", "1311": "pokoj 13.11", "1411sw": "pokoj 14.11",
        "1411og": "ogrod 14.11"}
TESTY = {
    "1411sw": {"S1 ten sam teren (pokoj 17.10 + 13.11)": ["1710", "1311"],
               "S3 wszystko poza testowana (pokoj 17.10 + 13.11, ogrod 24.10 + 14.11)": ["1710", "1311", "2410", "1411og"]},
    "1411og": {"S1 ten sam teren (ogrod 24.10)": ["2410"],
               "S3 wszystko poza testowana (pokoj 17.10 + 13.11 + 14.11, ogrod 24.10)": ["1710", "1311", "2410", "1411sw"]},
}
REGR = {"1311": {"A pokoj 17.10": ["1710"]}}


def licz(dz_n, dev, zb, dni, D, n_perm, k_sz, log, wiersze, decyzje, macierze, CM, glowny):
    nowe = [D.get((dz_n, dev, s)) for s in DG.SESJE]
    st_ok = [(dz, s) for dz in dni for s in DG.SESJE if (dz, dev, s) in D]
    if any(x is None for x in nowe) or len(st_ok) < len(dni) * len(DG.SESJE):
        log(f"  training {zb}: some sessions missing - skipping"); return
    stare = [D[(dz, dev, s)] for dz, s in st_ok]
    dane = stare + nowe
    trm, tem, grupy = N.maski(stare, nowe)
    prawda = np.concatenate([np.asarray(d["y"], dtype=object) for d in nowe])
    log(f"\n  --- training {zb}: {sum(len(d['y']) for d in stare)} repetitions ---")
    W_ = []
    t1 = time.time()
    _, pred, _ = M.klasyfikuj_rozklad(dane, trm, tem, "z")
    W_.append(("signal = subcarrier", pred, "", t1))
    _, pred_c, _ = M.klasyfikuj_rozklad(dane, trm, tem, "lev")
    W_.append(("kontrola: poziom C/N0 (signal = subcarrier)", pred_c, "control", t1))
    t3 = time.time()
    X, y = N.cechy_X(dane, "sektory", ("z",))
    _, w = GG.srodki(X, y, trm, sorted(set(y[trm])))
    _, pred, _ = N.klasyfikuj(X, y, trm, tem)
    W_.append(("BEST", pred, f"sectors with weight > 0: {int((w > 0).sum())}", t3))
    pred_w, n_w = M.klasyfikuj_p(X, y, trm, tem, M.POKRYCIE_WARIANT)
    W_.append((M.MET_WARIANT, pred_w, f"sectors with weight > 0: {n_w}", t3))
    Xl, yl = N.cechy_X(dane, "sektory", ("lev",))
    _, pred_l, _ = N.klasyfikuj(Xl, yl, trm, tem)
    W_.append(("kontrola: poziom C/N0 (NAJLEPSZY)", pred_l, "control", t3))
    if k_sz:
        t2 = time.time()
        stare_os = [(M.OS_TEREN[TEREN[dz]], D[(dz, dev, s)]) for dz, s in st_ok]
        W_.append(("GPSense 1:1", M.gpsense_8klas(stare_os, nowe, M.OS_TEREN[TEREN[dz_n]], k_sz, log),
                   f"{k_sz} template choices", t2))
    for met, pred, extra, tm in W_:
        s_, cm = M.podsumuj(pred, prawda, grupy, n_perm)
        gl = glowny and not met.startswith("kontrola") and "wariant" not in met
        wiersze.append(dict(nowy_dzien=OPIS[dz_n], urz=dev, zadanie="8 klas (g1-g4)", trening=zb,
                            trening_dni=" + ".join(OPIS[x] for x in dni), metoda=met, szansa=M.SZANSA, glowne=gl,
                            uwagi=extra, **s_))
        if not met.startswith("kontrola"):
            CM[(dz_n, dev, zb, met)] = cm
            for i, c in enumerate(M.KL8):
                for j, q in enumerate(M.KL8 + ["brak decyzji"]):
                    macierze.append(dict(nowy_dzien=OPIS[dz_n], urz=dev, trening=zb, metoda=met, prawda=c, pred=q,
                                         liczba=round(float(cm[i, j]), 3)))
        pm = np.asarray(pred, dtype=object)
        pm = pm if pm.ndim == 1 else np.array([pd.Series(pm[:, i]).mode(dropna=False).iloc[0]
                                               for i in range(pm.shape[1])], dtype=object)
        for j, (pr, pw) in enumerate(zip(pm, prawda)):
            decyzje.append(dict(nowy_dzien=OPIS[dz_n], urz=dev, trening=zb, metoda=met, nr=j, prawda=pw, pred=pr,
                                ok=int(pr == pw)))
        pe = f"   [perm p {s_['p_perm']:.2g}, 95% rozkladu {s_['perm95']:.1%}]" if n_perm else ""
        log(f"  {met:<42} {s_['trafnosc']:6.1%}  (binomial p {s_['p_dwumian']:.3g}){pe}  "
            f"session {s_['acc_sesji']:.0%}, within session {s_['acc_wewnatrz']:.0%}"
            f"{'  no decision ' + format(s_['brak_decyzji'], '.0f') if s_['brak_decyzji'] else ''}"
            f"{'  (' + extra + ')' if extra and extra != 'control' else ''}   [{time.time() - tm:.0f} s]")
        if not met.startswith("kontrola"):
            M.txt_macierz(cm, log)


def podsumowanie(T, log, n_glownych):
    G_ = T[T.glowne == True]
    prog = 0.05 / n_glownych
    log(f"\n== Main tests (here {len(G_)} of {n_glownych}: 2 days x 2 scenarios x 3 methods x 2 devices); "
        f"Bonferroni threshold 0.05 / {n_glownych} = {prog:.1e}")
    for r in G_.itertuples():
        pt, nz = (r.p_perm, "perm") if np.isfinite(r.p_perm) else (r.p_dwumian, "dwumian")
        ctl = T[(T.nowy_dzien == r.nowy_dzien) & (T.urz == r.urz) & (T.trening == r.trening)
                & T.metoda.str.startswith("kontrola")]
        kp = ", ".join(f"{c.trafnosc:.0%}" for c in ctl.itertuples()) or "-"
        log(f"  {r.nowy_dzien} | {r.trening[:2]} | {r.urz} | {r.metoda}: {r.trafnosc:.1%} ({nz} p {pt:.2g}, "
            f"95% of distribution {r.perm95:.1%}) {'SIGNIFICANT' if pt <= prog else 'not significant'}; sesja {r.acc_sesji:.0%}, "
            f"wewnatrz {r.acc_wewnatrz:.0%}; level controls: {kp}")
    log("Note: the result transfers to a new day when the method is significant AND the level control is close to chance "
        "(for GPSense the level control = rows of methods 1 and 3).")


def polacz():
    os.makedirs(WYN, exist_ok=True)
    lines = []

    def log(x=""):
        print(x, flush=True); lines.append(x)
    log("gestures_scenarios.py v1 --polacz - " + time.strftime("%Y-%m-%d %H:%M"))
    for plik in ("wyniki.csv", "decyzje.csv", "macierze_8x8.csv"):
        cz = [pd.read_csv(os.path.join(f"{WYN}_{d}", plik)) for d in TESTY if os.path.exists(os.path.join(f"{WYN}_{d}", plik))]
        pd.concat(cz).to_csv(os.path.join(WYN, plik), index=False, encoding="utf-8")
    for d in TESTY:
        p = os.path.join(f"{WYN}_{d}", "raport.txt")
        if os.path.exists(p):
            log(f"\n########## {OPIS[d]} (from {os.path.basename(WYN)}_{d}\\raport.txt) ##########")
            lines.extend(l for l in open(p, encoding="utf-8").read().splitlines() if not l.startswith("== Testy")
                         and "ISTOTNE" not in l and "nieistotne" not in l and not l.startswith("Uwaga: wynik"))
    T = pd.read_csv(os.path.join(WYN, "wyniki.csv"))
    podsumowanie(T, log, len(TESTY) * 2 * 3 * 2)
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--polacz", action="store_true", help="merge results computed separately per day (--dzien)")
    ap.add_argument("--regresja", action="store_true", help="room 13.11 <- room 17.10 vs wyniki_3metody (13.11)")
    ap.add_argument("--szybko", action="store_true", help="no permutations, K = 3 templates")
    ap.add_argument("--bez-gpsense", action="store_true")
    ap.add_argument("--dzien", nargs="+", default=list(TESTY), choices=list(TESTY))
    a = ap.parse_args()
    if a.polacz:
        return polacz()
    wyn = WYN + ("_regresja" if a.regresja else (f"_{a.dzien[0]}" if len(a.dzien) == 1 else ""))
    os.makedirs(wyn, exist_ok=True)
    lines = []

    def log(x=""):
        print(x, flush=True); lines.append(x)

    t0 = time.time()
    n_perm = 0 if (a.szybko or a.regresja) else M.N_PERM
    k_sz = 0 if a.bez_gpsense else (3 if a.szybko else M.K_SZ)
    testy = REGR if a.regresja else {d: TESTY[d] for d in a.dzien}
    DG.DNI.update(OPIS)
    potrzebne = sorted({d for t, z in testy.items() for d in [t] + [x for dd in z.values() for x in dd]})
    log("gestures_scenarios.py v1 - " + time.strftime("%Y-%m-%d %H:%M"))
    log(f"days: {', '.join(OPIS[d] for d in potrzebne)}; permutations {n_perm}; GPSense templates K = {k_sz}; "
        f"person axis: room {M.OS_TEREN['pokoj']:.0f} (ASSUMED), garden {M.OS_TEREN['ogrod']:.0f}")
    D = {}
    for dz in potrzebne:
        for dev in ("LC29H", "Pixel"):
            for s in DG.SESJE:
                d = N.wczytaj(dz, s, dev, log)
                if d is not None:
                    d["nazwa"] = f"{OPIS[dz]} {dev} {s}"
                    D[(dz, dev, s)] = d
                    kl = pd.Series(d["y"]).value_counts().to_dict()
                    log(f"  {OPIS[dz]} {dev} {s}: {len(d['y'])} reps {kl}, signals {len(d['syg'])}")
    log(f"loaded {len(D)} sessions ({time.time() - t0:.0f} s)")

    wiersze, decyzje, macierze, CM = [], [], [], {}
    for dz_n, zbiory in testy.items():
        for dev in ("LC29H", "Pixel"):
            n_t = sum(len(D[(dz_n, dev, s)]["y"]) for s in DG.SESJE if (dz_n, dev, s) in D)
            log(f"\n=== test {OPIS[dz_n]} | {dev} | 8 classes (test n {n_t}, chance {M.SZANSA:.1%}) ===")
            for zb, dni in zbiory.items():
                assert dz_n not in dni, "testowana sesja w treningu"
                licz(dz_n, dev, zb, dni, D, n_perm, k_sz, log, wiersze, decyzje, macierze, CM, not a.regresja)
                pd.DataFrame(wiersze).to_csv(os.path.join(wyn, "wyniki.csv"), index=False, encoding="utf-8")

    T = pd.DataFrame(wiersze)
    T.to_csv(os.path.join(wyn, "wyniki.csv"), index=False, encoding="utf-8")
    pd.DataFrame(decyzje).to_csv(os.path.join(wyn, "decyzje.csv"), index=False, encoding="utf-8")
    pd.DataFrame(macierze).to_csv(os.path.join(wyn, "macierze_8x8.csv"), index=False, encoding="utf-8")
    if a.regresja:
        O = pd.read_csv(os.path.join(TU, "wyniki_3metody", "wyniki.csv"))
        O = O[O.trening.astype(str).str.startswith("A")]
        zle = n = 0
        for r in T.itertuples():
            o = O[(O.urz == r.urz) & (O.metoda == r.metoda)]
            if not len(o):
                continue
            n += 1
            zg = abs(float(o.trafnosc.iloc[0]) - r.trafnosc) < 1e-9
            zle += not zg
            log(f"  {r.urz} {r.metoda}: {r.trafnosc:.4f} vs {float(o.trafnosc.iloc[0]):.4f} {'consistent' if zg else 'DIFFERENT!'}")
        log(f"REGRESSION: {'all consistent' if zle == 0 and n else f'{zle} inconsistent / {n} - do NOT use the results'} ({n} comparisons)")
    else:
        podsumowanie(T, log, len(TESTY) * 2 * 3 * 2)
        for dz_n in testy:
            for dev in ("LC29H", "Pixel"):
                cm = {(k[1], k[2], k[3]): v for k, v in CM.items() if k[0] == dz_n}
                M.wykres_macierzy(cm, dev, os.path.join(wyn, f"macierze_8x8_{dz_n}_{dev}.png"), log)
    log(f"\nTime: {time.time() - t0:.0f} s")
    open(os.path.join(wyn, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
