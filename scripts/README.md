# Scripts

The analysis and recording scripts used for the results in `results/`, all in this one folder. The code is the
code that produced the results; comments and docstrings were removed and the paths were changed as described
below. Nothing else was changed.

## Paths

All paths go through `paths.py`:

| Variable | Meaning | Default |
|---|---|---|
| `INZ_ROOT` | folder with the input data in the author's layout (`dane/...`, see below) | the repository folder |
| `GNSS_RESULTS` | where every script writes its output | `results/script_outputs/` |
| `GNSS_CACHE` | cache files (`*.pkl`) | `cache/` |
| `RTKLIB_DIR` / `RNX2RTKP` | RTKLIB EX 2.5.1 for `rtklib_run.sh` | - |

Output layout: `results/script_outputs/<analysis>/...` (for example `oddech_nowy_dzien/wyniki_okresowosc/`), and
`results/script_outputs/sesje/<recording>/` for the scripts that analyse one recording (`table_a.py`,
`auc_obecnosc*.py`, `breathing.py`, `breathing_rate.py`, `zebra.py`, `event_analysis.py`, `quick_b2.py`). Scripts that read
the output of another script read it from there, so run them in the order of the table at the end. The RTKLIB
configuration files come from `measurement_accuracy/config/` and `indoor_measurements/config/`.
`results/script_outputs/` and `cache/` are not tracked by git.

The recording scripts (`rtk_watch.py`, `pilot.py`) run on the Raspberry Pi and write the recordings to `~/sesje`;
`gga_from_raw.py` writes `gga.csv` next to `raw.bin` (input data, not a result).

## Input data layout

Except for `reference_cross_day.py`, which reads this repository, the scripts read the data in the author's
layout under `INZ_ROOT`:

| This repository | Author's layout under `INZ_ROOT` |
|---|---|
| `sensing/room_session_1/` (17.10) | `dane/1710/malina/<YYYYMMDD_HHMMSS_sw-...>/`, Pixel logs in `dane/1710/<recording>/` |
| `sensing/outdoor_session_1/` (24.10) | `dane/2410/malina/<..._og-...>/`, `dane/2410/<recording>/` |
| `sensing/room_session_breathing_only/` (01.11) | `dane/0111/` |
| `sensing/room_session_2/` (13.11) | `dane/1311/` |
| `sensing/room_session_3/`, `outdoor_session_2/` (14.11) | `dane/1411/` (`sw-*` = room, `og-*` = garden) |
| `sensing/room_session_4/`, `outdoor_session_3/` (15.11) | `dane/1511/` (`sw-*` = room, `og-*` = garden) |
| `measurement_accuracy/`, `indoor_measurements/` | `dane/malina_0211/sesje/<YYYYMMDD_HHMMSS_name>/`, ASG-EUPOS files in `dane/malina_0211/order_*/` |
| local copies of the breathing / gesture data | `skrypty/<analysis>/dane/` |

Inside a recording folder the scripts expect the files as recorded: `raw.bin`, `raw_f3_251.obs` / `.nav`,
`zdarzenia.csv`, `fazy.csv`, `protokol.txt`, and the Pixel `gnss_log_*.txt`.

## Naming

All scripts have English names (they used to be Polish). The two shared helper modules that existed in two
versions are `common.py` (formerly `wspolne.py`, 17.10 / 24.10 analyses) and `commonv2.py` (formerly
`wspolne_0811.py`, the 08.11 supplements); in the same way `msm7v2.py` was `msm7_0811.py`, and
`breathing_new_day_v1.py` / `breathing_new_day_v2.py` were `oddech_1411.py` / `oddech_1511.py`. Dates were removed
from the other names. Output folder names under `results/script_outputs/` were left unchanged.

## Script reference

### Infrastructure

