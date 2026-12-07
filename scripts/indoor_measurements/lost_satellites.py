import argparse
import os
import sys

import numpy as np
import pandas as pd
import matplotlib
import paths
import figures_goal2 as F2
matplotlib.use("Agg")
import matplotlib.pyplot as plt

_K = 'rysunki_pracy'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)

SYS = ("G", "E", "C", "R")
SYS_NAZWA = {"G": "GPS", "E": "Galileo", "C": "BeiDou", "R": "GLONASS"}
L1SIG = {"lc29h": {"G": "G1C", "E": "E1C", "C": "C2I", "R": "R1C"},
         "pixel": {"G": "G1", "E": "E1", "C": "C1", "R": "R1"}}
PX_KON = {1: "G", 3: "R", 5: "C", 6: "E"}
EL_MIN = 5.0
UDZ_EPOK = 0.5
PROG_PERC = 2.0
BANDS = [(0, 20), (20, 40), (40, 60), (60, 91)]
BAND_NAME = ["0-20", "20-40", "40-60", "60-90"]
MIEJSCE = {"ref": "zewnatrz", "pok_zamk": "pokoj 1,2 m", "glab": "glab domu 5 m", "piw": "piwnica"}
SERIE = [("LC29H", "lc29h", None), ("Pixel C/N0>0", "pixel", "cn0"), ("Pixel code lock", "pixel", "lock")]


def root_danych(root):
    for c in (root, os.path.join(root, "dane")):
        if os.path.isdir(os.path.join(c, "malina_0211", "sesje")):
            return c
    sys.exit(f"malina_0211\\sesje not found in {root} or in {os.path.join(root, 'dane')}")


def gsv_niebo(path):
    out, t = [], None
    for m in F2.NMEA_RE.finditer(open(path, "rb").read()):
        c = 0
        for b in m.group(1) + m.group(2) + b"," + m.group(3):
            c ^= b
        if c != int(m.group(4), 16):
            continue
        f = m.group(3).decode("ascii", "replace").split(",")
        if m.group(2) == b"GGA":
            try:
                t = (int(f[0][:2]) * 3600 + int(f[0][2:4]) * 60 + int(float(f[0][4:])) + F2.LEAP) % 86400
            except (ValueError, IndexError):
                pass
            continue
        sid = F2.TALKER.get(m.group(1).decode())
        if sid is None or t is None:
            continue
        g = f[3:]
        if len(g) % 4 == 1:
            g = g[:-1]
        for i in range(0, len(g) - 3, 4):
            if not g[i] or not g[i + 1]:
                continue
            try:
                n, e = int(g[i]), float(g[i + 1])
                az = float(g[i + 2]) if g[i + 2] else np.nan
                snr = float(g[i + 3]) if g[i + 3] else np.nan
            except ValueError:
                continue
            if sid == "R":
                n -= 64
            out.append((t, f"{sid}{n:02d}", e, az, snr))
    d = pd.DataFrame(out, columns=["t", "sat", "el", "az", "snr"])
    if len(d):
        d = d.groupby(["t", "sat"], as_index=False).agg(el=("el", "median"), az=("az", "median"), snr=("snr", "max"))
    return d


def pixel_raw(path, a, b):
    rows, kr = [], None
    for line in open(path, errors="replace"):
        if line.startswith("# Raw,"):
            kr = {n: i for i, n in enumerate(line[2:].strip().split(","))}
            continue
        if line.startswith("Raw,") and kr:
            f = line.split(",")
            try:
                k = PX_KON.get(int(f[kr["ConstellationType"]]))
                if not k or float(f[kr["Cn0DbHz"]]) <= 0:
                    continue
                t = (int(round(float(f[kr["utcTimeMillis"]]) / 1000.0)) + 18) % 86400
                pas = "5" if float(f[kr["CarrierFrequencyHz"]] or 1.575e9) < 1.3e9 else "1"
                rows.append((t, f"{k}{int(f[kr['Svid']]):02d}", pas, int(f[kr["State"]]) & 1))
            except (ValueError, IndexError, KeyError):
                continue
    d = pd.DataFrame(rows, columns=["t", "sat", "sig", "lock"])
    return d[(d.t >= a) & (d.t <= b)]


