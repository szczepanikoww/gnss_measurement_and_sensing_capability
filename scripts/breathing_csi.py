import os
import numpy as np, pandas as pd
import matplotlib
import paths
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import data_breathing as D

_K = 'oddech_podnosne'
TU = paths.wyniki(_K)
OUT = os.path.join(TU, "wyniki"); os.makedirs(OUT, exist_ok=True)
SESJE, DEVS = ["pokoj", "ogrod"], ["LC29H", "Pixel"]
PASMO, BLIND = (0.05, 0.45), (0.08, 0.45)
NFFT, COV, MARG, ROLL, WYB = 8192, 0.8, 10, 31, 0.08
N_PERM = 5000
ETAPY = ["tlo_start", "oddech8", "obecnosc", "oddech10", "tlo_koniec"]
KONTROLE = ["obecnosc", "tlo_start", "tlo_koniec"]
rng = np.random.default_rng(0)

KOL = {"oddech8": "#2a78d6", "oddech10": "#eb6834", "obecnosc": "#1baf7a",
       "tlo_start": "#9a9893", "tlo_koniec": "#6f6d68"}
INK, INK2 = "#0b0b0b", "#52514e"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#c9c7c1", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": "#ecebe7",
                     "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": "white", "axes.facecolor": "white", "legend.frameon": False,
                     "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})
DIV = LinearSegmentedColormap.from_list("d", ["#b8451a", "#eb6834", "#f2f1ee", "#2a78d6", "#184f95"])
SEQ = LinearSegmentedColormap.from_list("s", ["#ffffff", "#cfe0f5", "#2a78d6", "#184f95", "#0b0b0b"])