| Script | What it does |
|---|---|
| `paths.py` | Resolves input, output and cache folders (`INZ_ROOT`, `GNSS_RESULTS`, `GNSS_CACHE`); maps each started script to its shared output key. |
| `common.py` | Shared loader for the 17.10 / 24.10 analyses: session table, LC29H (`raw.bin`) and Pixel log readers, C/N0 matrices, cache. |
| `commonv2.py` | Newer version of the loader (08.11 supplements, 13.11-15.11 days): adds carrier phase and more sessions. |
| `msm7.py`, `msm7v2.py` | RTCM3 MSM7 decoder for `raw.bin` (pseudorange, carrier phase, C/N0 per satellite and band); `v2` is the later copy used with `commonv2.py`. |
| `reference_cross_day.py` | Compares the receiver position between the two Krakow days against the ground-truth point. |

### Recording (Raspberry Pi)

| Script | What it does |
|---|---|
| `rtk_watch.py` | Records the LC29H stream and logs RTK status (fix / float / SPP) during a positioning session. |
| `pilot.py` | Protocol runner for the sensing recordings: prompts stages (gestures, breathing, counting), writes `zdarzenia.csv`, `fazy.csv`, `protokol.txt`. |
| `gga_from_raw.py` | Extracts GGA sentences from `raw.bin` into `gga.csv` (position quality, satellites, HDOP). |

### Positioning accuracy and indoor measurements

| Script | What it does |
|---|---|
| `stat_robust.py` | Robust horizontal / vertical error statistics (H50, H68, H95, share below 10 cm / 1 m / 5 m) of `.pos` files against a reference point. |
| `rtklib_run.sh` | Runs RTKLIB `rnx2rtkp` (PPK and SPP variants) on the 03.10 session. |
| `spp_goal2.sh` | Runs RTKLIB SPP on the indoor-measurement windows with several elevation masks and SNR weighting. |
| `spp_goal2_table.py` | Summarises the SPP results of `spp_goal2.sh` into tables. |
| `fw_goal2.py` | Indoor-positioning statistics for the goal-2 windows (reference, closed / open window, basement, ...). |
| `attenuation_goal2.py` | C/N0 attenuation indoors versus the open-sky reference per system and band. |
| `lost_satellites.py` | Counts satellites tracked outdoors but lost indoors (elevation cut, tracking share). |
| `figures_goal2.py` | Thesis figures of goal 2: C/N0 attenuation inside the building per signal, elevation band, sky plot and time. |

### Presence and counting

| Script | What it does |
|---|---|
| `event_analysis.py` | Per-recording event analysis: reads LC29H and Pixel data, cuts event windows and computes C/N0 responses. |
| `table_a.py` | Presence-detection tables (variants A/B/C of satellite selection, false-alarm control, per-distance / per-time results). |
| `auc_presence.py` | AUC (ROC) of presence detection with Hanley-McNeil intervals. |
| `ci_sensing.py` | Confidence intervals for the sensing results. |
| `zebra.py` | Event-timeline ("zebra") plots of a recording. |
| `people_b.py` | People counting (0-3) from mean C/N0 signals, session B. |
| `quick_b2.py` | Fast re-run of the counting analysis for the 24.10 `b2` recording. |
| `counting_csi.py` | People counting where each satellite is treated as a Wi-Fi-CSI-like subcarrier (linear amplitude), with permutation tests. |
| `data_counting.py` | Data loader for `counting_csi.py`. |

### Gestures