def srednia_na_epoke(d, kol):
    if not len(d):
        return np.nan, 0
    n = d.groupby("t")[kol].nunique()
    return float(n.mean()), int(len(n))


def main():
    ap = argparse.ArgumentParser(description="Goal 2: share of lost satellites and attenuation including them")
    ap.add_argument("--root", default=paths.inz_root())
    ap.add_argument("--out", default=None, help="results folder (default <root>\\wyniki\\cel2_utracone)")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    rd = root_danych(root)
    out = os.path.abspath(a.out or paths.stary("wyniki", "cel2_utracone"))
    os.makedirs(out, exist_ok=True)
    buf = []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)

    p(f"lost_satellites.py v1 - dane {rd}; elewacja >= {EL_MIN} st.; 'utracony' = sledzony w < {UDZ_EPOK:.0%} epok, "
      f"in which it is above the horizon; tracking threshold = {PROG_PERC:.0f}th percentile of C/N0 L1 indoors")
    print("reading the 03.10 series data (figures_goal2.load) ...")
    import inspect
    D = F2.load(root if '"dane"' in inspect.getsource(F2.load) else rd)
    curve = F2.attenuation(D)
    D = D[D.sat.str[0].isin(SYS)]
    seg = {o: (F2.sek(t0), F2.sek(t1)) for o, _, _, t0, t1 in F2.ODC}
    kat = {o: k for o, k, _, _, _ in F2.ODC}
    pix = {o: os.path.join(rd, "malina_0211", "sesje", k, "pixel", px + ".txt") for o, k, px, _, _ in F2.ODC}
    miejsca = ["ref"] + list(F2.PLACES)

    sled = {}
    for o in miejsca:
        a0, b0 = seg[o]
        q = D[(D.dev == "lc29h") & (D.odc == o)][["t", "sat", "sig"]]
        sled[("LC29H", o)] = q
        px = pixel_raw(pix[o], a0, b0)
        sled[("Pixel C/N0>0", o)] = px
        sled[("Pixel code lock", o)] = px[px.lock == 1]

    p("\n=== (1) SHARE OF LOST RELATIVE TO OUTDOORS: 1 - mean(place) / mean(outdoors), per 1 s epoch")
    p("    (satellites; in brackets signals = satellite x band)")
    wiersze = []
    for nazwa, _, _ in SERIE:
        ref_s, _ = srednia_na_epoke(sled[(nazwa, "ref")], "sat")
        dd = sled[(nazwa, "ref")]
        ref_g, _ = srednia_na_epoke(dd.assign(sg=dd.sat + dd.sig.astype(str)), "sg")
        for o in miejsca:
            dd = sled[(nazwa, o)]
            ms, ne = srednia_na_epoke(dd, "sat")
            mg, _ = srednia_na_epoke(dd.assign(sg=dd.sat + dd.sig.astype(str)), "sg")
            wiersze.append(dict(seria=nazwa, miejsce=MIEJSCE[o], epok=ne, sat_na_epoke=round(ms, 2),
                                sat_ref=round(ref_s, 2), udzial_utraconych_sat=round(1 - ms / ref_s, 3),
                                syg_na_epoke=round(mg, 2), syg_ref=round(ref_g, 2),
                                udzial_utraconych_syg=round(1 - mg / ref_g, 3)))
            if o != "ref":
                p(f"  {nazwa:<16}{MIEJSCE[o]:<16} {ms:5.1f} / {ref_s:5.1f} sat. -> lost {1 - ms / ref_s:6.1%}"
                  f"   (signals {mg:5.1f} / {ref_g:5.1f} -> {1 - mg / ref_g:6.1%})")
    U1 = pd.DataFrame(wiersze)
    U1.to_csv(os.path.join(out, "udzial_utraconych.csv"), index=False, encoding="utf-8-sig")
    p("  Note: outdoors = 19:01-19:54 GPS, places 20:52-22:03 - the number of satellites above the horizon changes by a few percent\n"
      "  in that time; definition (2) is more accurate if GSV allows it.")

    p("\n=== (2) SHARE OF LOST RELATIVE TO THE SKY (GSV LC29H, elevation >= 5 deg)")
    niebo = {}
    for o in miejsca:
        a0, b0 = seg[o]
        g = gsv_niebo(os.path.join(rd, "malina_0211", "sesje", kat[o], "raw.bin"))
        g = g[(g.t >= a0) & (g.t <= b0) & g.sat.str[0].isin(SYS)]
        niebo[o] = g
        bez = g.snr.isna().mean() if len(g) else np.nan
        p(f"  {MIEJSCE[o]:<16} GSV entries {len(g)}, of which without SNR (untracked): {bez:.1%}")
    gsv_ok = all(len(niebo[o]) for o in miejsca) and any(niebo[o].snr.isna().any() for o in F2.PLACES)
    if not gsv_ok:
        p("  GSV has no entries without SNR indoors -> LC29H reports only tracked satellites; definitions (2) and (3)"
          " are NOT computed (only (1) remains).")
    pasma, tlum = [], []
    if gsv_ok:
        prog = {}
        for dev in ("lc29h", "pixel"):
            x = D[(D.dev == dev) & D.odc.isin(F2.PLACES) & D.sig.isin(L1SIG[dev].values())].cn0
            prog[dev] = float(np.percentile(x, PROG_PERC)) if len(x) else np.nan
        p(f"  tracking threshold (2nd percentile of C/N0 L1 indoors): LC29H {prog['lc29h']:.1f}, Pixel {prog['pixel']:.1f} dB-Hz")
        for o in miejsca:
            g = niebo[o]
            g = g[g.el >= EL_MIN]
            nad = g.groupby("sat").agg(n=("t", "nunique"), el=("el", "median"))
            epok_seg = g.t.nunique()
            nad = nad[nad.n >= UDZ_EPOK * epok_seg]
            gv = g[g.sat.isin(nad.index)][["t", "sat"]].drop_duplicates()
            for nazwa, dev, _ in SERIE:
                s = sled[(nazwa, o)][["t", "sat"]].drop_duplicates().assign(jest=1)
                m_ = gv.merge(s, on=["t", "sat"], how="left")
                udz = m_.jest.notna().groupby(m_.sat).mean().reindex(nad.index).fillna(0.0)
                nad_ = nad.assign(udz=udz, utracony=udz < UDZ_EPOK)
                for (lo, hi), bn in zip(BANDS, BAND_NAME):
                    b_ = nad_[(nad_.el >= lo) & (nad_.el < hi)]
                    pasma.append(dict(seria=nazwa, miejsce=MIEJSCE[o], pasmo_elewacji=bn, nad_horyzontem=len(b_),
                                      utraconych=int(b_.utracony.sum()),
                                      udzial=round(b_.utracony.mean(), 3) if len(b_) else np.nan))
                pasma.append(dict(seria=nazwa, miejsce=MIEJSCE[o], pasmo_elewacji="wszystkie", nad_horyzontem=len(nad_),
                                  utraconych=int(nad_.utracony.sum()), udzial=round(nad_.utracony.mean(), 3)))
                if nazwa == "Pixel code lock":
                    continue
                q = D[(D.dev == dev) & (D.odc == o) & D.sig.isin(L1SIG[dev].values())].dropna(subset=["tl"])
                tl_sat = q.groupby("sat").tl.median()
                vals, cenz = [], []
                for sat, r in nad_.iterrows():
                    if not r.utracony and sat in tl_sat.index:
                        vals.append(float(tl_sat[sat]))
                        cenz.append(False)
                    elif r.utracony:
                        rc = curve.get((dev, L1SIG[dev][sat[0]], int(r.el // 10)), np.nan)
                        if np.isfinite(rc) and np.isfinite(prog[dev]):
                            vals.append(max(rc - prog[dev], 0.0))
                            cenz.append(True)
                vals, cenz = np.array(vals), np.array(cenz, bool)
                tylko = vals[~cenz]
                tlum.append(dict(seria=nazwa, miejsce=MIEJSCE[o], satelitow=len(vals), utraconych=int(cenz.sum()),
                                 mediana_sledzone=round(float(np.median(tylko)), 1) if len(tylko) else np.nan,
                                 mediana_z_utraconymi_dolna_granica=round(float(np.median(vals)), 1) if len(vals) else np.nan,
                                 mediana_obserwacji_jak_w_pracy=round(float(q.tl.median()), 1) if len(q) else np.nan))
        P = pd.DataFrame(pasma)
        T = pd.DataFrame(tlum)
        P.to_csv(os.path.join(out, "pasma_elewacji.csv"), index=False, encoding="utf-8-sig")
        T.to_csv(os.path.join(out, "tlumienie_z_utraconymi.csv"), index=False, encoding="utf-8-sig")
        for nazwa, _, _ in SERIE:
            p(f"\n  {nazwa}: lost / above the horizon (share) per elevation band " + " / ".join(BAND_NAME) + " / total")
            for o in miejsca:
                r = P[(P.seria == nazwa) & (P.miejsce == MIEJSCE[o])]
                p(f"    {MIEJSCE[o]:<16}" + "  ".join(f"{int(x.utraconych)}/{int(x.nad_horyzontem)}"
                                                    + (f" ({x.udzial:.0%})" if np.isfinite(x.udzial) else "")
                                                    for x in r.itertuples()))
        p("\n=== (3) ATTENUATION WITH LOST (band L1, median over satellites) [dB]")
        p("    'as in the thesis' = median over tracked observations (tlumienie.csv); 'with lost' = lower bound")
        for r in T.itertuples():
            p(f"  {r.seria:<16}{r.miejsce:<16} as in thesis {r.mediana_obserwacji_jak_w_pracy:5.1f} | tracked "
              f"{r.mediana_sledzone:5.1f} | with lost >= {r.mediana_z_utraconymi_dolna_granica:5.1f} "
              f"({r.utraconych}/{r.satelitow} lost)")

    fig, axs = plt.subplots(1, 2 if gsv_ok else 1, figsize=(12 if gsv_ok else 6.5, 4.2), squeeze=False)
    ax = axs[0, 0]
    pl = [MIEJSCE[o] for o in F2.PLACES]
    x = np.arange(len(pl))
    for k, (nazwa, _, _) in enumerate(SERIE):
        v = [U1[(U1.seria == nazwa) & (U1.miejsce == m)].udzial_utraconych_sat.iloc[0] * 100 for m in pl]
        ax.bar(x + (k - 1) * 0.27, v, 0.25, label=nazwa)
        for xi, vi in zip(x + (k - 1) * 0.27, v):
            ax.text(xi, vi + 1, f"{vi:.0f}", ha="center", fontsize=8)
    ax.set_xticks(x, pl)
    ax.set_ylabel("% of satellites lost relative to outdoors")
    ax.set_title("(1) per epoch, relative to the outdoor segment", fontsize=9, loc="left")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    if gsv_ok:
        ax = axs[0, 1]
        P = pd.DataFrame(pasma)
        q = P[(P.seria == "LC29H") & (P.pasmo_elewacji != "wszystkie")]
        for k, o in enumerate(F2.PLACES):
            r = q[q.miejsce == MIEJSCE[o]]
            ax.bar(np.arange(len(BAND_NAME)) + (k - 1) * 0.27, r.udzial * 100, 0.25, label=MIEJSCE[o])
        ax.set_xticks(np.arange(len(BAND_NAME)), [b + " st." for b in BAND_NAME])
        ax.set_ylabel("% of satellites above the horizon lost")
        ax.set_title("(2) LC29H by elevation (sky from GSV)", fontsize=9, loc="left")
        ax.legend(fontsize=8)
        ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "utracone_satelity.png"), dpi=150)
    plt.close(fig)
    open(os.path.join(out, "raport.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")
    print(f"\nResults: {out}")


if __name__ == "__main__":
    main()
