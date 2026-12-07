import os, sys, io, time, itertools, warnings
import paths
warnings.filterwarnings("ignore")
_K = 'oddech_nowy_dzien'
TU = paths.wyniki(_K)
os.environ["U0811_DANE"] = paths.dane_lokalne(_K)
sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import commonv2 as W
W.CACHE = paths.cache(_K); os.makedirs(W.CACHE, exist_ok=True)
W.SES["pokoj_1311"] = dict(opis="pokoj 13.11, dseria (siedzac 50 cm, okno zamkniete)", os=225.0, malina="", pixel=[[]])
import gpsense_core as G
import gpsense_breathing as GO
import breathing_rate as CZ
import breathing as OD

OUT = os.path.join(TU, "wyniki_oddech_nowy_dzien"); os.makedirs(OUT, exist_ok=True)
KLASY = ["tlo", "7.5/min", "6/min", "obecnosc"]
ETAP_KL = {"tlo_start": "tlo", "tlo_koniec": "tlo", "oddech8": "7.5/min", "oddech10": "6/min", "obecnosc": "obecnosc"}
DL, KROK, MARG = 100, 50, 10
PASMO = (0.08, 0.45)
METODY = {
    "1 sygnal=podnosna": ["med_fp", "iqr_fp", "med_H", "ods_H4", "pres"],
    "2 GPSense 1:1 (amp)": ["f_szczyty", "f_widmo", "logH_x", "pres"],
    "3 wybrana (czestosc)": ["f_est", "logH", "pres"],
}
DZIEN = {"01.11": "pokoj", "13.11": "pokoj_1311"}


def sesja_amp(ses, dev):
    d = W.urzadzenie(ses, dev, z_faza=False)
    cn = d["cn"]; sig = list(cn.columns)
    A = 10 ** (cn.to_numpy(float) / 20.0)
    return dict(ses=ses, dev=dev, idx=d["idx"], sig=sig, A=A, F=np.full(A.shape, np.nan),
                AZ=d["az"].reindex(columns=sig).to_numpy(float), EL=d["el"].reindex(columns=sig).to_numpy(float),
                os=W.os_osoby(ses), z_faza=np.zeros(len(sig), bool),
                gps=np.array([s.split()[0] in G.SYS_GPSENSE for s in sig])), cn


def sygnaly_okna(Cd, idx, a, b):
    xs = []
    for k in Cd.columns:
        x, _, _ = OD.wycinek(Cd[k], idx, a, b, 0.8)
        if x is not None and np.std(x) > 0:
            xs.append(x)
    return xs


def cechy_okna(S, Cd, a, b):
    idx = S["idx"]
    xs = sygnaly_okna(Cd, idx, a, b)
    c = dict(n_syg=len(xs))
    if len(xs) < 3:
        return c
    c["pres"] = float(np.log(np.median([np.std(x) for x in xs])))
    T = b - a; nfft = int(2 ** np.ceil(np.log2(max(T, 64) * 16)))
    fp, Hs = [], []
    for x in xs:
        f, w = CZ.wybielone(x, nfft, 0.08)
        m = (f >= PASMO[0]) & (f <= PASMO[1])
        fp.append(60 * f[m][np.nanargmax(w[m])]); Hs.append(np.nanmax(w[m]) / np.nanmedian(w[m]))
    fp, Hs = np.array(fp), np.array(Hs)
    c.update(med_fp=float(np.median(fp)), iqr_fp=float(np.subtract(*np.percentile(fp, [75, 25]))),
             med_H=float(np.median(Hs)), ods_H4=float(np.mean(Hs >= 4)))
    syg = {k: Cd[k] for k in Cd.columns}
    r = CZ.estymuj(syg, idx, a, b, PASMO, 0.08, 0, 0.8)
    if r:
        c.update(f_est=60 * r["f_est"], logH=float(np.log(r["H"])))
    try:
        p = GO.przebieg(S, a, b, "_a", 2, False)
    except Exception:
        p = None
    if p is not None:
        t, x, wyb = p
        fpk, _ = GO.czestosc_szczyty(x, t)
        fw = GO.czestosc_widmo(x)
        n = len(x); nf = 8 * n
        P = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(n), nf)) ** 2
        ff = np.fft.rfftfreq(nf, 1 / G.FS); m = (ff >= PASMO[0]) & (ff <= PASMO[1])
        c.update(f_szczyty=fpk if np.isfinite(fpk) else fw, f_widmo=fw, logH_x=float(np.log(P[m].max() / np.median(P[m]))),
                 sat="; ".join(wyb))
    return c


