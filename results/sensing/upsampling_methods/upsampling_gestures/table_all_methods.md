| GPSense, receiver | raw 1 Hz | zero-order hold | linear | quadratic B-spline | cubic spline | natural cubic spline | PCHIP | Akima | modified Akima | smoothing spline | sinc (FFT) | Lanczos-3 | polyphase FIR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LC29H, template k=0 | 52.6% | 53.3% | 53.9% | 54.2% | 54.0% | 54.0% | 53.5% | 53.0% | 53.6% | 53.8% | 53.8% | 53.5% | 53.8% |
| Pixel, template k=0 | 55.5% | 55.0% | 55.0% | 55.1% | 55.0% | 55.1% | 54.1% | 54.4% | 54.5% | 54.6% | 54.5% | 54.7% | 54.5% |
| LC29H, mean over 10 templates | 52.4% | 52.1% | 53.1% | 52.5% | 52.6% | 52.6% | 52.9% | 52.8% | 52.9% | 52.6% | 52.5% | 52.5% | 52.6% |
| Pixel, mean over 10 templates | 53.7% | 53.9% | 54.6% | 54.2% | 54.4% | 54.4% | 54.2% | 54.4% | 54.3% | 54.8% | 54.4% | 54.3% | 54.5% |

Pooled accuracy of 24 pairs (6 sessions: Outdoor 24.10, Indoor 13.11, Indoor 14.11, Outdoor 14.11, Indoor 15.11, Outdoor 15.11); GPSense as in gpsense_gestures.py, only the upsampling step replaced. * = difference vs raw 1 Hz significant (McNemar, Bonferroni over 24 tests).
