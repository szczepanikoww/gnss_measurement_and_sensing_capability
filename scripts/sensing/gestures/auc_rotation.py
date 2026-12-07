import os
import sys
import time
from math import sqrt
import paths

_K = 'gesty_podnosne'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import gestures_csi as GC

OUT = os.path.join(TU, "wyniki_auc_obrot")
L_, P_, C_ = "OBROT_W_LEWO", "OBROT_W_PRAWO", "IDZ"
N_NULL = 2000
rng = np.random.default_rng(19)


def hanley_mcneil(a, n1, n2):
    if not np.isfinite(a) or n1 == 0 or n2 == 0:
        return np.nan, np.nan
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    se = sqrt(max((a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a)) / (n1 * n2), 0))
    return max(0.0, a - 1.96 * se), min(1.0, a + 1.96 * se)


def auc_klasy(Z, y, rnd, pos_kl, neg_kl, kierunki=(("r1", "r2"), ("r2", "r1"))):
    pos, neg, per = [], [], {}
    for tr, te in kierunki:
        s = Z[(rnd == tr) & np.isin(y, pos_kl)].mean(0)
        pp = list(GC.cos(Z[(rnd == te) & np.isin(y, pos_kl)], s))
        nn = list(GC.cos(Z[(rnd == te) & np.isin(y, neg_kl)], s))
        per[f"{tr}->{te}"] = GC.auc(pp, nn)[0]
        pos += pp
        neg += nn
    return GC.auc(pos, neg)[0], len(pos), len(neg), per


def null_auc(Z, y, rnd, pos_kl, neg_kl):
    m = np.isin(y, list(pos_kl) + list(neg_kl))
    out = []
    for _ in range(N_NULL):
        yp = y.copy()
        for r in ("r1", "r2"):
            k = m & (rnd == r)
            yp[k] = rng.permutation(y[k])
        out.append(auc_klasy(Z, yp, rnd, pos_kl, neg_kl)[0])
    return np.array(out)


