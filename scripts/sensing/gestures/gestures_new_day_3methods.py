import os, sys, time, warnings, argparse
import paths
warnings.filterwarnings("ignore")
_K = 'gesty_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE); sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
import gestures_new_day as N
GG, DG = N.GG, N.DG

WYN = os.path.join(TU, "wyniki_3metody")
N_PERM = 10000
K_SZ = 10
SEED_SZ = 11
rng = np.random.default_rng(13)
KL8 = ["machniecie L", "machniecie P", "reka w gore", "kolano w gore", "przysiad", "wstawanie", "obrot", "chodzenie"]
SES_KL = {"machniecie L": 0, "machniecie P": 0, "reka w gore": 1, "kolano w gore": 1,
          "przysiad": 2, "wstawanie": 2, "obrot": 3, "chodzenie": 3}
SZANSA = 1 / 8
QS = (0.1, 0.25, 0.5, 0.75, 0.9)
MIN_SYG = 3
OS_TEREN = {"pokoj": GG.OS_OSOBY["1710"], "ogrod": GG.OS_OSOBY["2410"]}


def cechy_rozklad(d, pole):
    Z = np.asarray(d[pole], float)
    n_, lw, _ = Z.shape
    k = len(QS) + 2
    out = np.full((n_, lw * k), np.nan)
    for n in range(n_):
        for t in range(lw):
            v = Z[n, t]; v = v[np.isfinite(v)]
            if len(v) < MIN_SYG:
                continue
            out[n, t * k:(t + 1) * k] = [*np.quantile(v, QS), np.mean(np.abs(v)), np.mean(np.abs(v) > 1.5)]
    return out


def klasyfikuj_rozklad(dane, trm, tem, pole="z"):
    F = np.concatenate([cechy_rozklad(d, pole) for d in dane])
    mu = np.nanmean(F[trm], 0); sd = np.nanstd(F[trm], 0) + 1e-6
    X = ((F - mu) / sd)[:, None, :]
    y = np.concatenate([np.asarray(d["y"], dtype=object) for d in dane])
    return N.klasyfikuj(X, y, trm, tem)


def gps_klasyfikuj(test, nr, szablony, os_test):
    grupa, st = GG.sektory(test, nr, os_test)
    sz = {c: GG.sektory(dd, n, os_d, grupa)[1] for c, (dd, n, os_d) in szablony.items()}
    wsp = set(st)
    for s in sz.values():
        wsp &= set(s)
    X, T, wt, kl = [], [], [], []
    for c, s in sz.items():
        uz = sorted(wsp) if wsp else sorted(set(st) & set(s))
        if not uz:
            continue
        tot = sum(s[j][1] for j in uz)
        dd, n, _ = szablony[c]
        for j in uz:
            X.append(test["Zc"][nr][:, st[j][0]]); T.append(dd["Zc"][n][:, s[j][0]])
            wt.append(st[j][1] * s[j][1] / tot); kl.append(c)
    if not X:
        return None
    dist = GG.dtw_pary(np.array(X), np.array(T)) * np.array(wt)
    kl = np.array(kl, dtype=object)
    wynik = {c: dist[kl == c].sum() for c in set(kl)}
    return min(wynik, key=wynik.get)


def gpsense_8klas(stare, nowe, os_test, k_sz, log):
    pula = {}
    for os_d, d in stare:
        for n, c in enumerate(d["y"]):
            pula.setdefault(c, []).append((d, n, os_d))
    r = np.random.default_rng(SEED_SZ)
    kolej = {c: r.permutation(len(p)) for c, p in pula.items()}
    pred = np.empty((k_sz, sum(len(d["y"]) for d in nowe)), dtype=object)
    j = 0
    for d in nowe:
        for nr in range(len(d["y"])):
            for k in range(k_sz):
                sz = {c: pula[c][kolej[c][k % len(pula[c])]] for c in pula}
                pred[k, j] = gps_klasyfikuj(d, nr, sz, os_test)
            j += 1
        log(f"      GPSense: session {d.get('nazwa', '?')} ready ({j} reps)")
    return pred


def gpsense_referencja(nowe, os_test, k_sz):
    a = [GG.gpsense_zadanie(nowe, os_test, k)[0].mean() for k in range(k_sz)]
    return float(np.mean(a))


POKRYCIE_WARIANT = 0.2
MET_WARIANT = "NAJLEPSZY, pokrycie >= 0,2 (wariant po diagnozie)"


