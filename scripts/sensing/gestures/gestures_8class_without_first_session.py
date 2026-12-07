import os
import sys
import paths

_K = 'gesty_nowy_dzien'
TU = paths.wyniki(_K)
sys.path.insert(0, paths.CODE)
import gestures_scenarios as S

DNI = {"1311": "pokoj", "1411sw": "pokoj", "1511sw": "pokoj", "2410": "ogrod", "1411og": "ogrod", "1511og": "ogrod"}
S.WYN = os.path.join(TU, "wyniki_8klas_bez_1710")
S.TEREN.update({"1511sw": "pokoj", "1511og": "ogrod"})
S.OPIS.update({"1511sw": "pokoj 15.11", "1511og": "ogrod 15.11"})


def zestawy():
    out = {}
    for test, ter in DNI.items():
        ten_sam = [d for d, t in DNI.items() if t == ter and d != test]
        reszta = [d for d in DNI if d != test]
        out[test] = {
            "S1' ten sam teren bez 17.10 (" + " + ".join(S.OPIS[d] for d in ten_sam) + ")": ten_sam,
            "S3' wszystko poza testowanym bez 17.10 (" + " + ".join(S.OPIS[d] for d in reszta) + ")": reszta,
        }
        assert "1710" not in ten_sam + reszta and test not in ten_sam + reszta
    return out


S.TESTY.clear()
S.TESTY.update(zestawy())

if __name__ == "__main__":
    S.main()
