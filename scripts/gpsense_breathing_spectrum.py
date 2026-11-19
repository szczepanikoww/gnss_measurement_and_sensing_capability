import os
import sys
import time
import warnings
import paths

warnings.filterwarnings("ignore")
_K = 'oddech_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import breathing_rate_per_satellite as CS

OUT = os.path.join(TU, "wyniki_1511_gpsense_widmo")
TOL = CS.TOL


def widmo_przebiegu(x, fs, pasmo):
    n = len(x)
    nf = 8 * n
    P = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(n), nf)) ** 2
    f = np.fft.rfftfreq(nf, 1 / fs)
    m = (f >= pasmo[0]) & (f <= pasmo[1])
    med = np.median(P[m])
    return 60 * f, P / med if med > 0 else P, m


def jeden(TS, S, CZ, M, t0, t1, f0):
    GO = TS.GO
    try:
        r = GO.przebieg(S.S, t0, t1, "_a", 2, False)
    except Exception as e:
        return dict(brak=f"przebieg: {type(e).__name__}")
    fl, sz, wd = CS.szczyty(S, CZ, M, t0, t1)
    if r is None:
        return dict(brak="GPSense nie wybral sektorow / za krotkie okno", fl=fl, wd=wd)
    t, x, wyb = r
    fs = 1.0 / np.median(np.diff(t)) if len(t) > 1 else 25.0
    fpk, pk = GO.czestosc_szczyty(x, t)
    fw, P, m = widmo_przebiegu(x, fs, M.PASMO)
    fwid = float(fw[m][np.argmax(P[m])])
    nfft = int(2 ** np.ceil(np.log2(max(t1 - t0, 64) * 16)))
    wyb_w = {}
    for k in wyb:
        if k not in S.Cd.columns:
            continue
        xx, _, _ = CZ.wycinek(S.Cd[k], S.idx, t0, t1, CS.POKRYCIE)
        if xx is None or np.nanstd(xx) == 0:
            continue
        ff, w = CZ.wybielone(xx, nfft, CS.WYBIEL)
        mm = (ff >= M.PASMO[0]) & (ff <= M.PASMO[1])
        i = int(np.nanargmax(np.where(mm, w, np.nan)))
        wyb_w[k] = (60 * ff, w, 60 * float(ff[i]))
    return dict(t=t, x=x, wyb=wyb, fpk=float(fpk), pk=np.asarray(pk, int), fw=fw, P=P, m=m, fwid=fwid,
                fl=fl, wd=wd, wyb_w=wyb_w)


