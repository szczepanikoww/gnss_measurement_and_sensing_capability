import os, sys, io, time, warnings
import paths
warnings.filterwarnings("ignore")
_K = 'oddech_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
import numpy as np, pandas as pd
from scipy.stats import fisher_exact
import breathing_new_day_v2
O = breathing_new_day_v2.O; M = O.M; W = M.W; CZ = M.CZ; GO = M.GO

_CSI = os.path.join(paths.CODE, "breathing_csi.py")
_src = open(_CSI, encoding="utf-8").read()
_src = _src.split("\nWYN, MAC, REL, OKN, GEO")[0].replace("import data_breathing as D", "D = None")
CSI = {"__file__": _CSI, "__name__": "oddech_csi_funkcje"}
exec(compile(_src, _CSI, "exec"), CSI)

OUT = os.path.join(TU, "wyniki_ta_sama_satelita"); os.makedirs(OUT, exist_ok=True)
REF = {"ogrod": "ogrod", "pokoj": "pokoj"}
NOWE = {"pokoj": ["pokoj_1311", "pokoj_1411", "pokoj_1511a", "pokoj_1511b"],
        "ogrod": ["ogrod_1411", "ogrod_1511a", "ogrod_1511b"]}
OPIS = dict(O.OPIS, pokoj="pokoj 01.11", ogrod="ogrod 24.10")
RYTM = {"oddech8": 8, "oddech10": 10}
FINESAT = {"LC29H": ["GAL 30", "BDS 34", "BDS 13", "GLO 85"], "Pixel": ["GAL 30", "BDS 34"]}
PROGI = (3.0, 10.0)
METODY = ["M1 sygnal=podnosna", "M2 GPSense 1:1 (amp)", "M3 widmo laczne"]


def sat(k):
    return k.rsplit(" ", 1)[0]


def odl(az1, el1, az2, el2):
    a1, e1, a2, e2 = map(np.radians, (az1, el1, az2, el2))
    c = np.sin(e1) * np.sin(e2) + np.cos(e1) * np.cos(e2) * np.cos(a1 - a2)
    return float(np.degrees(np.arccos(np.clip(c, -1, 1))))


def prog_m1(t0, t1, okres):
    T = len(np.arange(int(np.ceil(t0)), int(np.floor(t1))))
    f0 = 1.0 / okres
    fc = np.arange(0.06, 0.44 + 1e-9, 1.5 / T)
    fc = fc[np.all([np.abs(fc - k * f0) >= 2.0 / T for k in (1, 2, 3)], axis=0)]
    return max(0.05, 1.0 / (1 + len(fc)) + 1e-12)


def etapy(ses):
    z = W.zdarzenia(ses); f = W.fazy(ses); out = []
    for r in z.itertuples():
        if r.etap not in RYTM:
            continue
        wd = np.sort(f[(f.etap == r.etap) & (f.faza == "WDECH") & (f.t >= r.t0 - 0.5) & (f.t <= r.t1 + 0.5)].t.to_numpy())
        if len(wd) < 4:
            continue
        per = np.median(np.diff(wd))
        t1 = min(wd[-1] + per, r.t1)
        out.append((f"{r.etap}#{r.powt}", r.etap, float(wd[0]), float(t1), wd))
    return out