| Script | What it does |
|---|---|
| `gestures.py`, `gestures8.py` | Gesture classification core (pairs of classes, 8 classes) used by the GPSense gesture analyses. |
| `data_gpsense_gestures.py` | Data loader for the GPSense gesture analyses (sessions g1-g4, L1 / L5 wavelengths). |
| `gpsense_gestures.py` | GPSense gesture detection on the 17.10 / 24.10 recordings. |
| `phase_finesat.py` | LC29H carrier phase processed with the FineSat method for gestures. |
| `gestures_interpolation.py` | Gesture analysis with interpolated signals; writes the per-pair tables and figures. |
| `data_gestures.py`, `gestures_csi.py` | Loader and per-class analysis with satellite = subcarrier (Wi-Fi CSI style). |
| `gestures_csi_rotation.py` | Same as `gestures_csi.py` with the two turn classes merged into one `OBROT`. |
| `auc_rotation.py` | AUC with permutation null for the turn gestures. |
| `gestures_new_day.py` | Gestures on a new recording day with the old days as training data. |
| `gestures_new_day_3methods.py` | The same with three detection methods compared. |
| `gestures_scenarios.py` | Train/test scenarios across days (room / garden) for the 13.11 and 14.11 data. |
| `gestures_8class_without_first_session.py` | 8-class classification without the first (17.10) session, adding the 15.11 days. |
| `gestures_pairs_in_recording.py` | Pair-wise gesture classification inside a single recording. |
| `confusion_matrices_percent.py` | Row-normalised confusion matrices (percent) for the gesture results. |
| `plots_gg.py` | Accuracy plot: original DTW-8 vs GPSense 1:1 vs BEST for the gestures g1-g4 (called by `gpsense_gestures.py`). |
| `plots_a9.py` | Plots for the interpolation analysis: accuracy 1 Hz vs 25 Hz and an example squat (called by `gestures_interpolation.py`). |

### Breathing

| Script | What it does |
|---|---|
| `breathing.py` | Breathing-rate analysis of one recording (C/N0 and carrier phase, band 0.1-0.5 Hz, spectral estimation). |
| `breathing_rate.py` | Breathing-rate estimator with whitened spectrum and cycle counting. |
| `breathing_csi.py`, `data_breathing.py` | Breathing with satellite = subcarrier approach, and its data loader. |
| `gpsense_core.py` | GPSense core for breathing (25 Hz, phase + C/N0 per satellite, GPS and BDS). |
| `gpsense_breathing.py` | GPSense breathing analysis (1:1 amplitude peaks). |
| `breathing_new_day_3methods.py` | Three breathing-rate methods compared on a new day (windowed, with margin). |
| `breathing_new_day_v1.py`, `breathing_new_day_v2.py` | Run the three-method analysis on the 14.11 data (v1) and add the 15.11 sessions (v2). |
| `breathing_rhythm_error.py` | Error of the estimated rate against the metronome rhythm (7.5 and 6 per minute). |
| `breathing_rate_per_satellite.py` | Breathing rate per satellite within a tolerance of +-1 per minute (15.11 sessions). |
| `gpsense_breathing_spectrum.py` | Spectra of the GPSense signal compared with `breathing_rate.py` (15.11). |
| `breathing_periodicity.py` | Periodicity of breathing in windows (whole stage and shorter windows) with several methods. |
| `breathing_periodicity_stage_control.py` | Control for `breathing_periodicity.py` using the stage windows. |
| `same_satellite.py` | Checks whether the same satellite is selected by different methods (sky-region thresholds). |

### Thesis figures and diagnosis b1

Status: the figure scripts (`external_style.py`, `figures_*.py`, `all_figures_v2.py`, `all_figures_v3.py`) import
`thesis_style.py` and the fonts in `fonts/`, which are not in this folder at the moment, so these scripts do not run
until the style module is added back. `lost_satellites.py` imports `figures_goal2.py` and is affected too. The
diagnosis b2 / b3 / b5 scripts and `figures_diagnosis.py` were removed (they need the `cache_b2` pickles built from
local data that is not included); `all_figures_v3.py` no longer has the `diagnosis` step.

| Script | What it does |
|---|---|
| `external_style.py` | The English restyling of figures produced by analysis scripts. |
| `figures_thesis.py` | Thesis figures of goals 1-3 and the sensing chapters, drawn from the results of the analysis scripts. |
| `figures_goal2.py` | Goal 2: C/N0 attenuation inside the building per signal, elevation band, sky plot and time. |
| `figures_scatter.py` | Scatter plots of the receiver position (Krakow sessions, open sky). |
| `figures_signals.py` | Figures that show the signals themselves (C/N0 images, spectra, sky plots). |
| `figures_setup.py` | Schematic figures of the measurement setups, gesture pictograms and the breathing / presence / counting layouts. |
| `all_figures_v2.py`, `all_figures_v3.py` | Build all thesis figures in one run: `v2` is the base (goal 1, goal 2, gestures, breathing), `v3` adds the later figures and confidence intervals. |
| `auc_presence_figures.py` | Figures that explain why the presence AUC at 1.5 m is below 0.5. |
| `breathing_rate_phase.py` | Breathing rate from the carrier phase (v1.1): whitened spectrum, windows of 90 s, H threshold from the control. |
| `gestures_new_day_v2.py` | Runs the scenarios of `gestures_scenarios.py` for the sessions of the later day. |
| `b1_data.py`, `b1_report.py`, `b1_figure.py` | Diagnosis b1: clock and C/N0 resolution checks (GSV vs MSM7, Raspberry clock, gesture-window energy). |

