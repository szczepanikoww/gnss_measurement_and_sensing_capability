# Gesty – sygnał = podnośna (§4.1) z różnymi metodami nadpróbkowania 1 Hz → 25 Hz

Folder roboczy, do przeniesienia później w docelowe miejsca. Zawiera przebieg klasyfikatora „sygnał = podnośna”
(jak WiFi CSI, `methods.md` §4.1) z 13 metodami nadpróbkowania (22.11.2026, ok. 19 min). Ten sam układ dla GPSense
jest w `upsampling_gestures/`, dla DTW / euklidesowej 1-NN w `upsampling_gestures_dtw_1nn/`.

```
upsampling_gestures_subcarrier/
├── SUMMARY.md                          ten plik
├── scripts/
│   ├── pairs_upsampling.py             skrypt analizy (--metoda subcarrier)
│   └── upsampling_methods.py           13 metod nadpróbkowania, dostęp do danych w sensing/, statystyka
└── results/sensing/gestures_subcarrier_upsampling/
    ├── table_supervisor_layout.md      tabela w układzie z tabeli promotorki (13 wariantów)
    ├── accuracy_by_method_pooled.csv   trafność łączna, CI, średnia par, ogród/pokój, McNemar
    ├── pairs_by_method_all.csv         każda para (6 sesji × 4 nagrania) × odbiornik × metoda
    ├── decisions.csv                   każda decyzja (metoda × powtórzenie)
    ├── regression_vs_results.csv       kontrola: surowe 1 Hz = oryginalny kod = results/sensing/gestures_wifi_csi
    ├── report.txt, run_log.txt         raport i pełny log
    ├── run_log_interrupted.txt         log pierwszego, przerwanego przebiegu (38/48 nagrań, 21.11)
    ├── lc29h/  results.txt, accuracy_by_method.csv, pairs_by_method.csv
    └── pixel/  to samo dla Pixela
```

## Dane

Istniejące nagrania gestów z `sensing/`: 6 sesji (ogród 24.10, 14.11, 15.11; pokój 13.11, 14.11, 15.11) × 4 nagrania
(g1 machnięcie L/P, g2 ręka/kolano, g3 przysiad/wstawanie, g4 obrót/chodzenie) × LC29H i Pixel 8 Pro; 17.10
wykluczone (klasy w blokach), jak w `methods.md` §4. 960 decyzji na odbiornik (24.10: 100 powtórzeń na nagranie,
13.11: 20, pozostałe: 30). Wejście: C/N0 wszystkich sygnałów.

## Metody nadpróbkowania

Te same 13 metod co w `upsampling_gestures/SUMMARY.md` (surowe 1 Hz, liniowa, cubic spline, PCHIP, Akima, sinc (FFT)
z tabeli promotorki; ZOH, kwadratowy B-spline, naturalny spline kubiczny, makima, spline wygładzający (GCV),
Lanczos-3, polifazowy FIR jako dodatkowe). Wspólne: siatka 25 Hz na oknie +1…+6 s po sygnale, kontekst ±4 s,
próbki bez najbliższej próbki 1 Hz maskowane; sinc, Lanczos i FIR dostają luki wypełnione liniowo.

## Wyniki

Skrypt: `scripts/pairs_upsampling.py --metoda subcarrier`. Wyniki: `results/sensing/gestures_subcarrier_upsampling/`.

**Co jest liczone:** klasyfikator „sygnał = podnośna” dokładnie jak w `results/sensing/gestures_wifi_csi`
(`gestures_pairs_in_recording.podnosna`): w każdej próbce czasu rozkład zestandaryzowanych zmian C/N0 po
**wszystkich** sygnałach (kwantyle 10/25/50/75/90%, średnie |z|, udział |z| > 1,5), cechy standaryzowane, ważony
najbliższy centroid klasy. Zmieniona jest wyłącznie macierz wejściowa `z` (zmiana C/N0 w oknie +1…+6 s względem
sekund −1, 0, podzielona przez odchylenie z okresów spokoju, obcięta do ±6): każdy sygnał jest najpierw
nadpróbkowany do 25 Hz. Pary w nagraniu, podział A/B naprzemiennie (nieparzyste / parzyste powtórzenia), w obie
strony, szansa 50%, 6 sesji.

**Regresja:** wariant „surowe 1 Hz” daje decyzje identyczne z oryginalnym kodem w 48/48 nagraniach (średnia par
73,3%, jak w `results/`), więc potok jest ten sam.

**Wyniki (trafność łączna, 960 decyzji na odbiornik):**