def main():
    os.makedirs(OUT, exist_ok=True)
    buf = []

    def p(s=""):
        print(s, flush=True)
        buf.append(s)

    t0 = time.time()
    p(f"auc_rotation.py v1 - {time.strftime('%Y-%m-%d %H:%M')}; permutacje {N_NULL}; metoda = gestures_csi.ocena_klasy")
    wiersze = []
    for s in GC.D.SES:
        if not s.endswith("g4"):
            continue
        for dev in ("LC29H", "Pixel"):
            if dev == "Pixel" and not GC.D.SES[s].get("pixel", True):
                continue
            try:
                R = GC.przygotuj(s, dev)
            except Exception as e:
                p(f"{s} {dev}: not loaded ({type(e).__name__}: {e})")
                continue
            Z, y, rnd = R["Z"], np.asarray(R["y"], dtype=object), np.asarray(R["rnd"])
            n_l, n_p, n_c = (int(np.sum(y == k)) for k in (L_, P_, C_))
            p(f"\n=== {s} | {dev} | signals {len(R['sig'])} | turn L {n_l}, turn R {n_p}, walking {n_c}")
            a, n1, n2, per = auc_klasy(Z, y, rnd, [L_, P_], [C_])
            lo, hi = hanley_mcneil(a, n1, n2)
            p(f"  Turn (L+R) vs walking: AUC {a:.2f} (95% CI Hanley-McNeil {lo:.2f}-{hi:.2f}; n {n1} / {n2}); "
              f"H5 directions: " + ", ".join(f"{k} {v:.2f}" for k, v in per.items()))
            nul = null_auc(Z, y, rnd, [L_, P_], [C_])
            q025, q975 = np.percentile(nul, [2.5, 97.5])
            p_low = (1 + np.sum(nul <= a)) / (1 + len(nul))
            p_dwu = min(1.0, 2 * min(p_low, (1 + np.sum(nul >= a)) / (1 + len(nul))))
            p(f"  H1/H2 null distribution (permutations): mean {nul.mean():.3f}, 2,5-97,5% {q025:.2f}-{q975:.2f}; "
              f"P(null <= obs) {p_low:.3f}, two-sided p {p_dwu:.3f}")
            cos_lp = {}
            for r in ("r1", "r2"):
                sL, sP = Z[(rnd == r) & (y == L_)].mean(0), Z[(rnd == r) & (y == P_)].mean(0)
                cos_lp[r] = float(GC.cos(sL[None], sP)[0])
            aL = auc_klasy(Z, y, rnd, [L_], [C_])[0]
            aP = auc_klasy(Z, y, rnd, [P_], [C_])[0]
            p(f"  H3 cos(char. L, char. R): r1 {cos_lp['r1']:+.2f}, r2 {cos_lp['r2']:+.2f} (< 0 = opposite patterns); "
              f"AUC separately: L vs walking {aL:.2f}, R vs walking {aP:.2f}")
            cos_tc, en = {}, {}
            for r in ("r1", "r2"):
                sT = Z[(rnd == r) & np.isin(y, [L_, P_])].mean(0)
                sC = Z[(rnd == r) & (y == C_)].mean(0)
                cos_tc[r] = float(GC.cos(sT[None], sC)[0])
                en[r] = (float(np.linalg.norm(sT)), float(np.linalg.norm(sC)))
            Zs = R["Zs"]
            idx = rng.choice(len(Zs), min(len(Zs), max(n_l + n_p, 1) // 2 or 1), replace=False)
            en_sp = float(np.linalg.norm(Zs[idx].mean(0)))
            p(f"  H4 cos(char. turn, char. walking): r1 {cos_tc['r1']:+.2f}, r2 {cos_tc['r2']:+.2f}; energy "
              f"of the characteristics (z-score norm): turn {np.mean([e[0] for e in en.values()]):.1f}, walking "
              f"{np.mean([e[1] for e in en.values()]):.1f}, rest (mean over the same number of windows) {en_sp:.1f}")
            wiersze.append(dict(sesja=s, urz=dev, n_obrot=n1, n_chodzenie=n2, auc=a, ci_lo=lo, ci_hi=hi,
                                auc_r1_r2=per.get("r1->r2"), auc_r2_r1=per.get("r2->r1"), null_srednia=nul.mean(),
                                null_q025=q025, null_q975=q975, p_null_le=p_low, p_dwustronne=p_dwu,
                                cos_L_P_r1=cos_lp["r1"], cos_L_P_r2=cos_lp["r2"], auc_L=aL, auc_P=aP,
                                cos_obrot_chodzenie_r1=cos_tc["r1"], cos_obrot_chodzenie_r2=cos_tc["r2"],
                                energia_obrot=np.mean([e[0] for e in en.values()]),
                                energia_chodzenie=np.mean([e[1] for e in en.values()]), energia_spoczynek=en_sp))
            fig, ax = plt.subplots(figsize=(6.5, 3.2))
            ax.hist(nul, bins=40, color="0.7")
            ax.axvline(a, color="tab:red", lw=1.5, label=f"obserwowane {a:.2f}")
            ax.axvline(0.5, color="k", ls=":", lw=1)
            ax.axvline(nul.mean(), color="0.3", ls="--", lw=1, label=f"null mean {nul.mean():.2f}")
            ax.set_xlabel("AUC Turn vs walking with random labels")
            ax.set_title(f"{s} | {dev}", loc="left", fontsize=9)
            ax.legend(fontsize=8)
            fig.tight_layout()
            fig.savefig(os.path.join(OUT, f"null_{s}_{dev}.png"), dpi=130)
            plt.close(fig)
    T = pd.DataFrame(wiersze)
    T.to_csv(os.path.join(OUT, "wyniki.csv"), index=False, encoding="utf-8-sig", float_format="%.3f")
    p("\nHow to read: H1 is confirmed when the observed AUC lies within 2.5-97.5% of the null distribution. H3 - when cos(L, R) < 0 and the AUC "
      "of L / R computed separately is higher than the pooled AUC (pooling opposite classes destroys the characteristic). H4 - when cos(turn, walking) > 0 and walking energy > turning energy. "
      "Several hypotheses may act at once; describe in the thesis those that the data confirm.")
    p(f"Time: {time.time() - t0:.0f} s; results: {OUT}")
    open(os.path.join(OUT, "raport.txt"), "w", encoding="utf-8").write("\n".join(buf) + "\n")


if __name__ == "__main__":
    main()
