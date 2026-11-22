# Gesty – GPSense (§4.2) z różnymi metodami nadpróbkowania 1 Hz → 25 Hz

Folder roboczy, do przeniesienia później w docelowe miejsca. Zawiera tylko przebieg GPSense (80 min, 21.11.2026).
Wcześniejsze przebiegi (klasyfikator DTW / euklidesowa 1-NN na 8 wybranych sygnałach, wariant 13–15.11 ogród/pokój,
kontrole) są w `upsampling_gestures_dtw_1nn/`.

```
upsampling_gestures/
├── SUMMARY.md                          ten plik
├── scripts/
│   ├── gpsense_upsampling.py           skrypt analizy
│   └── upsampling_methods.py           13 metod nadpróbkowania, dostęp do danych w sensing/, statystyka
└── results/sensing/gestures_gpsense_upsampling/
    ├── table_supervisor_layout.md      tabela w układzie z tabeli promotorki (13 wariantów)
    ├── accuracy_by_method_pooled.csv   trafność łączna, CI, średnia par, średnia po 10 wzorcach, ogród/pokój, McNemar
    ├── pairs_by_method_all.csv         każda para (6 sesji × 4 nagrania) × odbiornik × metoda
    ├── decisions.csv                   każda decyzja (metoda × wzorzec × powtórzenie)
    ├── regression_vs_results.csv       kontrola: cubic spline = oryginalny GPSense = results/sensing/gestures_gpsense
    ├── report.txt, run_log.txt         raport i pełny log
    ├── lc29h/  results.txt, accuracy_by_method.csv, pairs_by_method.csv
    └── pixel/  to samo dla Pixela
```

## Dane

Istniejące nagrania gestów z `sensing/`: 6 sesji (ogród 24.10, 14.11, 15.11; pokój 13.11, 14.11, 15.11) × 4 nagrania
(g1 machnięcie L/P, g2 ręka/kolano, g3 przysiad/wstawanie, g4 obrót/chodzenie) × LC29H i Pixel 8 Pro; 17.10
wykluczone (klasy w blokach), jak w `methods.md` §4. 960 decyzji na odbiornik (24.10: 100 powtórzeń na nagranie,
13.11: 20, pozostałe: 30). LC29H: C/N0 z `raw.bin` (GSV) i faza nośnej (MSM7 + FineSat); Pixel: C/N0 i ADR
z GnssLoggera.

## Metody nadpróbkowania

| Metoda | Opis | Źródło |
|---|---|---|
| surowe 1 Hz | 6 próbek na sygnał, bez nadpróbkowania | tabela promotorki |
| liniowa | odcinkami liniowa | tabela promotorki |
| cubic spline | spline kubiczny C2, końce not-a-knot | tabela promotorki |
| PCHIP | monotoniczny kubiczny Hermite (Fritsch–Carlson), bez przestrzeliwań | tabela promotorki |
| Akima | lokalny spline Akimy (1970) | tabela promotorki |
| sinc (FFT) | interpolacja pasmowo ograniczona (Whittaker–Shannon) przez dopełnienie FFT, z usunięciem trendu liniowego | tabela promotorki |
| zero-order hold | powtarzanie próbki (schodki) – kontrola: 25 Hz bez nowej informacji | nowa |
| kwadratowy B-spline | spline interpolacyjny stopnia 2 | nowa |
| naturalny spline kubiczny | jak cubic, ale zerowa 2. pochodna na końcach | nowa |
| modified Akima (makima) | Akima z wagami tłumiącymi przestrzeliwanie na płaskich odcinkach | nowa |
| spline wygładzający | kubiczny spline wygładzający, kara dobrana przez GCV (nie przechodzi przez próbki) | nowa |
| Lanczos-3 | okienkowany sinc, a = 3 (standard w przetwarzaniu obrazu) | nowa |
| polifazowy FIR | `scipy.signal.resample_poly`, filtr FIR z oknem Kaisera (β = 5) | nowa |

Wspólne dla wszystkich: siatka 25 Hz na oknie +1…+6 s po sygnale (126 próbek), kontekst ±4 s wokół okna, próbka
25 Hz, której najbliższa próbka 1 Hz nie istnieje, jest maskowana; sinc, Lanczos i FIR dostają luki wypełnione
liniowo (potem maskowane).

## Wyniki

Skrypt: `scripts/gpsense_upsampling.py`. Wyniki: `results/sensing/gestures_gpsense_upsampling/`
(`table_supervisor_layout.md`, `accuracy_by_method_pooled.csv`, `pairs_by_method_all.csv`, `decisions.csv`,
`regression_vs_results.csv`, `report.txt`, `lc29h/`, `pixel/`).

**Co jest liczone:** GPSense dokładnie jak w `gpsense_gestures.py` – amplituda + faza nośnej (sygnał zespolony),
tylko GPS + BDS, połowa nieba po stronie osoby i górna/dolna część wybrane po wariancji, w każdym sektorze
(30° azymutu × 20° elewacji) sygnał o największej zmienności, DTW do **jednego wzorca na klasę**, ważona suma
odległości. Zmieniony jest wyłącznie krok 1 Hz → 25 Hz (w oryginale spline not-a-knot), 13 wariantów z tabeli powyżej;
część rzeczywista i urojona interpolowane osobno. Pary w nagraniu, podział A/B naprzemiennie, szansa 50%, 6 sesji.
Wynik główny = wzorzec k = 0 (tak jak w `results/sensing/gestures_gpsense`), dodatkowo średnia po 10 wyborach wzorca.

