# Results

Results of the methods described in `methods.md`, organised as `results/<goal>/<method>/<device>/`. The scripts that
produced each folder are listed at the end of `scripts/README.md`.

```
results/
├── measurement_accuracy/
│   ├── receiver_positioning/   LC29H live RTK, Pixel chipset fix
│   │   └── accuracy_table/     accuracy table of the thesis: both receivers, all four sessions
│   ├── rtklib_ppk/             PPK in RTKLIB: README.md, ppk_stats.csv (superseded/: earlier runs)
│   └── rtklib_spp/             SPP in RTKLIB
├── indoor_measurements/
│   ├── attenuation/            C/N0 drop indoors, lost and tracked satellites
│   └── indoor_positioning/     SPP and receiver position indoors
└── sensing/
    ├── presence/
    ├── counting_mean_signals/
    ├── counting_wifi_csi/
    ├── gestures_wifi_csi/      every signal treated like a WiFi CSI subcarrier
    ├── gestures_gpsense/       reconstructed GPSense (from the description in Dong et al., MobiCom 2024)
    ├── breathing_gpsense/
    ├── breathing_rate/
    ├── additional_analyses/    statistics over all test days, controls, ablation (README.md)
    └── upsampling_methods/     gestures with 13 upsampling methods 1 Hz -> 25 Hz (README.md)
```

| Folder | Section of `methods.md` |
|---|---|
| `measurement_accuracy/receiver_positioning` | 1.1 LC29H live RTK (ASG-EUPOS), Pixel 8 Pro chipset fix |
| `measurement_accuracy/rtklib_ppk` | 1.2 PPK in RTKLIB |
| `measurement_accuracy/rtklib_spp` | 1.2 SPP in RTKLIB |
| `indoor_measurements/attenuation` | 2.1 attenuation, lost and tracked satellites |
| `indoor_measurements/indoor_positioning` | 2.2 positioning inside the building |
| `sensing/presence` | 3.1 presence detection |
| `sensing/counting_mean_signals` | 3.2 people counting, method 1 (mean of 3 signals) |
| `sensing/counting_wifi_csi` | 3.2 people counting, method 2 (signals as WiFi CSI subcarriers) |
| `sensing/gestures_wifi_csi` | 4.1 gestures, signal = subcarrier |
| `sensing/gestures_gpsense` | 4.2 gestures, reconstructed GPSense |
| `sensing/breathing_gpsense` | 5.1 breathing, reconstructed GPSense with periodicity-based signal selection |
| `sensing/breathing_rate` | 5.2 breathing rate without training |
| `sensing/additional_analyses` | 3-5: statistics over all test days, time leak, gesture window, GPSense ablation, geometric groups |
| `sensing/upsampling_methods` | 4.1 and 4.2: sensitivity to the upsampling method |

Each device folder (`lc29h/`, `pixel/`) contains:

- `results.txt` with the main numbers, the list of files and where they come from. Start with this file.
- PNG figures. A figure that shows both devices is copied into both folders.
- CSV files with the numbers for that device.

Notes:

- In `measurement_accuracy/receiver_positioning/` the per-device folders use 60 s bootstrap blocks. The table in
  `accuracy_table/` uses 900 s blocks and the Pixel fix trimmed to the session window; it is the one used in the
  thesis.
- In `measurement_accuracy/rtklib_ppk/` the current results are `README.md` and `ppk_stats.csv`. The folder
  `superseded/` keeps the earlier runs for the record (see that README).
- Some older figures still have Polish labels (the breathing spectra from 15.11 and the people-counting figure);
  this is noted in their `results.txt`.

Confidence intervals are 95%: moving-block bootstrap for goal 1, Wilson for accuracies and hit rates,
Hanley-McNeil for AUC. For goal 3 they treat the repetitions within one session as independent, so they are
nominal; where days are the units (`additional_analyses/`), a t-interval over days is given as well.