class Sesja:
    def __init__(self, ses, dev):
        self.S, self.cn = M.sesja_amp(ses, dev)
        self.idx = self.S["idx"]
        self.rel = CSI["modulacja"](self.cn)
        self.Cd = self.cn - self.cn.rolling(31, center=True, min_periods=10).median()

    def pozycje(self, t0, t1):
        m = (self.idx >= t0) & (self.idx < t1)
        A = self.S["A"][m]; AZ = self.S["AZ"][m]; EL = self.S["EL"][m]
        out = {}
        for j, k in enumerate(self.S["sig"]):
            if np.isfinite(A[:, j]).mean() < 0.8 or sat(k) in out:
                continue
            az, el = AZ[:, j], EL[:, j]; ok = np.isfinite(az) & np.isfinite(el)
            if ok.sum() == 0:
                continue
            a = np.degrees(np.arctan2(np.sin(np.radians(az[ok])).mean(), np.cos(np.radians(az[ok])).mean())) % 360
            out[sat(k)] = (a, float(el[ok].mean()))
        return out

    def m1(self, t0, t1, rytm, wd):
        ok = dict(t0=t0, t1=t1, wdech=wd, okres=RYTM[rytm])
        df, _ = CSI["test_podnosnych"](self.rel, ok, RYTM[rytm])
        rozp = {sat(k) for k in df.index[df.p_wl <= prog_m1(t0, t1, RYTM[rytm])]}
        return rozp, {sat(k) for k in df.index}

    def m2(self, t0, t1, rytm):
        f0 = 60.0 / RYTM[rytm]
        kw = {sat(k) for k, g in zip(self.S["sig"], self.S["gps"]) if g}
        try:
            p = GO.przebieg(self.S, t0, t1, "_a", 2, False)
        except Exception:
            p = None
        if p is None:
            return set(), kw, np.nan
        t, x, wyb = p
        fpk, _ = GO.czestosc_szczyty(x, t)
        fe = fpk if np.isfinite(fpk) else GO.czestosc_widmo(x)
        return ({sat(k) for k in wyb} if abs(fe - f0) <= 1.0 else set()), kw, fe

    def m3(self, t0, t1, rytm):
        f0 = 60.0 / RYTM[rytm]
        syg = {k: self.Cd[k] for k in self.Cd.columns}
        r = CZ.estymuj(syg, self.idx, t0, t1, M.PASMO, 0.08, 0, 0.8)
        if not r:
            return set(), set(), np.nan
        f, m, fe = r["f"], r["m"], 60 * r["f_est"]
        T = t1 - t0; nfft = int(2 ** np.ceil(np.log2(max(T, 64) * 16)))
        i = int(np.argmin(np.abs(f - r["f_est"])))
        wn, kand = set(), set()
        for k in r["uzyte"]:
            x, _, _ = CZ.wycinek(syg[k], self.idx, t0, t1, 0.8)
            ff, w = CZ.wybielone(x, nfft, 0.08)
            kand.add(sat(k))
            if w[i] >= 4 * np.nanmedian(w[m]):
                wn.add(sat(k))
        return (wn if abs(fe - f0) <= 1.0 else set()), kand, fe