def srodki_p(X, y, trm, klasy, pokr_min):
    C = np.stack([np.nanmean(X[trm & (y == c)], 0) for c in klasy])
    pokr = np.stack([np.isfinite(X[trm & (y == c)]).all(1).mean(0) for c in klasy]).min(0)
    ok = (pokr >= pokr_min) & np.isfinite(C).all((0, 1))
    B = np.nanmean(np.nanvar(C, 0), 0)
    Wv = np.nanmean(np.stack([np.nanmean(np.nanvar(X[trm & (y == c)], 0), 0) for c in klasy]), 0)
    return C, np.nan_to_num(np.where(ok, B / (Wv + 1e-6), 0.0))


def klasyfikuj_p(X, y, trm, tem, pokr_min):
    klasy = sorted(set(y[trm]))
    C, w = srodki_p(X, y, trm, klasy, pokr_min)
    pred = []
    for x in X[tem]:
        uz = np.isfinite(x).all(0) & (w > 0)
        if not uz.any():
            pred.append(None); continue
        dd = [np.sum(w[uz] * np.sum((x[:, uz] - C[k][:, uz]) ** 2, 0)) for k in range(len(klasy))]
        pred.append(klasy[int(np.argmin(dd))])
    return np.array(pred, dtype=object), int((w > 0).sum())


def koduj(pred):
    pred = np.asarray(pred, dtype=object)
    m = {c: i for i, c in enumerate(KL8)}
    return np.vectorize(lambda x: m.get(x, -1), otypes=[int])(pred)


def perm_test(pred2, prawda, grupy, n_perm):
    py = koduj(prawda)
    acc0 = float(np.mean(pred2 == py[None]))
    if not n_perm:
        return np.nan, np.nan, acc0
    idx = [np.flatnonzero(grupy == g) for g in np.unique(grupy)]
    accs = np.empty(n_perm)
    for b in range(n_perm):
        yp = py.copy()
        for ix in idx:
            yp[ix] = py[ix][rng.permutation(len(ix))]
        accs[b] = np.mean(pred2 == yp[None])
    return float((1 + np.sum(accs >= acc0)) / (1 + n_perm)), float(np.percentile(accs, 95)), acc0


def podsumuj(pred, prawda, grupy, n_perm):
    p2 = koduj(pred if np.ndim(pred) == 2 else np.asarray(pred, dtype=object)[None])
    py = koduj(prawda)
    kk, n = p2.shape
    acc = float(np.mean(p2 == py[None]))
    pp, p95, _ = perm_test(p2, prawda, grupy, n_perm)
    ses_p = np.where(p2 >= 0, np.array([SES_KL[c] for c in KL8] + [-9])[p2], -9)
    ses_t = np.array([SES_KL[c] for c in KL8])[py]
    acc_ses = float(np.mean(ses_p == ses_t[None]))
    trafiona = ses_p == ses_t[None]
    acc_wew = float(np.sum((p2 == py[None]) & trafiona) / max(trafiona.sum(), 1))
    cm = np.zeros((8, 9))
    for k in range(kk):
        for t, q in zip(py, p2[k]):
            cm[t, q if q >= 0 else 8] += 1
    cm /= kk
    return dict(k=acc * n, n=n, trafnosc=acc, p_dwumian=N.binom_p(int(round(acc * n)), n, SZANSA),
                p_perm=pp, perm95=p95, brak_decyzji=float(np.mean(p2 < 0) * n), acc_sesji=acc_ses,
                acc_wewnatrz=acc_wew), cm


def txt_macierz(cm, log):
    kr = ["mL", "mP", "reka", "kol", "przy", "wsta", "obr", "chod"]
    log("      truth \\ pred  " + " ".join(f"{x:>5}" for x in kr) + "  none")
    for i, c in enumerate(KL8):
        log(f"      {c:<14} " + " ".join(f"{v:5.1f}".replace(".0", "  ") if v else "    ." for v in cm[i]))