def rysuj(E, pasmo, path):
    f0 = E["f0"]
    with plt.rc_context(matplotlib.rcParamsDefault):
        fig, axs = plt.subplots(len(CS.URZ), 2, figsize=(15, 6.6), gridspec_kw=dict(width_ratios=[1, 1.25]))
        for row, dev in enumerate(CS.URZ):
            axt, axf = axs[row]
            d = E["dev"].get(dev)
            if d is None or "brak" in d:
                for ax in (axt, axf):
                    ax.text(0.5, 0.5, f"{dev}: no GPSense waveform" + (f"\n({d['brak']})" if d else ""),
                            transform=ax.transAxes, ha="center", va="center")
                axt.set_ylabel(dev)
                if d is not None and d.get("wd") is not None:
                    wd = d["wd"]
                    x = 60 * wd["f"]
                    vis = (x >= 1.5) & (x <= 30)
                    lz = wd["laczne"] / np.nanmedian(wd["laczne"][wd["m"]])
                    axf.plot(x[vis], lz[vis], color="#2b4c8c", lw=1, ls="--", alpha=0.7,
                             label=f"breathing_rate.py (comparison): {d['fl']:.2f} /min")
                    axf.axvline(f0, color="tab:green", ls="--", lw=1, label=f"pilot f0 {f0:.2f} /min")
                    axf.legend(fontsize=7, loc="upper right")
                    axf.set_xlim(1.5, 30.5)
                continue
            t, x = d["t"], d["x"]
            axt.plot(t, x, color="#2b4c8c", lw=0.8)
            if len(d["pk"]):
                axt.plot(t[d["pk"]], x[d["pk"]], "v", color="tab:red", ms=6,
                         label=f"GPSense peaks: {len(d['pk'])} -> {d['fpk']:.2f} /min")
            for j, tw in enumerate(E["wdech"] - E["t0"]):
                axt.axvline(tw, color="tab:green", lw=0.8, alpha=0.7, label="metronome WDECH" if j == 0 else None)
            axt.set_xlim(0, E["t1"] - E["t0"])
            axt.set_ylabel(f"{dev}\nGPSense waveform\n(rel. units)", fontsize=8)
            axt.legend(fontsize=7, loc="upper right")
            axt.grid(True, alpha=0.3)
            vis = (d["fw"] >= 1.5) & (d["fw"] <= 30)
            ax2 = axf.twinx()
            opis = []
            for k, (ff, w, fp) in d["wyb_w"].items():
                tr = abs(fp - f0) <= TOL
                v = (ff >= 1.5) & (ff <= 30)
                ax2.plot(ff[v], w[v], color="tab:orange" if tr else "0.6", lw=0.9, alpha=0.7)
                opis.append(f"{k}: peak {fp:.2f} /min" + (" (w f0)" if tr else ""))
            ax2.set_ylabel("1 Hz signal spectrum\n(whitened)", fontsize=8, color="0.4")
            ax2.tick_params(axis="y", labelsize=8, colors="0.4")
            axf.set_zorder(ax2.get_zorder() + 1)
            axf.patch.set_visible(False)
            axf.axvspan(60 * pasmo[0], 60 * pasmo[1], color="0.5", alpha=0.08)
            axf.plot(d["fw"][vis], d["P"][vis], color="#2b4c8c", lw=1.2, label="GPSense waveform spectrum")
            wd = d["wd"]
            if wd is not None:
                xx = 60 * wd["f"]
                v2 = (xx >= 1.5) & (xx <= 30)
                lz = wd["laczne"] / np.nanmedian(wd["laczne"][wd["m"]])
                skala = np.nanmax(d["P"][vis]) / max(np.nanmax(lz[v2]), 1e-9)
                axf.plot(xx[v2], lz[v2] * skala, color="#2b4c8c", lw=0.8, ls="--", alpha=0.5,
                         label=f"pooled spectrum breathing_rate.py (rescaled): {d['fl']:.2f} /min")
            axf.axvline(f0, color="tab:green", ls="--", lw=1, label=f"pilot f0 {f0:.2f} /min")
            if np.isfinite(d["fpk"]):
                axf.axvline(d["fpk"], color="tab:red", lw=1, label=f"GPSense (peaks) {d['fpk']:.2f} /min")
            axf.legend(fontsize=7, loc="upper right")
            axf.text(0.01, 0.97, "selected by GPSense:\n" + ("\n".join(opis) or "-"), transform=axf.transAxes,
                     ha="left", va="top", fontsize=7, bbox=dict(boxstyle="round", fc="white", ec="0.8", alpha=0.9))
            axf.set_ylabel("power / median in band", fontsize=8)
            axf.set_xlim(1.5, 30.5)
            axf.set_ylim(0, 1.15 * np.nanmax(d["P"][vis]))
            axf.grid(True, alpha=0.3)
        axs[-1, 0].set_xlabel("time in stage [s]")
        axs[-1, 1].set_xlabel("frequency [breaths/min]")
        fig.suptitle(f"GPSense 1:1 (amp) - {E['opis']} - {E['etap']} (rhythm {f0:.1f} /min); window "
                     f"{E['t1'] - E['t0']:.0f} s", fontsize=10)
        fig.tight_layout()
        fig.savefig(path, dpi=150)
        plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    buf = []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)

    t_start = time.time()
    import same_satellite as TS
    CZ, M = TS.CZ, TS.M
    p(f"gpsense_breathing_spectrum.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; GPSense 1:1 (amp): GO.przebieg(..., '_a', 2) "
      f"+ GO.czestosc_szczyty; band {M.PASMO} Hz; hit |error| <= {TOL} /min")
    f0s = {r: 60.0 / T for r, T in TS.RYTM.items()}
    ETAPY, wiersze = {}, []
    for ses in CS.SESJE:
        opis = TS.OPIS.get(ses, ses)
        et = TS.etapy(ses)
        for dev in CS.URZ:
            try:
                S = TS.Sesja(ses, dev)
            except Exception as e:
                p(f"{opis} {dev}: not loaded ({type(e).__name__}: {e})")
                continue
            for eid, rytm, t0, t1, wdech in et:
                f0 = f0s[rytm]
                E = ETAPY.setdefault((ses, eid), dict(opis=opis, etap=eid, f0=f0, t0=t0, t1=t1, wdech=np.asarray(wdech),
                                                      dev={}))
                d = jeden(TS, S, CZ, M, t0, t1, f0)
                E["dev"][dev] = d
                fpk = d.get("fpk", np.nan)
                wiersze.append(dict(sesja=opis, urz=dev, etap=eid, f0=f0, okno_s=round(t1 - t0, 1),
                                    gpsense_szczyty=round(fpk, 3) if np.isfinite(fpk) else np.nan,
                                    gpsense_trafia=bool(np.isfinite(fpk) and abs(fpk - f0) <= TOL),
                                    gpsense_widmo_przebiegu=round(d.get("fwid", np.nan), 3),
                                    czestosc_py=round(d.get("fl", np.nan), 3),
                                    czestosc_py_trafia=bool(np.isfinite(d.get("fl", np.nan)) and abs(d["fl"] - f0) <= TOL),
                                    wybrane=", ".join(d.get("wyb", [])),
                                    wybrane_w_f0=sum(abs(v[2] - f0) <= TOL for v in d.get("wyb_w", {}).values()),
                                    brak=d.get("brak", "")))
    T = pd.DataFrame(wiersze)
    T.to_csv(os.path.join(OUT, "etapy.csv"), index=False, encoding="utf-8-sig")
    for (ses, eid), E in ETAPY.items():
        plik = os.path.join(OUT, f"gpsense_{ses}_{eid.replace('#', '_')}.png")
        rysuj(E, M.PASMO, plik)
        p(f"figure: {plik}")
    if len(T):
        p("\n| session | dev | stage | f0 | GPSense (peaks) | breathing_rate.py | selected signals (peak at f0) |")
        p("|---|---|---|---|---|---|---|")
        for r in T.itertuples():
            g = f"{r.gpsense_szczyty:.2f}{' ✓' if r.gpsense_trafia else ''}" if np.isfinite(r.gpsense_szczyty) else "—"
            c = f"{r.czestosc_py:.2f}{' ✓' if r.czestosc_py_trafia else ''}" if np.isfinite(r.czestosc_py) else "—"
            p(f"| {r.sesja} | {r.urz} | {r.etap} | {r.f0:.1f} | {g} | {c} | {r.wybrane or '—'} ({r.wybrane_w_f0}/2) |")
        p(f"\nHits (|error| <= {TOL} /min): GPSense {int(T.gpsense_trafia.sum())}/{len(T)}, "
          f"breathing_rate.py {int(T.czestosc_py_trafia.sum())}/{len(T)}; stages without a GPSense waveform: "
          f"{int((T.brak != '').sum())}")
    p(f"\nTime: {time.time() - t_start:.0f} s; results: {OUT}")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")


if __name__ == "__main__":
    main()