def modulacja(cn):
    cn = cn.reindex(np.arange(cn.index.min(), cn.index.max() + 1))
    a = 10 ** (cn / 20.0)
    base = a.rolling(ROLL, center=True, min_periods=ROLL // 2).median()
    return a / base - 1.0


def okna(ses):
    z = D.zdarzenia(ses); out = {}
    for etap, okres in (("oddech8", 8), ("oddech10", 10)):
        w = D.wdechy(ses, etap)
        out[etap] = dict(t0=w[0], t1=w[-1] + np.median(np.diff(w)), wdech=w, okres=okres)
    for etap in ("tlo_start", "obecnosc", "tlo_koniec"):
        r = z[z.etap == etap].iloc[0]
        out[etap] = dict(t0=r.t0 + MARG, t1=r.t1 - MARG, wdech=None, okres=None)
    return out


def faza_ref(t, ok, okres):
    if ok["wdech"] is not None and okres == ok["okres"]:
        w = ok["wdech"]; per = np.median(np.diff(w))
        wx = np.append(w, w[-1] + per)
        k = np.clip(np.searchsorted(wx, t, side="right") - 1, 0, len(wx) - 2)
        return k + (t - wx[k]) / (wx[k + 1] - wx[k])
    return (t - ok["t0"]) / okres


def macierz(rel, ok, okres):
    t0, t1 = ok["t0"], ok["t1"]
    if ok["wdech"] is None or okres != ok["okres"]:
        t1 = t0 + np.floor((t1 - t0) / okres) * okres
    t = np.arange(int(np.ceil(t0)), int(np.floor(t1)))
    W = rel.reindex(t)
    W = W.loc[:, W.notna().mean() >= COV]
    W = W.interpolate(limit_direction="both").fillna(0.0)
    W = W.loc[:, W.std() > 1e-6]
    X = W.values - W.values.mean(0)
    return t.astype(float), X, list(W.columns)


def widmo(X):
    n = X.shape[0]
    F = np.fft.rfft(X * np.hanning(n)[:, None], NFFT, axis=0)
    return np.fft.rfftfreq(NFFT, 1.0), np.abs(F) ** 2


def wybiel(f, P):
    df = f[1] - f[0]; h = max(3, int(round(WYB / df)))
    return P / pd.DataFrame(P).rolling(h, center=True, min_periods=1).median().values


def szczyt(f, Pw):
    m = (f >= BLIND[0]) & (f <= BLIND[1]); idx = np.where(m)[0]
    sub = Pw[m]; i = sub.argmax(0); fpk, H = [], []
    for j in range(Pw.shape[1]):
        k = idx[i[j]]
        y0, y1, y2 = Pw[k - 1, j], Pw[k, j], Pw[k + 1, j]
        den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if den != 0 else 0.0
        fpk.append(f[k] + d * (f[1] - f[0])); H.append(y1 / np.median(sub[:, j]))
    return np.array(fpk), np.array(H)


def test_podnosnych(rel, ok, okres):
    t, X, nazwy = macierz(rel, ok, okres)
    T = len(t); f0 = 1.0 / okres
    f, P = widmo(X)
    harm = np.zeros_like(f, bool)
    for k in (1, 2, 3):
        harm |= np.abs(f - k * f0) < 1.5 / T
    band = (f >= PASMO[0]) & (f <= PASMO[1])
    floor = np.median(P[band & ~harm], axis=0)

    def snr(fc):
        mm = np.abs(f - fc) <= 1.0 / T
        return 10 * np.log10(P[mm].max(0) / floor)
    s0 = snr(f0)
    fc = np.arange(0.06, 0.44 + 1e-9, 1.5 / T)
    fc = fc[np.all([np.abs(fc - k * f0) >= 2.0 / T for k in (1, 2, 3)], axis=0)]
    S = np.array([snr(x) for x in fc])
    pwl = (1 + (S >= s0).sum(0)) / (1 + len(fc))
    ph = faza_ref(t, ok, okres)
    m = 2 * np.abs((X * np.exp(-2j * np.pi * ph)[:, None]).mean(0)) * 100
    fpk, H = szczyt(f, wybiel(f, P))
    df = pd.DataFrame(dict(snr=s0, p_wl=pwl, m_proc=m, f_pk=fpk, H=H), index=nazwy)
    return df, (t, X, f, P, floor)


def pca_czestosc(X):
    Xs = X / np.where(X.std(0) > 0, X.std(0), 1)
    U, S, _ = np.linalg.svd(Xs, full_matrices=False)
    pcs = U[:, :3] * S[:3]
    f, P = widmo(pcs)
    fpk, H = szczyt(f, wybiel(f, P))
    j = int(H.argmax())
    return fpk[j], H[j], j + 1, (S[:3] ** 2 / (S ** 2).sum())


def glosowanie(fpk, H, T):
    g = np.arange(BLIND[0], BLIND[1], 0.0005); s = 1.0 / T
    w = np.log(np.maximum(H, 1.0001))
    dens = (w[None, :] * np.exp(-0.5 * ((g[:, None] - fpk[None, :]) / s) ** 2)).sum(1)
    return g[dens.argmax()]


def perm_znakow(d):
    d = np.asarray(d, float); d = d[np.isfinite(d)]
    if len(d) < 3:
        return np.nan, len(d)
    obs = d.mean()
    zn = rng.choice([-1.0, 1.0], size=(N_PERM, len(d)))
    return (1 + ((zn * d).mean(1) >= obs).sum()) / (1 + N_PERM), len(d)


def sat(k):
    return k.rsplit(" ", 1)[0]


WYN, MAC, REL, OKN, GEO = {}, {}, {}, {}, {}
for ses in SESJE:
    OKN[ses] = okna(ses)
    for dev in DEVS:
        cn, geo = D.urzadzenie(ses, dev)
        rel = modulacja(cn); REL[ses, dev] = rel; GEO[ses, dev] = geo
        for etap in ETAPY:
            for okres in (8, 10):
                df, mac = test_podnosnych(rel, OKN[ses][etap], okres)
                WYN[ses, dev, etap, okres] = df; MAC[ses, dev, etap, okres] = mac

L = []
def p(s=""):
    L.append(s); print(s)

p("BREATHING - 'SATELLITE = SUBCARRIER' (WiFi CSI analogy)      breathing_csi.py v1, 01.11.2026")
p("=" * 96)
p("Subcarrier = satellite x band. Linear amplitude, relative modulation r = a/median_31s - 1.")
p("'responds' = p_wl <= 0.05 (SNR at f0 among the highest 5% of its own control frequencies).")
p("Paired test: the same subcarrier, breathing vs control mean (obecnosc, tlo_start, tlo_koniec)")
p("at the same f0; averaged per satellite; p = sign permutation (" + str(N_PERM) + ").")
p("")

rows = []
for ses in SESJE:
    for dev in DEVS:
        p(f"--- {ses.upper()} / {dev}  ({D.SES[ses]['opis']})")
        p("  {:<22}{:>5}{:>9}{:>10}{:>11}{:>11}".format("test (stage @ period)", "n", "reaguje", "SNR med", "m med [%]", "glos f_pk"))
        for etap in ETAPY:
            for okres in (8, 10):
                df = WYN[ses, dev, etap, okres]
                f0 = 1 / okres; T = len(MAC[ses, dev, etap, okres][0])
                trafia = (np.abs(df.f_pk - f0) * 60 <= 0.5).mean()
                nz = "{} @ {} s".format(etap, okres)
                if etap.startswith("oddech") and int(etap[6:]) == okres:
                    nz += "  <- ODDECH"
                elif etap.startswith("oddech"):
                    nz += "  (test cz.)"
                p("  {:<34}{:>4}{:>6.0f}%{:>9.1f}{:>10.2f}{:>9.0f}% ".format(
                    nz, len(df), 100 * (df.p_wl <= 0.05).mean(), df.snr.median(), df.m_proc.median(), 100 * trafia))
                rows.append(dict(sesja=ses, urz=dev, etap=etap, okres=okres, n=len(df),
                                 reaguje=(df.p_wl <= 0.05).mean(), snr_med=df.snr.median(),
                                 m_med=df.m_proc.median(), glos_trafia=trafia, T=T))
        p("  (vote f_pk = fraction of subcarriers whose OWN spectral peak lies within f0 +- 0.5 breaths/min)")
        p("")
TAB1 = pd.DataFrame(rows)

p("=" * 96)
p("PAIRED TEST PER SUBCARRIER (averaged per satellite): delta SNR = breathing - control mean [dB]")
p("  {:<8}{:<7}{:<36}{:>6}{:>10}{:>10}{:>10}".format("sesja", "urz", "porownanie", "n sat", "delta", "p", "werdykt"))
PAR = []
def sparowany(ses, dev, etap, okres, kontrole):
    a = WYN[ses, dev, etap, okres].snr
    k = pd.concat([WYN[ses, dev, c, okres].snr.rename(c) for c in kontrole], axis=1)
    k = k[k.notna().sum(1) >= max(1, len(kontrole) - 1)].mean(1)
    d = (a - k).dropna()
    ds = d.groupby(sat).mean()
    pv, n = perm_znakow(ds.values)
    return ds.mean(), pv, n

for ses in SESJE:
    for dev in DEVS:
        for etap, okres, kontr, opis in (
                ("oddech8", 8, KONTROLE, "oddech8 @8 vs kontrole @8"),
                ("oddech10", 10, KONTROLE, "oddech10 @10 vs kontrole @10"),
                ("oddech10", 8, KONTROLE, "oddech10 @8 vs kontrole @8 (test cz.)"),
                ("oddech8", 10, KONTROLE, "oddech8 @10 vs kontrole @10 (test cz.)"),
                ("obecnosc", 8, ["tlo_start", "tlo_koniec"], "obecnosc @8 vs tla @8 (kontrola)"),
                ("obecnosc", 10, ["tlo_start", "tlo_koniec"], "obecnosc @10 vs tla @10 (kontrola)")):
            dm, pv, n = sparowany(ses, dev, etap, okres, kontr)
            wer = "TAK" if pv <= 0.01 else ("slabo" if pv <= 0.05 else "nie")
            p("  {:<8}{:<7}{:<36}{:>6}{:>+10.2f}{:>10.4f}{:>10}".format(ses, dev, opis, n, dm, pv, wer))
            PAR.append(dict(sesja=ses, urz=dev, porownanie=opis, n_sat=n, delta_snr=dm, p=pv, werdykt=wer))
p("  verdict: YES p <= 0.01; weak p <= 0.05. Samples = satellites (L1/L5 of one satellite averaged).")
p("  Caveat: satellites are not fully independent (shared antenna surroundings) -> p is rather underestimated.")
p("")

p("=" * 96)
p("BLIND FREQUENCY (without f0): subcarrier voting and PCA [breaths/min]")
p("  {:<8}{:<7}{:<12}{:>8}{:>10}{:>9}{:>10}{:>6}{:>8}".format("sesja", "urz", "etap", "f0", "glos", "blad", "PCA", "PC", "H_PCA"))
CZ = []
for ses in SESJE:
    for dev in DEVS:
        for etap in ETAPY:
            okres = OKN[ses][etap]["okres"] or 8
            df = WYN[ses, dev, etap, okres]
            t, X, *_ = MAC[ses, dev, etap, okres]
            fg = glosowanie(df.f_pk.values, df.H.values, len(t))
            fp, Hp, pc, war = pca_czestosc(X)
            f0 = 60.0 / okres if etap.startswith("oddech") else np.nan
            p("  {:<8}{:<7}{:<12}{:>8}{:>10.2f}{:>+9.2f}{:>10.2f}{:>6}{:>8.2f}".format(
                ses, dev, etap, "-" if np.isnan(f0) else "%.1f" % f0, fg * 60,
                (fg * 60 - f0) if not np.isnan(f0) else np.nan, fp * 60, pc, Hp))
            CZ.append(dict(sesja=ses, urz=dev, etap=etap, f0=f0, glos=fg * 60, pca=fp * 60, pc=pc, H_pca=Hp))
CZ = pd.DataFrame(CZ)
p("  (background / presence: no rhythm - the result shows where the 'peak' falls without breathing; compare H_PCA)")
p("")

p("=" * 96)
p("AGREEMENT: do the SAME subcarriers respond (Spearman SNR at f0, common subcarriers)")
def spear(a, b):
    j = pd.concat([a, b], axis=1).dropna()
    if len(j) < 5:
        return np.nan, len(j)
    r = j.rank()
    return r.iloc[:, 0].corr(r.iloc[:, 1]), len(j)
for ses in SESJE:
    for dev in DEVS:
        r1, n1 = spear(WYN[ses, dev, "oddech8", 8].snr, WYN[ses, dev, "oddech10", 10].snr)
        r0, n0 = spear(WYN[ses, dev, "obecnosc", 8].snr, WYN[ses, dev, "obecnosc", 10].snr)
        r2, n2 = spear(WYN[ses, dev, "tlo_start", 8].snr, WYN[ses, dev, "tlo_koniec", 10].snr)
        p(f"  {ses:<7}{dev:<7} oddech8@8 ~ oddech10@10: rho {r1:+.2f} (n {n1});  controls: obecnosc@8 ~ obecnosc@10 "
          f"{r0:+.2f};  tlo_start@8 ~ tlo_koniec@10 {r2:+.2f}")
for ses in SESJE:
    for etap, okres in (("oddech8", 8), ("oddech10", 10), ("obecnosc", 8)):
        r, n = spear(WYN[ses, "LC29H", etap, okres].m_proc, WYN[ses, "Pixel", etap, okres].m_proc)
        p(f"  {ses:<7}LC29H ~ Pixel, {etap}@{okres}: rho m {r:+.2f} (common subcarriers {n})")
p("")

p("=" * 96)
p("RESPONDING SUBCARRIERS (p_wl <= 0.05) in breathing - with satellite azimuth / elevation")
for ses in SESJE:
    for dev in DEVS:
        geo = GEO[ses, dev]
        for etap, okres in (("oddech8", 8), ("oddech10", 10)):
            df = WYN[ses, dev, etap, okres]
            r = df[df.p_wl <= 0.05].sort_values("snr", ascending=False)
            opis = ", ".join("{} ({:.0f}/{:.0f}°, {:.1f}%)".format(
                k, geo.az.get(sat(k), np.nan), geo.el.get(sat(k), np.nan), v.m_proc) for k, v in r.iterrows())
            p(f"  {ses:<7}{dev:<7}{etap}: {len(r)}/{len(df)}  {opis}")
p("  format: subcarrier (azimuth/elevation, modulation depth m)")
p("")

cs = []
for (ses, dev, etap, okres), df in WYN.items():
    g = GEO[ses, dev]
    d = df.copy(); d["sesja"] = ses; d["urz"] = dev; d["etap"] = etap; d["okres_testu"] = okres
    d["az"] = [g.az.get(sat(k), np.nan) for k in d.index]; d["el"] = [g.el.get(sat(k), np.nan) for k in d.index]
    cs.append(d.reset_index().rename(columns={"index": "podnosna"}))
pd.concat(cs).to_csv(os.path.join(OUT, "podnosne_oddech.csv"), index=False, float_format="%.4f")
pd.DataFrame(PAR).to_csv(os.path.join(OUT, "test_sparowany.csv"), index=False, float_format="%.5f")


def kolejnosc(ses, dev, nazwy):
    g = GEO[ses, dev]
    return sorted(nazwy, key=lambda k: (g.az.get(sat(k), 999), k))


def granice(ax, ses, t_ref, y):
    for etap in ETAPY:
        ok = OKN[ses][etap]
        a, b = (ok["t0"] - t_ref) / 60, (ok["t1"] - t_ref) / 60
        ax.axvspan(a, b, color=KOL[etap], alpha=0.10, lw=0)
        ax.text((a + b) / 2, y, etap, ha="center", va="bottom", fontsize=7.5, color=KOL[etap], fontweight="bold")


def pasmowy(X, lo=0.05, hi=0.30):
    F = np.fft.rfft(X, axis=0); f = np.fft.rfftfreq(X.shape[0], 1.0)
    F[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(F, X.shape[0], axis=0)

WYC = 120
for ses in SESJE:
    etapy_c1 = ("oddech8", "obecnosc", "oddech10")
    fig, axs = plt.subplots(2, 3, figsize=(16, 10.5), gridspec_kw=dict(hspace=0.22, wspace=0.06))
    for i, dev in enumerate(DEVS):
        rel = REL[ses, dev]
        wsz = set()
        for etap in etapy_c1:
            wsz |= set(WYN[ses, dev, etap, OKN[ses][etap]["okres"] or 8].index)
        cols = kolejnosc(ses, dev, list(wsz))
        for j, etap in enumerate(etapy_c1):
            ok = OKN[ses][etap]; okres = ok["okres"] or 8
            t, X, f, P, floor = MAC[ses, dev, etap, okres]
            nm = WYN[ses, dev, etap, okres].index
            Y = pasmowy(X); Y = Y / np.where(Y.std(0) > 0, Y.std(0), 1)
            c0 = len(t) // 2 - WYC // 2
            Z = pd.DataFrame(Y[c0:c0 + WYC], columns=nm).reindex(columns=cols)
            ax = axs[i, j]
            ax.imshow(Z.T.values, aspect="auto", cmap=DIV, vmin=-2.5, vmax=2.5, interpolation="nearest",
                      extent=[0, WYC, len(cols) - 0.5, -0.5])
            if ok["wdech"] is not None:
                for w in ok["wdech"]:
                    x = w - t[c0]
                    if 0 <= x <= WYC:
                        ax.axvline(x, color=INK, lw=0.5, alpha=0.55)
            ax.grid(False)
            rg = WYN[ses, dev, etap, okres].p_wl
            ax.set_yticks(range(len(cols)))
            if j == 0:
                g = GEO[ses, dev]
                ax.set_yticklabels([f"{k} {g.az.get(sat(k), np.nan):.0f}°" for k in cols], fontsize=5.3)
            else:
                ax.set_yticklabels([])
            for y, k in enumerate(cols):
                if rg.get(k, 1) <= 0.05:
                    ax.text(WYC + 1, y, "◄", fontsize=5.5, va="center", color=KOL[etap])
            if i == 0:
                ax.set_title(etap + ("  (linie = WDECH)" if ok["wdech"] is not None else "  (no rhythm)"),
                             color=KOL[etap])
            if i == 1:
                ax.set_xlabel("time from segment start [s]")
        axs[i, 0].set_ylabel(dev, fontsize=10, fontweight="bold", color=INK)
    fig.suptitle(f"C1  'CSI' image: amplitude of each subcarrier over time, 120 s from the middle of the stage - "
                 f"{D.SES[ses]['opis']}\n0.05-0.30 Hz filter and row normalisation ONLY for the image; "
                 "rows sorted by azimuth; ◄ = subcarrier responds (p_wl <= 0.05). Breathing = vertical stripes every 8 / 10 s",
                 x=0.01, ha="left", fontweight="bold", fontsize=10.5)
    fig.savefig(os.path.join(OUT, f"C1_csi_czas_{ses}.png"), dpi=130, bbox_inches="tight"); plt.close(fig)

for ses in SESJE:
    fig, axs = plt.subplots(2, 5, figsize=(16, 10), sharex=True, gridspec_kw=dict(wspace=0.08, hspace=0.18))
    for i, dev in enumerate(DEVS):
        wsz = set()
        for etap in ETAPY:
            wsz |= set(WYN[ses, dev, etap, OKN[ses][etap]["okres"] or 8].index)
        cols = kolejnosc(ses, dev, list(wsz))
        for j, etap in enumerate(ETAPY):
            okres = OKN[ses][etap]["okres"] or 8
            t, X, f, P, floor = MAC[ses, dev, etap, okres]
            nm = list(WYN[ses, dev, etap, okres].index)
            m = (f >= 0.05) & (f <= 0.30)
            with np.errstate(divide="ignore", invalid="ignore"):
                Pd = pd.DataFrame(10 * np.log10(P[m] / floor), index=f[m], columns=nm).reindex(columns=cols)
            ax = axs[i, j]
            ax.imshow(Pd.T.values, aspect="auto", cmap=SEQ, vmin=3, vmax=15, interpolation="nearest",
                      extent=[f[m][0] * 60, f[m][-1] * 60, len(cols) - 0.5, -0.5])
            for fr, c in ((7.5, KOL["oddech8"]), (6.0, KOL["oddech10"])):
                ax.axvline(fr, color=c, lw=1.0, ls="--", alpha=0.9)
            ax.grid(False)
            ax.set_yticks(range(len(cols)))
            ax.set_yticklabels(cols if j == 0 else [], fontsize=5)
            if i == 0:
                ax.set_title(etap, color=KOL[etap])
            if i == 1:
                ax.set_xlabel("oddechow / min")
        axs[i, 0].set_ylabel(dev, fontsize=10, fontweight="bold", color=INK)
    fig.suptitle(f"C2  Modulation spectrum of each subcarrier [dB above the spectrum median, 0-15] - {D.SES[ses]['opis']}\n"
                 "lines: 7.5/min (4/4 s rhythm, blue) and 6.0/min (5/5 s rhythm, orange); "
                 "breathing = vertical stripe in many rows", x=0.01, ha="left", fontweight="bold", fontsize=10.5)
    fig.savefig(os.path.join(OUT, f"C2_widmo_podnosnych_{ses}.png"), dpi=130, bbox_inches="tight"); plt.close(fig)

fig, axs = plt.subplots(2, 2, figsize=(13, 8.5), sharey=True, gridspec_kw=dict(hspace=0.35, wspace=0.05))
for i, ses in enumerate(SESJE):
    for j, dev in enumerate(DEVS):
        ax = axs[i, j]; x = 0; ticks = []; lab = []
        for okres, gl in ((8, "oddech8"), (10, "oddech10")):
            inny = "oddech10" if gl == "oddech8" else "oddech8"
            for etap in (gl, inny, "obecnosc", "tlo_start", "tlo_koniec"):
                df = WYN[ses, dev, etap, okres]
                xx = x + rng.uniform(-0.28, 0.28, len(df))
                ok = df.p_wl <= 0.05
                ax.scatter(xx[~ok.values], df.snr[~ok], s=11, color=KOL[etap], alpha=0.45, lw=0)
                ax.scatter(xx[ok.values], df.snr[ok], s=22, color=KOL[etap], alpha=1, lw=0.6, edgecolor=INK)
                ax.plot([x - 0.32, x + 0.32], [df.snr.median()] * 2, color=INK, lw=1.4)
                ax.text(x, 22.3, f"{100 * ok.mean():.0f}%", ha="center", fontsize=7.5, color=INK2)
                ticks.append(x); lab.append(etap.replace("tlo_", "tło ") + ("" if etap != inny else "*"))
                x += 1
            ax.axvline(x - 0.5, color="#c9c7c1", lw=1)
            ax.text(x - 5 + 2, 24.6, f"tested at {60 / okres:.1f}/min (period {okres} s)",
                    ha="center", fontsize=8.5, color=INK, fontweight="bold")
            x += 0.5
        ax.set_xticks(ticks); ax.set_xticklabels(lab, rotation=35, ha="right", fontsize=7.5)
        ax.set_ylim(-4, 26.5)
        ax.set_title(f"{ses} / {dev}", pad=18)
        if j == 0:
            ax.set_ylabel("SNR at f0 [dB]")
fig.suptitle("C3  1 dot = 1 subcarrier (satellite x band). Circled: p_wl <= 0.05 (responds); "
             "% at the top = fraction responding (5% expected without rhythm);\n"
             "line = median; * = the other rhythm tested at the wrong f0 (frequency test)",
             x=0.01, ha="left", fontweight="bold", fontsize=10)
fig.savefig(os.path.join(OUT, "C3_kropki_snr.png"), dpi=130, bbox_inches="tight"); plt.close(fig)

for ses in SESJE:
    fig, axs = plt.subplots(2, 1, figsize=(15, 8.5), gridspec_kw=dict(hspace=0.55))
    for ax, dev in zip(axs, DEVS):
        a8 = WYN[ses, dev, "oddech8", 8]; a10 = WYN[ses, dev, "oddech10", 10]
        k8 = WYN[ses, dev, "obecnosc", 8]; k10 = WYN[ses, dev, "obecnosc", 10]
        cols = kolejnosc(ses, dev, sorted(set(a8.index) | set(a10.index)))
        xs = np.arange(len(cols)); w = 0.38
        for dx, df, kol, nm in ((-w / 2, a8, KOL["oddech8"], "oddech8 (4/4 s) @ 7,5/min"),
                                (w / 2, a10, KOL["oddech10"], "oddech10 (5/5 s) @ 6,0/min")):
            v = df.m_proc.reindex(cols)
            ax.bar(xs + dx, v, w, color=kol, label=nm)
            rg = df.p_wl.reindex(cols) <= 0.05
            ax.scatter(xs[rg.values] + dx, v[rg].values + 0.08, marker="*", s=40, color=INK, zorder=3)
        kk = pd.concat([k8.m_proc, k10.m_proc], axis=1).mean(1).reindex(cols)
        ax.scatter(xs, kk, marker="_", s=120, color=KOL["obecnosc"], lw=2, zorder=4,
                   label="control: presence without rhythm (mean @7.5 and @6.0)")
        g = GEO[ses, dev]
        ax.set_xticks(xs)
        ax.set_xticklabels([f"{k}\n{g.az.get(sat(k), np.nan):.0f}°/{g.el.get(sat(k), np.nan):.0f}°" for k in cols],
                           rotation=90, fontsize=5.8)
        ax.set_ylabel("glebokosc modulacji m [%]")
        ax.set_title(f"{dev}: amplitude of each subcarrier at the breathing rhythm (lock-in to WDECH markers); "
                     f"* = responds (p_wl <= 0.05); below the name: azimuth/elevation")
        ax.legend(loc="upper right", fontsize=7.5, ncol=3)
    fig.suptitle(f"C4  'CSI' profile of breathing - {D.SES[ses]['opis']}", x=0.01, ha="left",
                 fontweight="bold", fontsize=11)
    fig.savefig(os.path.join(OUT, f"C4_profil_csi_{ses}.png"), dpi=130, bbox_inches="tight"); plt.close(fig)

fig, axs = plt.subplots(2, 2, figsize=(13, 8.5), sharey=True, gridspec_kw=dict(hspace=0.3, wspace=0.05))
for i, ses in enumerate(SESJE):
    for j, dev in enumerate(DEVS):
        ax = axs[i, j]
        for x, etap in enumerate(ETAPY):
            okres = OKN[ses][etap]["okres"] or 8
            df = WYN[ses, dev, etap, okres]
            sz = 8 + 14 * np.log(np.maximum(df.H.values, 1))
            ax.scatter(x + rng.uniform(-0.25, 0.25, len(df)), df.f_pk * 60, s=sz, color=KOL[etap], alpha=0.55, lw=0)
            c = CZ[(CZ.sesja == ses) & (CZ.urz == dev) & (CZ.etap == etap)].iloc[0]
            ax.scatter([x + 0.38], [c.glos], marker="<", s=70, color=INK, zorder=4)
            ax.scatter([x + 0.38], [c.pca], marker="D", s=26, facecolor="white", edgecolor=INK, zorder=4)
        for fr, kol in ((7.5, KOL["oddech8"]), (6.0, KOL["oddech10"])):
            ax.axhline(fr, color=kol, lw=1, ls="--")
        ax.set_xticks(range(len(ETAPY))); ax.set_xticklabels(ETAPY, fontsize=8)
        ax.set_ylim(4, 28); ax.set_title(f"{ses} / {dev}")
        if j == 0:
            ax.set_ylabel("subcarrier spectral peak [breaths/min]")
fig.suptitle("C5  Blind frequency as in WiFi CSI: each subcarrier 'votes' with the peak of its spectrum "
             "(size = peak height);\n< = voting result, diamond = PCA over subcarriers; lines 7.5 and "
             "6.0/min = pilot rhythms", x=0.01, ha="left", fontweight="bold", fontsize=10)
fig.savefig(os.path.join(OUT, "C5_glosowanie.png"), dpi=130, bbox_inches="tight"); plt.close(fig)

open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\nwyniki ->", OUT)