def wykres_macierzy(CM, urz, sciezka, log):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        log("  (no matplotlib - no figure)")
        return
    treningi = sorted({k[1] for k in CM if k[0] == urz})
    metody = [m for m in ("sygnal = podnosna", "GPSense 1:1", "NAJLEPSZY", MET_WARIANT)
              if any(k[2] == m for k in CM if k[0] == urz)]
    fig, ax = plt.subplots(len(treningi), len(metody), figsize=(4.6 * len(metody), 4.4 * len(treningi)), squeeze=False)
    kr = ["mL", "mP", "reka", "kol", "przy", "wsta", "obr", "chod"] + ["brak"]
    for i, tr in enumerate(treningi):
        for j, m in enumerate(metody):
            a = ax[i][j]; cm = CM.get((urz, tr, m))
            if cm is None:
                a.axis("off"); continue
            norm = cm / np.maximum(cm.sum(1, keepdims=True), 1e-9)
            a.imshow(norm, vmin=0, vmax=1, cmap="Blues")
            for r in range(8):
                for c in range(9):
                    if cm[r, c]:
                        a.text(c, r, f"{cm[r, c]:.0f}" if abs(cm[r, c] - round(cm[r, c])) < 1e-9 else f"{cm[r, c]:.1f}",
                               ha="center", va="center", fontsize=7, color="white" if norm[r, c] > 0.5 else "black")
            a.set_xticks(range(9)); a.set_xticklabels(kr, rotation=45, fontsize=7)
            a.set_yticks(range(8)); a.set_yticklabels(KL8, fontsize=7)
            a.set_title(f"{m} | {tr}", fontsize=8)
            a.set_xlabel("predicted class", fontsize=7); a.set_ylabel("true class", fontsize=7)
    fig.suptitle(f"{urz}: confusion matrices, 8 classes, new day (rows normalised, numbers = repetitions)", fontsize=9)
    fig.tight_layout()
    fig.savefig(sciezka, dpi=150)
    plt.close(fig)


