import os, sys, io, time, itertools, argparse, warnings
import paths
warnings.filterwarnings("ignore")
_K = 'oddech_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
import breathing_new_day_3methods as M
import breathing_rhythm_error as RB
W, CZ = M.W, M.CZ
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

W.SES["pokoj_1411"] = dict(opis="pokoj 14.11, dseria90 (siedzac 50 cm)", os=225.0, malina="", pixel=[[]])
W.SES["ogrod_1411"] = dict(opis="ogrod 14.11, dseria90 (siedzac 50 cm)", os=240.0, malina="", pixel=[[]])
OPIS = {"pokoj": "pokoj 01.11", "pokoj_1311": "pokoj 13.11", "ogrod": "ogrod 24.10",
        "pokoj_1411": "pokoj 14.11", "ogrod_1411": "ogrod 14.11"}
TESTY = {
    "pokoj_1411": {"S1 ten sam teren (pokoj 01.11 + 13.11)": ["pokoj", "pokoj_1311"],
                   "S3 wszystko poza testowana (pokoj 01.11 + 13.11, ogrod 24.10 + 14.11)":
                       ["pokoj", "pokoj_1311", "ogrod", "ogrod_1411"]},
    "ogrod_1411": {"S1 ten sam teren (ogrod 24.10)": ["ogrod"],
                   "S3 wszystko poza testowana (pokoj 01.11 + 13.11 + 14.11, ogrod 24.10)":
                       ["pokoj", "pokoj_1311", "pokoj_1411", "ogrod"]},
}
KLASY, ETAP_KL, METODY = M.KLASY, M.ETAP_KL, M.METODY
OUT = os.path.join(TU, "wyniki_1411")
ETYKIETA = "14.11"


def okna(ses, dev, dl, krok, marg):
    cp = os.path.join(OUT, f"okna_{ses}_{dev}_{dl}_{krok}.csv")
    if os.path.exists(cp):
        return pd.read_csv(cp)
    S, cn = M.sesja_amp(ses, dev)
    Cd = cn - cn.rolling(31, center=True, min_periods=10).median()
    rows = []
    for r in W.zdarzenia(ses).itertuples():
        if r.etap not in ETAP_KL:
            continue
        a = r.t0 + marg
        while a + dl <= r.t1 - marg + 1e-6:
            c = M.cechy_okna(S, Cd, a, a + dl)
            c.update(ses=ses, urz=dev, etap=r.etap, etap_id=f"{r.etap}#{r.powt}", klasa=ETAP_KL[r.etap], t0=a)
            rows.append(c); a += krok
    df = pd.DataFrame(rows)
    df.to_csv(cp, index=False, encoding="utf-8")
    return df


def zbal(kl, pred):
    kl = np.asarray(kl, dtype=object); pred = np.asarray(pred, dtype=object)
    r = [np.mean(pred[kl == k] == k) for k in KLASY if (kl == k).any()]
    return float(np.mean(r))


def perm_etapy(te, pred):
    et = te.etap_id.to_numpy(); nazwy = list(dict.fromkeys(et))
    kl_et = tuple(ETAP_KL[e.split("#")[0]] for e in nazwy)
    pred = np.array([p if isinstance(p, str) else "-" for p in pred], dtype=object)

    def stat(kl):
        mapa = dict(zip(nazwy, kl))
        return zbal([mapa[e] for e in et], pred)
    obs = stat(kl_et)
    perms = set(itertools.permutations(kl_et))
    ge = sum(stat(p) >= obs - 1e-12 for p in perms)
    return obs, ge / len(perms), len(perms)