| Sygnał = podnośna, odbiornik | surowe 1 Hz | ZOH | liniowa | kwadr. B-spline | cubic spline | PCHIP | Akima | makima | spline wygładz. | sinc (FFT) | Lanczos-3 | FIR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LC29H, trafność łączna | 67,3% | 67,8% | 67,0% | 68,2% | 68,0% | 67,4% | 67,6% | 67,8% | 65,6% | 68,2% | 68,2% | 68,4% |
| Pixel, trafność łączna | 78,3% | 78,2% | 77,7% | 78,4% | 78,3% | 78,0% | 78,1% | 77,8% | **74,4%*** | 78,1% | 78,1% | 78,1% |
| LC29H, średnia par     | 67,8% | 68,3% | 67,0% | 68,5% | 68,2% | 67,7% | 67,7% | 68,0% | 66,5% | 68,8% | 68,6% | 68,9% |
| Pixel, średnia par     | 78,8% | 78,4% | 78,2% | 78,9% | 78,8% | 78,4% | 78,3% | 78,1% | 74,9% | 78,2% | 78,6% | 78,2% |

(naturalny spline = cubic co do decyzji). 95% CI ok. ±3 pp. * = różnica vs surowe 1 Hz istotna (McNemar,
Bonferroni 24 testów).

Osobno (LC29H / Pixel):

| Miejsce | surowe 1 Hz | liniowa | cubic | sinc | FIR | spline wygładz. |
|---|---|---|---|---|---|---|
| ogród 24.10, 14.11, 15.11 | 66,7 / 77,8 | 67,0 / 76,9 | 67,7 / 77,5 | 67,3 / 77,3 | 67,5 / 77,3 | 64,2 / 74,1 |
| pokój 13–15.11            | 68,4 / 79,4 | 66,9 / 79,4 | 68,8 / 80,0 | 70,0 / 79,7 | 70,3 / 79,7 | 68,4 / 75,0 |

Bez nadpróbkowania, średnia par wg gestu (LC29H / Pixel): machnięcie L/P 53 / 70%, ręka/kolano 62 / 68%,
przysiad/wstawanie 78 / 93%, obrót/chodzenie 78 / 84%. Pary powyżej szansy po Bonferronim: 9/24 (LC29H), 15/24
(Pixel), w każdym wariancie ±1–2.

**Wnioski:**
1. **Nadpróbkowanie nie zmienia wyniku „sygnał = podnośna”.** Wszystkie metody interpolujące (przechodzące przez
   próbki) mieszczą się w −0,6…+1,1 pp od surowych 1 Hz; żadna różnica nie jest istotna (najmniejsze p = 0,22).
   Najwyżej nominalnie są FIR i sinc / Lanczos / kwadratowy B-spline na LC29H (+0,9…+1,1 pp), na Pixelu żadna metoda
   nie przekracza surowych 1 Hz o więcej niż 0,1 pp.
2. **Spline wygładzający szkodzi**, na Pixelu istotnie: 74,4% vs 78,3% (McNemar 78/40, p = 0,0006; gorszy w 16
   z 24 par), na LC29H −1,7 pp (p = 0,21). To jedyna metoda, która nie przechodzi przez próbki – wygładza skok C/N0,
   który w oknie 6 s niesie informację o geście.
3. **Prawdopodobne wyjaśnienie (niesprawdzone):** wektor cech to 7 cech rozkładu (kwantyle, średnie |z|, udział
   |z| > 1,5) w każdej próbce czasu, sklejone w czasie: 6 × 7 = 42 cechy przy 1 Hz, 126 × 7 = 882 przy 25 Hz.
   Centroid klasy to średnia tych wektorów, odległość to ważona suma kwadratów różnic. Próbki pośrednie są gładką
   kombinacją sąsiednich próbek 1 Hz, więc odległość przy 25 Hz to w przybliżeniu ta sama odległość co przy 1 Hz,
   tylko gęściej próbkowana. Interpolacja nie dodaje nowej informacji, a decyzje prawie się nie zmieniają.
4. **Ten sam wniosek co dla GPSense** (`upsampling_gestures/`) i DTW 1-NN (`upsampling_gestures_dtw_1nn/`): metoda
   nadpróbkowania zmienia wynik w granicach szumu. Różnica między podejściami wynika z klasyfikatora, nie
   z nadpróbkowania: „sygnał = podnośna” daje 67 / 78%, GPSense 53–55%.

## Uruchomienie

```
cd upsampling_gestures_subcarrier/scripts
py -3.14 pairs_upsampling.py --metoda subcarrier                  # wszystko, ok. 20 min z cache, ok. 60 min bez
py -3.14 pairs_upsampling.py --metoda subcarrier --sesje room_session_2 --metody raw cubic linear   # szybki test
```

Skrypt importuje `scripts/data_gpsense_gestures.py`, `scripts/gpsense_gestures.py`,
`scripts/gestures_pairs_in_recording.py`, `scripts/common.py` i `scripts/gestures.py` z repozytorium i podmienia
tylko macierz `z`. Dane czyta bezpośrednio z `sensing/`, cache zapisuje w `cache/gestures_upsampling/` (ignorowany
przez git). Tabele zapisuje dopiero po wszystkich nagraniach – przerwany przebieg nie zostawia wyników poza logiem.
Folder wyników można zmienić zmienną `UPS_OUT`.
