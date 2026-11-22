| GPSense, odbiornik | raw 1 Hz | zero-order hold | linear | quadratic B-spline | cubic spline | natural cubic spline | PCHIP | Akima | modified Akima | smoothing spline | sinc (FFT) | Lanczos-3 | polyphase FIR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LC29H, wzorzec k=0 | 52,6% | 53,3% | 53,9% | 54,2% | 54,0% | 54,0% | 53,5% | 53,0% | 53,6% | 53,8% | 53,8% | 53,5% | 53,8% |
| Pixel, wzorzec k=0 | 55,5% | 55,0% | 55,0% | 55,1% | 55,0% | 55,1% | 54,1% | 54,4% | 54,5% | 54,6% | 54,5% | 54,7% | 54,5% |
| LC29H, średnio 10 wzorców | 52,4% | 52,1% | 53,1% | 52,5% | 52,6% | 52,6% | 52,9% | 52,8% | 52,9% | 52,6% | 52,5% | 52,5% | 52,6% |
| Pixel, średnio 10 wzorców | 53,7% | 53,9% | 54,6% | 54,2% | 54,4% | 54,4% | 54,2% | 54,4% | 54,3% | 54,8% | 54,4% | 54,3% | 54,5% |

Trafność łączna 24 par (6 sesji: Outdoor 24.10, Indoor 13.11, Indoor 14.11, Outdoor 14.11, Indoor 15.11, Outdoor 15.11); GPSense jak w gpsense_gestures.py, zmieniony tylko krok nadpróbkowania. * = różnica vs surowe 1 Hz istotna (McNemar, Bonferroni 24 testów).