def ocena(tr, te, kol, wariant):
    if wariant == "B":
        tr = pd.concat([M.wycentruj(g, kol) for _, g in tr.groupby("ses", sort=False)])
        te = M.wycentruj(te, kol)
        tr = tr[tr.etap != "tlo_start"]; te = te[te.etap != "tlo_start"]
    Mod = M.uczenie(tr.dropna(subset=kol), kol)
    te = te.copy(); te["pred"] = M.przewiduj(Mod, te, kol)
    bal, p, nperm = perm_etapy(te, te.pred)
    acc = float(np.mean(te.pred.to_numpy(dtype=object) == te.klasa.to_numpy(dtype=object)))
    glos = {}
    for e, g in te.groupby("etap_id", sort=False):
        pp = [x for x in g.pred if isinstance(x, str)]
        glos[e] = max(set(pp), key=pp.count) if pp else None
    C = np.zeros((4, 4), int)
    for k, pr in zip(te.klasa, te.pred):
        if isinstance(pr, str):
            C[KLASY.index(k), KLASY.index(pr)] += 1
    czul = {k: (C[i, i] / C[i].sum() if C[i].sum() else np.nan) for i, k in enumerate(KLASY)}
    return dict(bal=bal, acc=acc, p=p, nperm=nperm, n_okien=len(te), n_none=int(te.pred.isna().sum()),
                etapy_ok=sum(glos[e] == ETAP_KL[e.split("#")[0]] for e in glos), n_etapow=len(glos), glos=glos, C=C,
                **{f"czul_{k}": v for k, v in czul.items()})


def regresja(p):
    O = pd.read_csv(os.path.join(TU, "wyniki_oddech_nowy_dzien", "wyniki.csv"))
    O = O[O.kierunek == "01.11->13.11"]
    zle = n = 0
    for dev in ("LC29H", "Pixel"):
        tr, te = okna("pokoj", dev, 100, 50, 10), okna("pokoj_1311", dev, 100, 50, 10)
        for nm, kol in METODY.items():
            for war in ("A", "B"):
                R = ocena(tr, te, kol, war)
                o = O[(O.urz == dev) & (O.metoda == nm) & (O.wariant == war)]
                zg = abs(float(o.acc.iloc[0]) - R["acc"]) < 1e-9
                zle += not zg; n += 1
                p(f"  {dev} {nm} {war}: window accuracy {R['acc']:.4f} vs {float(o.acc.iloc[0]):.4f} "
                  f"{'consistent' if zg else 'DIFFERENT!'}")
    p(f"REGRESSION: {'all consistent' if zle == 0 else f'{zle} inconsistent - do NOT use the results'} ({n} comparisons)")