## Notes

- Python 3.13 or 3.14 (`py.exe -3.14 <script>.py`) with numpy, pandas 3.0, scipy and matplotlib; pyserial on the
  Raspberry Pi. `--help` lists the options of a script.
- Four modules had the same name in different analyses and were renamed: `data_gestures.py`, `data_breathing.py`,
  `data_counting.py` (all three were `dane.py`) and `msm7v2.py` (the older `msm7.py`).
- Modules that were used by two analyses (`gpsense_gestures.py`, `data_gpsense_gestures.py`, `gestures_interpolation.py`,
  `plots_gg.py`, `msm7.py`, `phase_finesat.py`, `gestures.py`, `gestures8.py`, `common.py`, `commonv2.py`) take
  their data and output folder from the script that was started (`paths.klucz_wspolny`).
- `attenuation_goal2.py`, `fw_goal2.py`, `spp_goal2_table.py` and `quick_b2.py` run when they are started or imported
  (no `main()`); `stat_robust.py` takes the reference point and the `.pos` files as arguments.

## Which script produced which result

| `results/...` | Scripts |
|---|---|
| `measurement_accuracy/receiver_positioning` | `rtk_watch.py` (recording), `stat_robust.py` (both Krakow days), `all_figures_v3.py` steps `goal1`, `goal1_cdf`, `ci`, `reference_cross_day.py` |
| `measurement_accuracy/rtklib_ppk`, `rtklib_spp` | `rtklib_run.sh` (03.10), `stat_robust.py`, `all_figures_v3.py` |
| `indoor_measurements/attenuation` | `attenuation_goal2.py`, `lost_satellites.py`, `all_figures_v3.py` steps `goal2`, `goal2_sats` |
| `indoor_measurements/indoor_positioning` | `spp_goal2.sh`, then `spp_goal2_table.py`, then `fw_goal2.py`; `gga_from_raw.py` (`gga.csv` of the inner room and basement) |
| `sensing/presence` | `table_a.py`, `auc_presence.py`, `auc_presence_figures.py`, `ci_sensing.py` |
| `sensing/counting_mean_signals` | `people_b.py`, `quick_b2.py` |
| `sensing/counting_wifi_csi` | `counting_csi.py`, `ci_sensing.py` |
| `sensing/gestures_wifi_csi` | `gestures_pairs_in_recording.py`, `gestures_8class_without_first_session.py` (uses `gestures_scenarios.py`, `gestures_new_day_3methods.py`), `confusion_matrices_percent.py`; `gestures_csi.py`, `gestures_csi_rotation.py`, `auc_rotation.py` |
| `sensing/gestures_gpsense` | `gpsense_gestures.py`, the scripts above for pairs / 8 classes |
| `sensing/breathing_gpsense` | `breathing_periodicity.py`, then `breathing_periodicity_stage_control.py`; `gpsense_breathing_spectrum.py` |
| `sensing/breathing_rate` | `breathing_rate.py`, `breathing_rate_per_satellite.py`, `breathing_new_day_v1.py`, `breathing_new_day_v2.py`, `same_satellite.py`; `figures_signals.py` (`sb_spectrum_*`) |
| `sensing/*/zdarzenia.csv`, `fazy.csv` | `pilot.py` |

The numbers of `counting_mean_signals` and a few numbers drawn in `figures_thesis.py` were typed in from earlier
runs of the scripts listed above.
