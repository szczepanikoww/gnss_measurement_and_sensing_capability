import os, sys
TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)
import paths
import gestures_scenarios as S

S.WYN = os.path.join(paths.wyniki("gesty_nowy_dzien"), "wyniki_1511")
S.TEREN.update({"1511sw": "pokoj", "1511og": "ogrod"})
S.OPIS.update({"1511sw": "pokoj 15.11", "1511og": "ogrod 15.11"})
S.TESTY.clear()
S.TESTY.update({
    "1511sw": {"S1 ten sam teren (pokoj 17.10 + 13.11 + 14.11)": ["1710", "1311", "1411sw"],
               "S3 wszystko poza testowana (pokoj 17.10 + 13.11 + 14.11, ogrod 24.10 + 14.11 + 15.11)":
                   ["1710", "1311", "1411sw", "2410", "1411og", "1511og"]},
    "1511og": {"S1 ten sam teren (ogrod 24.10 + 14.11)": ["2410", "1411og"],
               "S3 wszystko poza testowana (pokoj 17.10 + 13.11 + 14.11 + 15.11, ogrod 24.10 + 14.11)":
                   ["1710", "1311", "1411sw", "1511sw", "2410", "1411og"]},
})

if __name__ == "__main__":
    S.main()
