# Results

Results of the methods described in `metody_finalne.md`, in the same layout as the data:
`results/<goal>/<method>/<device>/`.

Each device folder contains the figures of the method (PNG; a figure that shows both devices is copied to both
folders), CSV files with the numbers for this device and `results.txt` with a short summary and the sources.

| Folder | Section of metody_finalne.md |
|---|---|
| measurement_accuracy/receiver_positioning | 1.1 LC29H live RTK (ASG-EUPOS), Pixel 8 Pro chipset fix |
| measurement_accuracy/rtklib_ppk | 1.2 PPK in RTKLIB |
| measurement_accuracy/rtklib_spp | 1.2 SPP in RTKLIB |
| indoor_measurements/attenuation | 2.1 attenuation, tracked satellites |
| indoor_measurements/indoor_positioning | 2.2 positioning inside the building |
| sensing/presence | 3.1 presence detection |
| sensing/counting_mean_signals | 3.2 people counting, method 1 (mean of 3 signals) |
| sensing/counting_wifi_csi | 3.2 people counting, method 2 (WiFi CSI) |
| sensing/gestures_wifi_csi | 4.1 gestures, signal = subcarrier |
| sensing/gestures_gpsense | 4.2 gestures, GPSense (reimplementation from the paper description) |
| sensing/breathing_gpsense | 5.1 breathing, GPSense (reimplementation from the paper description) with periodicity-based signal selection |
| sensing/breathing_rate | 5.2 breathing rate without training |

Confidence intervals are 95%: block bootstrap (goal 1), Wilson (accuracies), Hanley-McNeil (AUC); for goal 3 they
treat repetitions within a session as independent (nominal intervals).
