import os, sys
import paths
_K = 'oddech_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
import breathing_new_day_v1 as O

O.OUT = os.path.join(TU, "wyniki_1511")
O.ETYKIETA = "15.11"
NOWE = {"ogrod_1511a": ("ogrod 15.11 n1", 240.0), "ogrod_1511b": ("ogrod 15.11 n2", 240.0),
        "pokoj_1511a": ("pokoj 15.11 n1", 225.0), "pokoj_1511b": ("pokoj 15.11 n2", 225.0)}
for s, (op, os_) in NOWE.items():
    O.W.SES[s] = dict(opis=op + ", dseria90 (siedzac 50 cm)", os=os_, malina="", pixel=[[]])
    O.OPIS[s] = op
WSZYSTKIE = list(O.OPIS)
PIERWSZE = {"pokoj": ["pokoj", "pokoj_1311", "pokoj_1411"], "ogrod": ["ogrod", "ogrod_1411"]}


def zestawy(test):
    ter = "pokoj" if test.startswith("pokoj") else "ogrod"
    return {f"S1 ten sam teren, wczesniejsze dni ({' + '.join(O.OPIS[s] for s in PIERWSZE[ter])})": PIERWSZE[ter],
            "S3 wszystko poza testowana": [s for s in WSZYSTKIE if s != test]}


O.TESTY.clear()
O.TESTY.update({t: zestawy(t) for t in NOWE})

if __name__ == "__main__":
    O.main()