def okna_dnia(label, dev):
    ses = DZIEN[label]
    S, cn = sesja_amp(ses, dev)
    Cd = cn - cn.rolling(31, center=True, min_periods=10).median()
    z = W.zdarzenia(ses)
    rows = []
    for r in z.itertuples():
        if r.etap not in ETAP_KL:
            continue
        a = r.t0 + MARG
        while a + DL <= r.t1 - MARG + 1e-6:
            c = cechy_okna(S, Cd, a, a + DL)
            c.update(dzien=label, urz=dev, etap=r.etap, klasa=ETAP_KL[r.etap], t0=a)
            rows.append(c); a += KROK
    return pd.DataFrame(rows), S, Cd


def wycentruj(df, kol):
    ref = df[df.etap == "tlo_start"][kol].mean()
    out = df.copy(); out[kol] = out[kol] - ref
    return out


def uczenie(tr, kol):
    X = tr[kol].to_numpy(float); y = tr.klasa.to_numpy()
    mu, sd = np.nanmean(X, 0), np.nanstd(X, 0); sd[sd == 0] = 1
    Z = (X - mu) / sd
    sr = np.array([np.nanmean(Z[y == k], 0) for k in KLASY])
    wew = np.mean([np.nanvar(Z[y == k], 0) for k in KLASY], 0)
    mezy = np.nanvar(sr, 0)
    w = mezy / (wew + 1e-9); w = w / w.mean()
    return dict(mu=mu, sd=sd, sr=sr, w=w)


def przewiduj(M, te, kol):
    Z = (te[kol].to_numpy(float) - M["mu"]) / M["sd"]
    pred = []
    for z in Z:
        if not np.all(np.isfinite(z)):
            pred.append(None); continue
        d = [(M["w"] * (z - s) ** 2).sum() for s in M["sr"]]
        pred.append(KLASY[int(np.argmin(d))])
    return pred


def perm_etapy(te, pred):
    et = te.etap.to_numpy(); nazwy = list(dict.fromkeys(et))
    kl_et = [ETAP_KL[e] for e in nazwy]
    pred = np.array([p if p is not None else "-" for p in pred], dtype=object)

    def acc(kl):
        mapa = dict(zip(nazwy, kl))
        return np.mean(np.array([mapa[e] for e in et], dtype=object) == pred)
    obs = acc(kl_et)
    perms = set(itertools.permutations(kl_et))
    ge = sum(acc(p) >= obs - 1e-12 for p in perms)
    return obs, ge / len(perms), len(perms)


def ocena(tr, te, kol, wariant):
    if wariant == "B":
        tr = wycentruj(tr, kol); te = wycentruj(te, kol)
        tr = tr[tr.etap != "tlo_start"]; te = te[te.etap != "tlo_start"]
    M = uczenie(tr.dropna(subset=kol), kol)
    pred = przewiduj(M, te, kol)
    te = te.copy(); te["pred"] = pred
    obs, p, nperm = perm_etapy(te, pred)
    glos = {}
    for e, g in te.groupby("etap", sort=False):
        pp = [x for x in g.pred if isinstance(x, str)]
        glos[e] = max(set(pp), key=pp.count) if pp else None
    n_et = sum(glos[e] == ETAP_KL[e] for e in glos)
    C = np.zeros((4, 4), int)
    for k, pr in zip(te.klasa, te.pred):
        if isinstance(pr, str):
            C[KLASY.index(k), KLASY.index(pr)] += 1
    return dict(acc=obs, p=p, nperm=nperm, n_okien=len(te), n_none=int(te.pred.isna().sum()), glos=glos,
                etapy_ok=n_et, n_etapow=len(glos), C=C, te=te, M=M)


