import os
import numpy as np
import pandas as pd
import gestures_csi as G

STARE = ("OBROT_W_LEWO", "OBROT_W_PRAWO")
G.OUT = os.path.join(G.TU, "wyniki_obrot"); os.makedirs(G.OUT, exist_ok=True)
G.KLASY = [k for k in G.KLASY if k not in STARE]
G.KLASY.insert(G.KLASY.index("IDZ"), "OBROT")
G.NAZWA = {**{k: v for k, v in G.NAZWA.items() if k not in STARE}, "OBROT": "obrót"}
G.SESJA_KLASY = {**G.SESJA_KLASY, "g4": ["OBROT", "IDZ"]}
_przygotuj = G.przygotuj


def przygotuj(sesja, dev):
    R = _przygotuj(sesja, dev)
    R["f"] = R["f"].copy()
    R["f"]["faza"] = R["f"]["faza"].replace({k: "OBROT" for k in STARE})
    R["y"] = R["f"].faza.values
    return R


G.przygotuj = przygotuj

if __name__ == "__main__":
    G.main()
    stary = pd.read_csv(os.path.join(G.TU, "wyniki", "wyniki_klasy.csv"))
    nowy = pd.read_csv(os.path.join(G.OUT, "wyniki_klasy.csv"))
    m = stary.merge(nowy, on=["klasa", "dzien", "urz"], suffixes=("_stary", "_nowy"))
    d = (m.auc_in_stary - m.auc_in_nowy).abs()
    print(f"\nRegression AUC vs others (common classes with wyniki\\, {len(m)} rows): max difference {d.max():.3f}, "
          f"different (> 0.001): {int((d > 0.001).sum())}")
    print(nowy[nowy.klasa == "OBROT"][["klasa", "dzien", "urz", "n", "auc_in", "p_perm", "auc_lv", "auc_sp"]].to_string(index=False))
    print(stary[stary.klasa.isin(STARE)][["klasa", "dzien", "urz", "n", "auc_in", "p_perm", "auc_lv"]].to_string(index=False))