def klasyfikacja(p):
    wyn, mac = [], []
    for dev in ("LC29H", "Pixel"):
        D = {s: okna(s, dev, 60, 30, 10) for s in OPIS}
        for s, d in D.items():
            p(f"  okna {dev} {OPIS[s]}: {len(d)} " + str(d.groupby('klasa').size().to_dict()))
        for ses_t, zb in TESTY.items():
            for zn, dni in zb.items():
                assert ses_t not in dni
                tr = pd.concat([D[s] for s in dni]); te = D[ses_t]
                for nm, kol in METODY.items():
                    for war in ("A", "B"):
                        R = ocena(tr, te, kol, war)
                        wyn.append(dict(test=OPIS[ses_t], urz=dev, scenariusz=zn, trening=" + ".join(OPIS[s] for s in dni),
                                        metoda=nm, wariant=war, glowne=war == "A",
                                        **{k: v for k, v in R.items() if k not in ("C", "glos")}, glos=str(R["glos"])))
                        for i, k in enumerate(KLASY):
                            mac.append(dict(test=OPIS[ses_t], urz=dev, scenariusz=zn[:2], metoda=nm, wariant=war, prawda=k,
                                            **{f"pred_{c}": int(R["C"][i, j]) for j, c in enumerate(KLASY)}))
    T = pd.DataFrame(wyn); T.to_csv(os.path.join(OUT, "klasyfikacja.csv"), index=False, encoding="utf-8")
    Mc = pd.DataFrame(mac); Mc.to_csv(os.path.join(OUT, "macierze_4x4.csv"), index=False, encoding="utf-8")
    prog = 0.05 / int(T.glowne.sum())
    p(f"\n=== (A) 4-CLASS CLASSIFIER (chance 25 %); bal = balanced window accuracy (main measure), acc = window accuracy,"
      f"\n    p = exact permutation test over stages; main tests = variant A ({int(T.glowne.sum())}), Bonferroni {prog:.1e}")
    p(f"{'test':<12}{'dev':<6}{'scen':<5}{'method':<22}{'var':<4}{'windows':>7}{'bal':>7}{'acc':>7}{'p':>8}{'perm':>6}{'stages':>7}"
      f"  sensitivity bg/7.5/6/pres")
    for r in T.itertuples():
        ist = " *" if (r.glowne and r.p <= prog) else ""
        p(f"{r.test:<12}{r.urz:<6}{r.scenariusz[:2]:<5}{r.metoda:<22}{r.wariant:<4}{r.n_okien:>6}{r.bal:>7.1%}{r.acc:>7.1%}"
          f"{r.p:>8.3f}{r.nperm:>6}{r.etapy_ok:>4}/{r.n_etapow}  "
          + "/".join(f"{T.loc[r.Index, 'czul_' + k]:.0%}" for k in KLASY) + ist)
    p("  * = significant after Bonferroni correction (variant A only)")
    p("\n=== VOTE PER STAGE (variant A)")
    for r in T[T.wariant == "A"].itertuples():
        p(f"{r.test:<12}{r.urz:<6}{r.scenariusz[:2]:<4}{r.metoda:<22} {r.glos}")
    for dev in ("LC29H", "Pixel"):
        wiersze = [(t, s) for t in TESTY for s in ("S1", "S3")]
        fig, ax = plt.subplots(len(wiersze), 3, figsize=(11, 3.25 * len(wiersze)), squeeze=False)
        for i, (t, s) in enumerate(wiersze):
            for j, nm in enumerate(METODY):
                g = Mc[(Mc.urz == dev) & (Mc.test == OPIS[t]) & (Mc.scenariusz == s) & (Mc.metoda == nm) & (Mc.wariant == "A")]
                C = g[[f"pred_{c}" for c in KLASY]].to_numpy()
                r = T[(T.urz == dev) & (T.test == OPIS[t]) & (T.scenariusz.str[:2] == s) & (T.metoda == nm) & (T.wariant == "A")].iloc[0]
                a = ax[i, j]
                a.imshow(C / np.maximum(C.sum(1, keepdims=True), 1), cmap="Blues", vmin=0, vmax=1)
                for x in range(4):
                    for y in range(4):
                        a.text(y, x, C[x, y], ha="center", va="center", fontsize=8)
                a.set_xticks(range(4), KLASY, fontsize=7, rotation=30); a.set_yticks(range(4), KLASY, fontsize=7)
                a.set_title(f"{OPIS[t]} {s} | {nm}\nbal {r.bal:.0%} (p={r.p:.3f})", fontsize=8)
        fig.suptitle(f"{dev}: breathing {ETYKIETA}, 4-class classifier, variant A (rows = truth, numbers = 60 s windows)", fontsize=10)
        fig.tight_layout(); fig.savefig(os.path.join(OUT, f"macierze_oddech_{ETYKIETA.replace('.', '')}_{dev}.png"), dpi=130); plt.close(fig)
    return T