def main():
    buf = io.StringIO(); t0 = time.time()

    def p(s=""):
        print(s, flush=True); buf.write(s + "\n")
    p(f"breathing_new_day_3methods.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; window {DL} s step {KROK} s margin {MARG} s; "
      f"pasmo {PASMO}; NO PHASE")
    wsz = []; wyniki = []; kotwice = []
    for dev in ("LC29H", "Pixel"):
        D = {}
        for lab in DZIEN:
            D[lab], S, Cd = okna_dnia(lab, dev)
            D[lab].to_csv(os.path.join(OUT, f"cechy_okien_{dev}_{lab}.csv"), index=False, encoding="utf-8")
            wsz.append(D[lab])
            p(f"\n[{dev} {lab}] signals in series: {Cd.shape[1]}; windows: {len(D[lab])}; median signals per window "
              f"{D[lab].groupby('etap', sort=False).n_syg.median().round(0).to_dict()}")
            z = W.zdarzenia(DZIEN[lab])
            for r in z.itertuples():
                if r.etap in ETAP_KL:
                    syg = {k: Cd[k] for k in Cd.columns}
                    e = CZ.estymuj(syg, S["idx"], r.t0, r.t1, PASMO, 0.08, 0, 0.8)
                    if e:
                        kotwice.append((dev, lab, r.etap, e["n"], 60 * e["f_est"], e["H"]))
        for nm, kol in METODY.items():
            for war in ("A", "B"):
                for kier, (a, b) in {"01.11->13.11": ("01.11", "13.11"), "13.11->01.11 (odwrotnie)": ("13.11", "01.11")}.items():
                    R = ocena(D[a], D[b], kol, war)
                    wyniki.append(dict(urz=dev, metoda=nm, wariant=war, kierunek=kier, **{k: R[k] for k in
                                       ("acc", "p", "nperm", "n_okien", "n_none", "etapy_ok", "n_etapow")}, glos=str(R["glos"])))
                    if kier.startswith("01.11"):
                        wsz[-1]
                        R["dev"], R["nm"], R["war"] = dev, nm, war
                        wynik_glowny = globals().setdefault("_GL", [])
                        wynik_glowny.append(R)
    p("\n=== ANCHORS: pooled spectrum over the whole stage (as in czestosc_oddech8.txt 01.11: LC29H 7.51/min H 3.05, Pixel 7.57/min H 1.99)")
    p(f"{'dev':<7}{'day':<7}{'stage':<12}{'sig':>5}{'f_est [/min]':>14}{'H':>7}")
    for k in kotwice:
        p(f"{k[0]:<7}{k[1]:<7}{k[2]:<12}{k[3]:>5}{k[4]:>14.2f}{k[5]:>7.2f}")
    Wy = pd.DataFrame(wyniki); Wy.to_csv(os.path.join(OUT, "wyniki.csv"), index=False, encoding="utf-8")
    pd.concat(wsz).to_csv(os.path.join(OUT, "cechy_okien_wszystko.csv"), index=False, encoding="utf-8")
    p("\n=== RESULTS (4 classes, chance 25 %); acc = windows, vote = stages; p = exact permutation test over stages")
    p(f"{'dev':<7}{'method':<24}{'var':<4}{'direction':<26}{'windows':>7}{'none':>5}{'acc':>7}{'p':>8}{'perm':>6}{'stages':>8}")
    for r in Wy.itertuples():
        p(f"{r.urz:<7}{r.metoda:<24}{r.wariant:<4}{r.kierunek:<26}{r.n_okien:>6}{r.n_none:>5}{r.acc:>7.1%}{r.p:>8.3f}"
          f"{r.nperm:>6}{r.etapy_ok:>5}/{r.n_etapow}")
    p("\n=== VOTE PER STAGE (01.11 -> 13.11)")
    for r in Wy[Wy.kierunek.str.startswith("01.11")].itertuples():
        p(f"{r.urz:<7}{r.metoda:<24}{r.wariant}  {r.glos}")
    mac = []
    for R in globals().get("_GL", []):
        for i, k in enumerate(KLASY):
            mac.append(dict(urz=R["dev"], metoda=R["nm"], wariant=R["war"], prawda=k,
                            **{f"pred_{c}": int(R["C"][i, j]) for j, c in enumerate(KLASY)}))
        p(f"\nWindow matrix {R['dev']} | {R['nm']} | variant {R['war']} (rows = truth, columns = prediction: {KLASY})")
        p(np.array2string(R["C"]))
    pd.DataFrame(mac).to_csv(os.path.join(OUT, "macierze_4x4.csv"), index=False, encoding="utf-8")
    for dev in ("LC29H", "Pixel"):
        fig, axes = plt.subplots(2, 3, figsize=(11, 6.5))
        for i, war in enumerate(("A", "B")):
            for j, nm in enumerate(METODY):
                R = [x for x in globals()["_GL"] if x["dev"] == dev and x["nm"] == nm and x["war"] == war][0]
                ax = axes[i, j]; C = R["C"]
                ax.imshow(C / np.maximum(C.sum(1, keepdims=True), 1), cmap="Blues", vmin=0, vmax=1)
                for a in range(4):
                    for b in range(4):
                        ax.text(b, a, C[a, b], ha="center", va="center", fontsize=9)
                ax.set_xticks(range(4), KLASY, fontsize=7, rotation=30); ax.set_yticks(range(4), KLASY, fontsize=7)
                ax.set_title(f"{nm}\nwariant {war}: {R['acc']:.0%} (p={R['p']:.3f})", fontsize=8)
        fig.suptitle(f"{dev}: breathing, training 01.11 -> test 13.11 (rows = truth)", fontsize=10)
        fig.tight_layout(); fig.savefig(os.path.join(OUT, f"macierze_oddech_{dev}.png"), dpi=130); plt.close(fig)
    p(f"\nCzas: {time.time() - t0:.0f} s")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write(buf.getvalue())
    print("Wyniki: " + OUT)


if __name__ == "__main__":
    main()