**Regresja:** wariant „cubic spline” daje decyzje identyczne z oryginalnym GPSense w 48/48 nagraniach
(średnia par 55,8%, jak w `results/`), więc potok jest ten sam.

**Wyniki (trafność łączna, 960 decyzji na odbiornik):**

| GPSense, odbiornik | surowe 1 Hz | liniowa | cubic spline | PCHIP | Akima | sinc (FFT) | ZOH | kwadr. B-spline | makima | spline wygładz. | Lanczos-3 | FIR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LC29H, wzorzec k=0     | 52,6% | 53,9% | 54,0% | 53,5% | 53,0% | 53,8% | 53,3% | 54,2% | 53,6% | 53,8% | 53,5% | 53,8% |
| Pixel, wzorzec k=0     | 55,5% | 55,0% | 55,0% | 54,1% | 54,4% | 54,5% | 55,0% | 55,1% | 54,5% | 54,6% | 54,7% | 54,5% |
| LC29H, średnio 10 wzorców | 52,4% | 53,1% | 52,6% | 52,9% | 52,8% | 52,5% | 52,1% | 52,5% | 52,9% | 52,6% | 52,5% | 52,6% |
| Pixel, średnio 10 wzorców | 53,7% | 54,6% | 54,4% | 54,2% | 54,4% | 54,4% | 53,9% | 54,2% | 54,3% | 54,8% | 54,3% | 54,5% |

(naturalny spline = cubic ± 0,1 pp). 95% CI ok. ±3 pp.

Osobno (wzorzec k=0, LC29H / Pixel):

| Miejsce | surowe 1 Hz | liniowa | cubic | PCHIP | Akima | sinc | spline wygładz. |
|---|---|---|---|---|---|---|---|
| ogród 14.11 + 15.11 (240) | 52,9 / 56,7 | 54,6 / 57,9 | 53,8 / 56,7 | 53,3 / 57,5 | 52,5 / 57,5 | 53,8 / 55,0 | 57,1 / 57,1 |
| pokój 13–15.11 (320)      | 56,2 / 60,3 | 57,8 / 58,1 | 57,5 / 58,1 | 57,5 / 56,9 | 57,2 / 57,5 | 56,9 / 57,5 | 57,2 / 58,1 |
| ogród 24.10 (400)         | 49,5 / 51,0 | 50,2 / 50,7 | 51,2 / 51,5 | 50,5 / 49,8 | 50,0 / 50,0 | 51,2 / 51,7 | 49,0 / 50,2 |

**Wnioski:**
1. **GPSense zostaje na poziomie szansy niezależnie od metody nadpróbkowania:** 52–56% przy każdej z 13 metod,
   także bez nadpróbkowania. Żadna różnica względem 1 Hz nie jest istotna (najmniejsze p = 0,10); w każdym
   wariancie powyżej szansy po Bonferronim jest 1 z 24 par (przysiad/wstawanie w pokoju: 15.11 na LC29H, 14.11 na Pixelu).
2. **Rozrzut między metodami (±1–2 pp) jest mniejszy niż rozrzut od samego wyboru wzorca.** Średnia po 10 wzorcach
   jest o 0–2 pp niższa niż wzorzec k = 0 i wyrównuje metody do 52–55%.
3. **Kierunek jak w analizie DTW 1-NN:** na LC29H interpolacja daje nominalnie +0,4…+1,6 pp, na Pixelu −1,4…−0,4 pp
   (k = 0) – w obu przypadkach w szumie.
4. **Ogród 24.10 (100 powtórzeń na nagranie) jest dokładnie na szansie (49–52%)** we wszystkich wariantach; trochę
   lepiej jest w pokoju (56–60%), ale też bez istotności.
5. **Dlaczego nadpróbkowanie nie pomaga GPSense:** błąd jest wcześniej – w każdym sektorze wybierany jest sygnał
   o największej zmienności, czyli przy 1 Hz i krokach 1 dB najczęściej najbardziej zaszumiony (`methods.md` §4.2).
   Jakkolwiek ten sygnał się zagęści, DTW porównuje szum z szumem. Dla porównania ten sam DTW na 8 sygnałach
   wybranych po reakcji na gest (`upsampling_gestures_dtw_1nn/`) daje 75–83%.
6. **Wynik GPSense z artykułu (92,75% dla 1 Hz → 25 Hz na Pixelu 4) nie wynika z metody interpolacji** – żadna
   z 13 metod nie zbliża naszej reimplementacji do tego poziomu.

## Uruchomienie

```
cd upsampling_gestures/scripts
py -3.14 gpsense_upsampling.py                                   # wszystko, ok. 80 min
py -3.14 gpsense_upsampling.py --sesje room_session_2 --metody raw cubic linear --k 2   # szybki test
```

Skrypt importuje `scripts/data_gpsense_gestures.py`, `scripts/gpsense_gestures.py`, `scripts/common.py`
i `scripts/gestures.py` z repozytorium i podmienia w GPSense tylko funkcję nadpróbkowania (`_spline_c`). Dane czyta
bezpośrednio z `sensing/`, cache zapisuje w `cache/gestures_upsampling/` (ignorowany przez git). Folder wyników można
zmienić zmienną `UPS_OUT`.