def regresja(wiersze, log):
    p = os.path.join(TU, "wyniki_nowy_dzien", "wyniki.csv")
    if not os.path.exists(p):
        log("REGRESSION: missing wyniki_nowy_dzien\\wyniki.csv - skipped")
        return
    O = pd.read_csv(p)
    O = O[(O.zadanie == "8 klas (g1-g4)") & (O.metoda == "NAJLEPSZY") & (O.kierunek == "stare -> nowe")]
    zle = 0; n_por = 0
    for w in wiersze:
        if w["metoda"] != "NAJLEPSZY":
            continue
        tr = "ten sam teren" if w["trening"].startswith("A") else "oba stare dni"
        r = O[(O.urz == w["urz"]) & (O.trening == tr)]
        if not len(r):
            continue
        n_por += 1
        zg = int(r.k.iloc[0]) == int(round(w["k"]))
        zle += not zg
        log(f"  {w['urz']} {tr}: {int(round(w['k']))} vs {int(r.k.iloc[0])} {'consistent' if zg else 'DIFFERENT!'}")
    log(f"REGRESSION: {'all consistent' if zle == 0 and n_por else f'{zle} inconsistent / comparisons {n_por} - do NOT use the results'}")


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--nowy", nargs="+", required=True, metavar="DDMM=teren")
    ap.add_argument("--szybko", action="store_true", help="no permutations, K = 3 templates")
    ap.add_argument("--bez-gpsense", action="store_true")
    a = ap.parse_args()
    os.makedirs(WYN, exist_ok=True)
    lines = []

    def log(x=""):
        print(x, flush=True); lines.append(x)

    t0 = time.time()
    n_perm = 0 if a.szybko else N_PERM
    k_sz = 3 if a.szybko else K_SZ
    nowe_dni = {}
    for x in a.nowy:
        dz, _, ter = x.partition("=")
        if ter not in N.TERENY or not os.path.isdir(os.path.join(DG.DANE, dz)):
            sys.exit(f"--nowy {x}: terrain pokoj / ogrod and folder dane\\{dz}")
        nowe_dni[dz] = ter
        DG.DNI[dz] = f"{ter} {dz[:2]}.{dz[2:]}"
    log("gestures_new_day_3methods.py v1 - " + time.strftime("%Y-%m-%d %H:%M"))
    log(f"old: {', '.join(N.STARE_OPIS.values())}; new: {', '.join(DG.DNI[d] for d in nowe_dni)}; "
        f"permutacje {n_perm}; GPSense templates K = {k_sz}; person axis: room {OS_TEREN['pokoj']:.0f} (ZALOZONE), "
        f"ogrod {OS_TEREN['ogrod']:.0f}")
    D = {}
    for dz in list(N.STARE) + list(nowe_dni):
        for dev in ("LC29H", "Pixel"):
            for s in DG.SESJE:
                d = N.wczytaj(dz, s, dev, log)
                if d is not None:
                    d["nazwa"] = f"{DG.DNI.get(dz, dz)} {dev} {s}"
                    D[(dz, dev, s)] = d
    log(f"loaded {len(D)} sessions ({time.time() - t0:.0f} s)")

    wiersze, decyzje, macierze, CM = [], [], [], {}
    for dz_n, ter in nowe_dni.items():
        ZB = {"A pokoj 17.10": [dz for dz, t in N.STARE.items() if t == ter],
              "B pokoj 17.10 + ogrod 24.10": list(N.STARE)}
        for dev in ("LC29H", "Pixel"):
            nowe = [D.get((dz_n, dev, s)) for s in DG.SESJE]
            if any(x is None for x in nowe):
                log(f"\n{dev}: some new sessions missing - skipping"); continue
            log(f"\n=== {DG.DNI[dz_n]} | {dev} | 8 classes (test n {sum(len(d['y']) for d in nowe)}, chance {SZANSA:.1%}) ===")
            for zb, dni in ZB.items():
                st_ok = [(dz, s) for dz in dni for s in DG.SESJE if (dz, dev, s) in D]
                if len(st_ok) < len(dni) * len(DG.SESJE):
                    log(f"  training {zb}: some old sessions missing - skipping"); continue
                stare = [D[(dz, dev, s)] for dz, s in st_ok]
                dane = stare + nowe
                trm, tem, grupy = N.maski(stare, nowe)
                prawda = np.concatenate([np.asarray(d["y"], dtype=object) for d in nowe])
                log(f"\n  --- training {zb}: {sum(len(d['y']) for d in stare)} repetitions ---")
                wyniki_met = []
                t1 = time.time()
                ok, pred, _ = klasyfikuj_rozklad(dane, trm, tem, "z")
                wyniki_met.append(("signal = subcarrier", pred, "", t1))
                ok_c, pred_c, _ = klasyfikuj_rozklad(dane, trm, tem, "lev")
                wyniki_met.append(("control: C/N0 level (signal = subcarrier)", pred_c, "control", t1))
                t3 = time.time()
                X, y = N.cechy_X(dane, "sektory", ("z",))
                klasy = sorted(set(y[trm]))
                _, w = GG.srodki(X, y, trm, klasy)
                ok, pred, _ = N.klasyfikuj(X, y, trm, tem)
                extra = f"sektorow z waga > 0: {int((w > 0).sum())}"
                wyniki_met.append(("BEST", pred, extra, t3))
                zg_, _ = klasyfikuj_p(X, y, trm, tem, 0.5)
                assert all((p1 == p2) for p1, p2 in zip(zg_, pred)), "wariant przy progu 0,5 rozni sie od GG.srodki"
                pred_w, n_w = klasyfikuj_p(X, y, trm, tem, POKRYCIE_WARIANT)
                wyniki_met.append((MET_WARIANT, pred_w, f"sectors with weight > 0: {n_w}", t3))
                Xl, yl = N.cechy_X(dane, "sektory", ("lev",))
                _, pred_l, _ = N.klasyfikuj(Xl, yl, trm, tem)
                wyniki_met.append(("control: C/N0 level (BEST)", pred_l, "control", t3))
                if not a.bez_gpsense:
                    t2 = time.time()
                    stare_os = [(OS_TEREN[N.STARE[dz]], D[(dz, dev, s)]) for dz, s in st_ok]
                    pred_g = gpsense_8klas(stare_os, nowe, OS_TEREN[ter], k_sz, log)
                    wyniki_met.append(("GPSense 1:1", pred_g, f"{k_sz} template choices", t2))
                for met, pred, extra, tm in wyniki_met:
                    s_, cm = podsumuj(pred, prawda, grupy, n_perm)
                    glowne = zb.startswith("A") and not met.startswith("kontrola") and "wariant" not in met
                    wiersze.append(dict(nowy_dzien=DG.DNI[dz_n], urz=dev, zadanie="8 klas (g1-g4)", trening=zb, metoda=met,
                                        szansa=SZANSA, glowne=glowne, uwagi=extra, **s_))
                    if not met.startswith("kontrola"):
                        CM[(dev, zb, met)] = cm
                        for i, c in enumerate(KL8):
                            for j, q in enumerate(KL8 + ["brak decyzji"]):
                                macierze.append(dict(nowy_dzien=dz_n, urz=dev, trening=zb, metoda=met, prawda=c,
                                                     pred=q, liczba=round(float(cm[i, j]), 3)))
                    pm = np.asarray(pred, dtype=object)
                    pm = pm if pm.ndim == 1 else np.array([pd.Series(pm[:, i]).mode(dropna=False).iloc[0]
                                                           for i in range(pm.shape[1])], dtype=object)
                    for j, (pr, pw) in enumerate(zip(pm, prawda)):
                        decyzje.append(dict(nowy_dzien=dz_n, urz=dev, trening=zb, metoda=met, nr=j, prawda=pw,
                                            pred=pr, ok=int(pr == pw)))
                    pe = f"   [perm p {s_['p_perm']:.2g}, 95% rozkladu {s_['perm95']:.1%}]" if n_perm else ""
                    log(f"  {met:<42} {s_['trafnosc']:6.1%}  (binomial p {s_['p_dwumian']:.3g}){pe}  "
                        f"session {s_['acc_sesji']:.0%}, within session {s_['acc_wewnatrz']:.0%}"
                        f"{'  no decision ' + format(s_['brak_decyzji'], '.0f') if s_['brak_decyzji'] else ''}"
                        f"{'  (' + extra + ')' if extra and extra != 'control' else ''}   [{time.time() - tm:.0f} s]")
                    if not met.startswith("kontrola"):
                        txt_macierz(cm, log)
                pd.DataFrame(wiersze).to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8")
            rnd = np.concatenate([np.asarray(d["rnd"]) for d in nowe])
            ref = {}
            ok_l = GG.najlepszy_zadanie(nowe)
            ref["NAJLEPSZY"] = float(ok_l.mean())
            ok_p = []
            for tr_, te_ in (("r1", "r2"), ("r2", "r1")):
                o, _, _ = klasyfikuj_rozklad(nowe, rnd == tr_, rnd == te_, "z")
                ok_p.append(o)
            ref["sygnal = podnosna"] = float(np.concatenate(ok_p).mean())
            if not a.bez_gpsense:
                ref["GPSense 1:1"] = gpsense_referencja(nowe, OS_TEREN[ter], k_sz)
            log(f"\n  reference (same day, r1 <-> r2): " + ", ".join(f"{m} {v:.1%}" for m, v in ref.items()))
            for m, v in ref.items():
                wiersze.append(dict(nowy_dzien=DG.DNI[dz_n], urz=dev, zadanie="8 klas (g1-g4)", trening="r1<->r2 nowej sesji",
                                    metoda=m, trafnosc=v, n=80, szansa=SZANSA, glowne=False))

    T = pd.DataFrame(wiersze)
    T.to_csv(os.path.join(WYN, "wyniki.csv"), index=False, encoding="utf-8")
    pd.DataFrame(decyzje).to_csv(os.path.join(WYN, "decyzje.csv"), index=False, encoding="utf-8")
    pd.DataFrame(macierze).to_csv(os.path.join(WYN, "macierze_8x8.csv"), index=False, encoding="utf-8")
    log("\nREGRESSION (method 3 vs wyniki_nowy_dzien\\wyniki.csv):")
    regresja([w for w in wiersze if "trening" in w and w.get("k") is not None], log)
    G_ = T[T.glowne == True]
    if len(G_):
        prog = 0.05 / len(G_)
        log(f"\n== Main tests (training A, 3 methods x 2 devices = {len(G_)}); Bonferroni threshold {prog:.1e}")
        for r in G_.itertuples():
            pt, nz = (r.p_perm, "perm") if np.isfinite(r.p_perm) else (r.p_dwumian, "dwumian")
            ctl = T[(T.urz == r.urz) & (T.trening == r.trening) & T.metoda.str.startswith("kontrola")]
            kp = ", ".join(f"{c.trafnosc:.0%}" for c in ctl.itertuples()) or "-"
            log(f"  {r.urz} | {r.metoda}: {r.trafnosc:.1%} (chance {r.szansa:.1%}, {nz} p {pt:.2g}, 95% of distribution "
                f"{r.perm95:.1%}) {'SIGNIFICANT' if pt <= prog else 'not significant'}; session {r.acc_sesji:.0%}, within {r.acc_wewnatrz:.0%}; "
                f"level controls: {kp}")
        log("Note: the result transfers to a new day when the method is significant AND the level control is close to chance "
            "(for GPSense the level control = rows of methods 1 and 3).")
    for dev in ("LC29H", "Pixel"):
        wykres_macierzy(CM, dev, os.path.join(WYN, f"macierze_8x8_{dev}.png"), log)
    log(f"\nTime: {time.time() - t0:.0f} s")
    open(os.path.join(WYN, "raport.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