def rytm(p):
    rows = []
    for dev in ("LC29H", "Pixel"):
        for ses in TESTY:
            S, cn = M.sesja_amp(ses, dev)
            Cd = cn - cn.rolling(31, center=True, min_periods=10).median()
            z = W.zdarzenia(ses); fz = W.fazy(ses)
            for r in z.itertuples():
                if r.etap not in ETAP_KL:
                    continue
                for nazwa_okna, dl, marg in (("60 s", 60, 10), ("caly etap", None, 5)):
                    a0, b0 = r.t0 + marg, r.t1 - marg
                    starty = [a0] if dl is None else list(np.arange(a0, b0 - dl + 1e-6, 30.0))
                    for a in starty:
                        b = b0 if dl is None else a + dl
                        if dl is None and r.etap.startswith("tlo"):
                            b = a + 80
                        c = M.cechy_okna(S, Cd, a, b)
                        if r.etap in ("oddech8", "oddech10"):
                            celow = [("oddech", ETAP_KL[r.etap], RB.f_metronom(fz, r.etap, a, b))]
                        else:
                            celow = [("kontrola", f"{r.etap} vs {k}", f0) for k, f0 in RB.RYTMY.items()]
                        for rodz, opis, f0 in celow:
                            for nm, kol in RB.MET.items():
                                fe = c.get(kol, np.nan)
                                rows.append(dict(urz=dev, test=OPIS[ses], okno=nazwa_okna, metoda=nm, rodzaj=rodz, opis=opis,
                                                 etap=f"{r.etap}#{r.powt}", t0=a, dl=b - a, f_wzorzec=f0, f_est=fe,
                                                 blad=abs(fe - f0) if np.isfinite(fe) else np.nan))
    T = pd.DataFrame(rows); T["traf"] = T.blad <= RB.PROG
    T.to_csv(os.path.join(OUT, "rytm_okna.csv"), index=False, encoding="utf-8")

    def agg(g):
        return pd.Series(dict(n=len(g), proc_traf=100 * g.traf.mean(), mediana_bledu=g.blad.median(),
                              sredni_blad=g.blad.mean()))
    A = T.groupby(["urz", "test", "okno", "metoda", "rodzaj"], sort=False).apply(agg).reset_index()
    A.to_csv(os.path.join(OUT, "rytm_podsumowanie.csv"), index=False, encoding="utf-8", float_format="%.3f")
    p(f"\n=== (B) BLIND RHYTHM ERROR (no training): hit |error| <= {RB.PROG} bpm; control = background / presence vs fake 7.5 and 6/min")
    p(f"{'dev':<7}{'test':<13}{'window':<11}{'method':<24}{'kind':<10}{'n':>4}{'<=1bpm':>8}{'median':>9}{'mean':>8}")
    for r in A.itertuples():
        p(f"{r.urz:<7}{r.test:<13}{r.okno:<11}{r.metoda:<24}{r.rodzaj:<10}{int(r.n):>4}{r.proc_traf:>7.0f}%"
          f"{r.mediana_bledu:>9.2f}{r.sredni_blad:>8.2f}")
    p("\n  breathing stages, method 3 (breathing_rate.py), whole stage: f_est vs metronome [bpm]")
    E = T[(T.rodzaj == "oddech") & (T.okno == "caly etap") & (T.metoda.str.startswith("3"))]
    for r in E.itertuples():
        p(f"    {r.urz:<6}{r.test:<13}{r.etap:<12} metronome {r.f_wzorzec:5.2f}  est {r.f_est:6.2f}  error {r.blad:5.2f}"
          f"{'  HIT' if r.traf else ''}")
    return A


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--regresja", action="store_true")
    ap.add_argument("--tylko", choices=["okna", "klasyfikacja", "rytm"], help="tylko jedna czesc (krotsze przebiegi)")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    buf = io.StringIO(); t0 = time.time()

    def p(s=""):
        print(s, flush=True); buf.write(s + "\n")
    p(f"breathing_new_day_v1.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; NO PHASE; band {M.PASMO}")
    if a.regresja:
        regresja(p)
        open(os.path.join(OUT, "raport_regresja.txt"), "w", encoding="utf-8").write(buf.getvalue()); return
    if a.tylko == "okna":
        for dev in ("LC29H", "Pixel"):
            for s in OPIS:
                okna(s, dev, 60, 30, 10); p(f"  okna {dev} {s} gotowe ({time.time() - t0:.0f} s)")
        return
    if a.tylko in (None, "klasyfikacja"):
        klasyfikacja(p)
    if a.tylko in (None, "rytm"):
        rytm(p)
    p(f"\nCzas: {time.time() - t0:.0f} s")
    nazwa = "raport.txt" if a.tylko is None else f"raport_{a.tylko}.txt"
    open(os.path.join(OUT, nazwa), "w", encoding="utf-8").write(buf.getvalue())


if __name__ == "__main__":
    main()
