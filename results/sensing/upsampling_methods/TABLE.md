# Gestures: accuracy by classifier and by upsampling method (1 Hz -> 25 Hz)

| Upsampling | GPSense, LC29H | GPSense, Pixel | signal = subcarrier, LC29H | signal = subcarrier, Pixel |
|---|---|---|---|---|
| raw 1 Hz | 52.6% | 55.5% | 67.3% | 78.3% |
| zero-order hold | 53.3% | 55.0% | 67.8% | 78.2% |
| linear | 53.9% | 55.0% | 67.0% | 77.7% |
| quadratic B-spline | 54.2% | 55.1% | 68.2% | 78.4% |
| cubic spline | 54.0% | 55.0% | 68.0% | 78.3% |
| natural cubic spline | 54.0% | 55.1% | 68.0% | 78.3% |
| PCHIP | 53.5% | 54.1% | 67.4% | 78.0% |
| Akima | 53.0% | 54.4% | 67.6% | 78.1% |
| modified Akima | 53.6% | 54.5% | 67.8% | 77.8% |
| smoothing spline | 53.8% | 54.6% | 65.6% | 74.4%* |
| sinc (FFT) | 53.8% | 54.5% | 68.2% | 78.1% |
| Lanczos-3 | 53.5% | 54.7% | 68.2% | 78.1% |
| polyphase FIR | 53.8% | 54.5% | 68.4% | 78.1% |

Pooled accuracy of the 24 pairs within a recording (6 sessions x 4 recordings, 960 decisions per receiver; GPSense: template k = 0). * = difference vs raw 1 Hz significant (McNemar, Bonferroni). Details (CI, mean of pairs, outdoor / indoor) in accuracy_by_method_pooled.csv in each folder.