def main():
    buf = io.StringIO(); t_start = time.time()

    def p(s=""):
        print(s, flush=True); buf.write(s + "\n")
    p(f"same_satellite.py v1.1 - {time.strftime('%Y-%m-%d %H:%M')}; sky thresholds {PROGI} deg")
    csv_ref = pd.read_csv(os.path.join(os.path.dirname(TU), "oddech_podnosne", "wyniki", "podnosne_oddech.csv"))
    REFL, NOWY = [], []
    for ter, ses_r in REF.items():
        for dev in ("LC29H", "Pixel"):
            R = Sesja(ses_r, dev)
            refpkt = {}
            for eid, rytm, t0, t1, wd in etapy(ses_r):
                poz = R.pozycje(t0, t1)
                r1, k1 = R.m1(t0, t1, rytm, wd)
                c = csv_ref[(csv_ref.sesja == ses_r) & (csv_ref.urz == dev) & (csv_ref.etap == rytm)
                            & (csv_ref.okres_testu == RYTM[rytm])]
                r1_csv = {sat(k) for k in c.podnosna[c.p_wl <= 0.05]}
                p(f"[regression M1] {OPIS[ses_r]} {dev} {rytm}: now {len(r1)}, csv {len(r1_csv)}, common {len(r1 & r1_csv)}"
                  f"{'  CONSISTENT' if r1 == r1_csv else '  DIFFERENT -> list from csv'}")
                r2, k2, fe2 = R.m2(t0, t1, rytm)
                r3, k3, fe3 = R.m3(t0, t1, rytm)
                lista = {METODY[0]: r1_csv, METODY[1]: r2, METODY[2]: r3,
                         "M4 FineSat (faza, lista 02.11)": set(FINESAT[dev]) if ter == "ogrod" else set()}
                for met, ss in lista.items():
                    for s_ in sorted(ss):
                        az, el = poz.get(s_, (np.nan, np.nan))
                        REFL.append(dict(teren=ter, urz=dev, rytm=rytm, metoda=met, satelita=s_, az=az, el=el))
                        refpkt.setdefault((met, rytm), []).append((s_, az, el))
                p(f"  {OPIS[ses_r]} {dev} {rytm}: M1 {sorted(r1_csv)} | M2 {sorted(r2)} (f {fe2:.2f}) | "
                  f"M3 {sorted(r3)} (f {fe3:.2f})")
            for ses_n in NOWE[ter]:
                N = Sesja(ses_n, dev)
                for eid, rytm, t0, t1, wd in etapy(ses_n):
                    poz = N.pozycje(t0, t1)
                    wyn = {METODY[0]: N.m1(t0, t1, rytm, wd), METODY[1]: N.m2(t0, t1, rytm)[:2],
                           METODY[2]: N.m3(t0, t1, rytm)[:2]}
                    for met in METODY + ["M4 FineSat (faza, lista 02.11)"]:
                        rozp_m = met if met in wyn else None
                        refs = refpkt.get((met, rytm), [])
                        ref_ids = {s_ for s_, _, _ in refs}
                        rozp, kand = wyn[rozp_m] if rozp_m else (set(), set())
                        for s_, (az, el) in poz.items():
                            if met.startswith("M4"):
                                rz = any(s_ in wyn[m_][0] for m_ in METODY); kd = True
                            else:
                                rz = s_ in rozp; kd = s_ in kand
                            d_min = min([odl(az, el, a2, e2) for _, a2, e2 in refs if np.isfinite(a2)], default=np.nan)
                            d_wl = next((odl(az, el, a2, e2) for s2, a2, e2 in refs if s2 == s_ and np.isfinite(a2)), np.nan)
                            NOWY.append(dict(teren=ter, urz=dev, sesja=OPIS[ses_n], etap=eid, rytm=rytm, metoda=met,
                                             satelita=s_, az=az, el=el, kandydat=kd, rozpoznaje=rz, referencyjna=s_ in ref_ids,
                                             odl_wlasna=d_wl, odl_do_punktu_ref=d_min))
                        for s_ in ref_ids - set(poz):
                            NOWY.append(dict(teren=ter, urz=dev, sesja=OPIS[ses_n], etap=eid, rytm=rytm, metoda=met,
                                             satelita=s_, az=np.nan, el=np.nan, kandydat=False, rozpoznaje=False,
                                             referencyjna=True, odl_wlasna=np.nan, odl_do_punktu_ref=np.nan, niewidoczna=True))
            p(f"  ({time.time() - t_start:.0f} s)")
    Rf = pd.DataFrame(REFL); Rf.to_csv(os.path.join(OUT, "referencja.csv"), index=False, encoding="utf-8")
    Nw = pd.DataFrame(NOWY); Nw["niewidoczna"] = Nw.get("niewidoczna", False).fillna(False).astype(bool)
    Nw.to_csv(os.path.join(OUT, "nowe.csv"), index=False, encoding="utf-8")

    prog = 0.05 / 24
    wiersze = []
    p("\n=== REFERENCE SATELLITES AND THEIR FATE IN THE NEW SESSIONS (unit = satellite x rhythm stage)")
    p("    sky cat.: <=3 / <=10 / >10 deg from its own position in the reference session; rozp = the same method recognises again")
    for (ter, dev, met), g in Nw[Nw.referencyjna].groupby(["teren", "urz", "metoda"], sort=False):
        vis = g[~g.niewidoczna]
        k3 = (vis.odl_wlasna <= 3).sum(); k10 = ((vis.odl_wlasna > 3) & (vis.odl_wlasna <= 10)).sum()
        kd = (vis.odl_wlasna > 10).sum()
        p(f"  {ter:<6}{dev:<6}{met:<32} ref.sat. {Rf[(Rf.teren == ter) & (Rf.urz == dev) & (Rf.metoda == met)].satelita.nunique():>2}"
          f" | stages: visible {len(vis)}/{len(g)} (<=3: {k3}, <=10: {k10}, farther: {kd})"
          f" | rozp {int(vis.rozpoznaje.sum())}/{len(vis)}"
          f" [<=3: {int(vis[vis.odl_wlasna <= 3].rozpoznaje.sum())}/{k3}, <=10: {int(vis[vis.odl_wlasna <= 10].rozpoznaje.sum())}/{k3 + k10},"
          f" farther: {int(vis[vis.odl_wlasna > 10].rozpoznaje.sum())}/{kd}]")
    p("\n=== QUESTION A: do the reference satellites recognise breathing more often than the other visible ones (same method)?")
    p("    (M4: recognition = any of M1-M3; others = satellites not on the list, candidates of the given method)")
    for (ter, dev, met), g in Nw[~Nw.niewidoczna].groupby(["teren", "urz", "metoda"], sort=False):
        g = g[g.kandydat | g.referencyjna]
        a = g[g.referencyjna]; b = g[~g.referencyjna]
        if len(a) == 0 or len(b) == 0:
            continue
        tab = [[int(a.rozpoznaje.sum()), int((~a.rozpoznaje).sum())], [int(b.rozpoznaje.sum()), int((~b.rozpoznaje).sum())]]
        pv = fisher_exact(tab, alternative="greater")[1]
        gl = not met.startswith("M4")
        wiersze.append(dict(pytanie="A ta sama satelita", teren=ter, urz=dev, metoda=met, n_ref=len(a), rozp_ref=a.rozpoznaje.mean(),
                            n_pozost=len(b), rozp_pozost=b.rozpoznaje.mean(), p=pv, glowny=gl))
        p(f"  {ter:<6}{dev:<6}{met:<32} ref {a.rozpoznaje.mean():5.0%} ({int(a.rozpoznaje.sum())}/{len(a)})  vs  others "
          f"{b.rozpoznaje.mean():5.0%} ({int(b.rozpoznaje.sum())}/{len(b)})   p {pv:.3g}{'  SIGNIFICANT' if gl and pv <= prog else ''}")
    for prg in PROGI:
        p(f"\n=== QUESTION B (threshold {prg:.0f} deg): do satellites (any) located at the reference satellite's position recognise more often?")
        for (ter, dev, met), g in Nw[~Nw.niewidoczna].groupby(["teren", "urz", "metoda"], sort=False):
            if met.startswith("M4"):
                continue
            g = g[g.kandydat]
            a = g[g.odl_do_punktu_ref <= prg]; b = g[~(g.odl_do_punktu_ref <= prg)]
            if len(a) == 0 or len(b) == 0:
                p(f"  {ter:<6}{dev:<6}{met:<32} no satellites at the reference points (n {len(a)})"); continue
            tab = [[int(a.rozpoznaje.sum()), int((~a.rozpoznaje).sum())], [int(b.rozpoznaje.sum()), int((~b.rozpoznaje).sum())]]
            pv = fisher_exact(tab, alternative="greater")[1]
            inne = int((a.satelita.isin(Rf[(Rf.teren == ter) & (Rf.urz == dev) & (Rf.metoda == met)].satelita) == False).sum())
            wiersze.append(dict(pytanie=f"B to samo miejsce <= {prg:.0f} st.", teren=ter, urz=dev, metoda=met, n_ref=len(a),
                                rozp_ref=a.rozpoznaje.mean(), n_pozost=len(b), rozp_pozost=b.rozpoznaje.mean(), p=pv,
                                glowny=prg == 10.0, inne_satelity=inne))
            p(f"  {ter:<6}{dev:<6}{met:<32} at the point {a.rozpoznaje.mean():5.0%} ({int(a.rozpoznaje.sum())}/{len(a)}, incl. other sat. {inne})"
              f"  vs  rest {b.rozpoznaje.mean():5.0%} ({int(b.rozpoznaje.sum())}/{len(b)})   p {pv:.3g}"
              f"{'  SIGNIFICANT' if prg == 10.0 and pv <= prog else ''}")
    pd.DataFrame(wiersze).to_csv(os.path.join(OUT, "podsumowanie.csv"), index=False, encoding="utf-8")
    p(f"\nMain tests: A (M1-M3) and B at 10 deg = 24; Bonferroni threshold {prog:.1e}. Units are dependent - p is indicative.")
    p(f"Time: {time.time() - t_start:.0f} s")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write(buf.getvalue())


if __name__ == "__main__":
    main()
