# Scripts

Recording and analysis code behind the results in `results/`. The scripts are grouped by the goal they serve, in
the same order as the top-level folders of the repository:

```
scripts/
├── run.py                   launcher: runs any script below with all subfolders on the import path
├── common/                  paths, data loaders and the RTCM3 MSM7 decoder shared by all analyses
├── recording/               runs on the Raspberry Pi during the sessions
├── measurement_accuracy/    goal 1: RTKLIB runs and accuracy statistics outdoors
├── indoor_measurements/     goal 2: attenuation and positioning inside the building
├── sensing/                 goal 3: confidence intervals and summary statistics
│   ├── presence/
│   ├── counting/
│   ├── gestures/
│   │   └── upsampling/
│   └── breathing/
├── figures/                 thesis figures assembled from the analysis results
└── diagnostics/             data-quality checks (receiver clock, C/N0 resolution)
```

## Running a script

The modules import each other by name across folders, so run them through the launcher:

```
python scripts/run.py <script> [arguments]       # e.g. python scripts/run.py reference_cross_day
python scripts/run.py <script> --help             # options of a script, where it has any
```

`<script>` is a file name with or without `.py`; the launcher finds it in any subfolder, puts every subfolder on
`sys.path` and runs it as `__main__`. The shell scripts (`.sh`, `.ps1`) are run directly.

Requirements: Python 3.13 or newer with numpy, pandas, scipy and matplotlib (pyserial on the Raspberry Pi);
RTKLIB EX 2.5.1 (`rnx2rtkp`) for the RTKLIB runs.

## Paths and input data

All paths go through `common/paths.py`:

| Variable | Meaning | Default |
|---|---|---|
| `INZ_ROOT` | folder with the raw input data in the author's working layout (see below) | the repository folder |
| `GNSS_RESULTS` | where the analysis scripts write their output | `results/script_outputs/` |
| `GNSS_CACHE` | cache files (`*.pkl`) | `cache/` |
| `GG_DANE` | gesture recordings of all days, for the scripts that compare days | - |
| `GOAL1_FIGURES` | folder of the goal-1 figure code (`figures_goal1_v4/v5.py`), needed by `ppk_stats.py` | - |

`results/script_outputs/` and `cache/` are not tracked by git. Inside them the scripts keep the folder names of the
author's working layout (for example `gesty_nowy_dzien/`, `oddech_nowy_dzien/`, `sesje/<recording>/`); the curated
results in `results/<goal>/<method>/<device>/` were copied from there. Scripts that read the output of another
script read it from `results/script_outputs/`, so run them in the order of the last table below.

Most analysis scripts read the raw recordings in the author's working layout under `INZ_ROOT`. The recordings are
the same as in this repository, only arranged differently:

| This repository | Author's layout under `INZ_ROOT` |
|---|---|
| `sensing/room_session_1/` (17.10) | `dane/1710/malina/<YYYYMMDD_HHMMSS_sw-...>/`, Pixel logs in `dane/1710/<recording>/` |
| `sensing/outdoor_session_1/` (24.10) | `dane/2410/malina/<..._og-...>/`, `dane/2410/<recording>/` |
| `sensing/room_session_breathing_only/` (01.11) | `dane/0111/` |
| `sensing/room_session_2/` (13.11) | `dane/1311/` |
| `sensing/room_session_3/`, `outdoor_session_2/` (14.11) | `dane/1411/` (`sw-*` = room, `og-*` = garden) |
| `sensing/room_session_4/`, `outdoor_session_3/` (15.11) | `dane/1511/` (`sw-*` = room, `og-*` = garden) |
| `measurement_accuracy/`, `indoor_measurements/` | `dane/malina_0211/sesje/<YYYYMMDD_HHMMSS_name>/`, ASG-EUPOS files in `dane/malina_0211/order_*/` |

Inside a recording folder the scripts expect the files as recorded: `raw.bin`, `raw_f3_251.obs` / `.nav`,
`zdarzenia.csv`, `fazy.csv`, `protokol.txt` and the Pixel `gnss_log_*.txt`. The following scripts read this
repository directly and need no `INZ_ROOT`: `reference_cross_day.py`, `aggregate_sensing_results.py`, the
upsampling scripts and `figure_inner_room_lost.py`.

Function and variable names inside the code, and the class labels in some outputs, are in Polish (for example
`MACHNIJ_LEWA` = wave with the left arm); the stage names are explained in the top-level `README.md`.

## Script reference

### `common/`

| Script | What it does |
|---|---|
| `paths.py` | Resolves input, output and cache folders (`INZ_ROOT`, `GNSS_RESULTS`, `GNSS_CACHE`), finds scripts in the subfolders and maps each started script to its output folder. |
| `common.py` | Loader for the 17.10 / 24.10 analyses: session table, LC29H (`raw.bin`) and Pixel log readers, C/N0 matrices, cache. |
| `commonv2.py` | Extended loader for the later days (13.11-15.11): adds carrier phase and the newer sessions. |
| `msm7.py`, `msm7v2.py` | RTCM3 MSM7 decoder for `raw.bin` (pseudorange, carrier phase, C/N0 per satellite and band); `msm7v2.py` is the copy used with `commonv2.py`. |

### `recording/` (Raspberry Pi)

| Script | What it does |
|---|---|
| `rtk_watch.py` | NTRIP client for the LC29H: passes the ASG-EUPOS corrections to the module over the serial port, sends a GGA sentence to the caster every 10 s, records the whole output stream to `raw.bin` and logs the RTK status. |
| `pilot.py` | Protocol runner for the sensing recordings: cues the stages (sound + screen) and writes `zdarzenia.csv`, `fazy.csv`, `protokol.txt`. |
| `gga_from_raw.py` | Extracts the GGA sentences from `raw.bin` into `gga.csv` (position quality, satellites, HDOP). |

The recording scripts write to `~/sesje` on the Raspberry Pi.

### `measurement_accuracy/` (goal 1)

| Script | What it does |
|---|---|
| `stat_robust.py` | Robust horizontal / vertical error statistics (H50, H68, H95, share below 10 cm / 1 m / 5 m) of `.pos` files against a reference point. |
| `reference_cross_day.py` | Krakow reference check: LC29H Fix epochs of each day against the ground truth and against the median of the other day. |
| `ppk_rtklib.ps1` | PPK of both receivers in RTKLIB for 03.10, 05.10 and 06.10, with the signal-code selection that matches each ASG-EUPOS base file (PowerShell: `-In <unpacked inputs> -Day 0310 [-Rnx rnx2rtkp.exe]`). |
| `ppk_stats.py` | Statistics of the PPK runs with block-bootstrap intervals -> `results/measurement_accuracy/rtklib_ppk/ppk_stats.csv`. |
| `rtklib_run.sh` | RTKLIB runs of 03.10: SPP of the Pixel with C/N0 masks 35 and 40 (`spp35_0310.pos`, `spp40_0310.pos`) and the earlier LC29H PPK (`ppk_f9p_251.pos`, superseded by `ppk_rtklib.ps1`). |

### `indoor_measurements/` (goal 2)

| Script | What it does |
|---|---|
| `attenuation_goal2.py` | C/N0 attenuation indoors against the outdoor C/N0(elevation) curve, per system and band. |
| `lost_satellites.py` | Satellites tracked outdoors but lost indoors (per epoch, by elevation). |
| `figure_inner_room_lost.py` | Attenuation per elevation band next to the share of lost observations, one figure per receiver. |
| `spp_goal2.sh` | RTKLIB SPP in the indoor windows with elevation masks 10 / 20 / 30 deg, with and without the C/N0 mask. |
| `spp_goal2_table.py` | Summarises the SPP solutions of `spp_goal2.sh` into tables. |
| `fw_goal2.py` | Statistics of the positions reported by the receivers indoors (reference, window closed / open, inner room, basement). |

### `sensing/` (goal 3)

| Script | What it does |
|---|---|
| `ci_sensing.py` | Confidence intervals for the sensing results (Wilson, Hanley-McNeil). |
| `aggregate_sensing_results.py` | Summary statistics over the existing sensing results: gestures on all test days, breathing in windows, counting with time control -> `results/sensing/additional_analyses/`. |

#### `sensing/presence/`

| Script | What it does |
|---|---|
| `event_analysis.py` | Reads LC29H and Pixel data of one recording, cuts the event windows and computes the C/N0 responses. |
| `presence_tables.py` | Presence detection tables: selection of the 3 signals, false-alarm control, results per distance and per duration. |
| `auc_presence.py` | AUC (ROC) of presence detection with Hanley-McNeil intervals. |
| `auc_presence_figures.py` | Figures that explain the AUC below 0.5 at 1.5 m. |
| `zebra.py` | Event-timeline plots of a recording. |

#### `sensing/counting/`

| Script | What it does |
|---|---|
| `counting_mean_signals_room.py` | Counting 1 / 2 / 3 persons from the mean of 3 signals, room 17.10. |
| `counting_all_signals_garden.py` | Counting 1 vs 2 persons in the garden 24.10 from the vector of C/N0 changes of all signals. |
| `time_control_mean_counting.py` | Garden 24.10: the mean-of-3-signals classifier as described in the thesis and the all-signal classifier, each with its time control. |
| `counting_csi.py`, `data_counting.py` | Counting with every signal as a WiFi CSI subcarrier (linear amplitude), permutation tests; and its data loader. |
| `counting_mean_signals_figure.py` | Approximate English re-drawing of the counting figure (does not read data; see its docstring). |

#### `sensing/gestures/`

| Script | What it does |
|---|---|
| `data_gestures.py`, `gestures_csi.py` | Loader and per-class analysis with signal = subcarrier (WiFi CSI style): AUC against rest and against the other classes. |
| `gestures_csi_rotation.py` | The same with the two turn classes merged into one. |
| `auc_rotation.py` | Turn vs walk: AUC with a permutation null. |
| `gestures_pairs_in_recording.py` | Main gesture result: pairs of classes within one recording (interleaved split, both ways). |
| `gestures_new_day.py`, `gestures_new_day_3methods.py` | 8 classes on a day not used for training; three methods compared. |
| `gestures_scenarios.py`, `gestures_new_day_v2.py` | Training / test scenarios across days and places (S1, S3). |
| `gestures_8class_without_first_session.py` | 8 classes on every test day, without the 17.10 session. |
| `confusion_matrices_percent.py` | Row-normalised confusion matrices (percent). |
| `gestures.py`, `gestures8.py` | Classification core (pairs, 8 classes) used by the GPSense gesture analyses. |
| `data_gpsense_gestures.py` | Data loader for the GPSense gesture analyses (L1 / L5 wavelengths). |
| `gpsense_gestures.py` | Reconstructed GPSense for gestures. |
| `phase_finesat.py` | LC29H carrier phase processed with the FineSat method. |
| `gestures_interpolation.py` | Gestures with interpolated signals: per-pair tables and figures. |
| `plots_gpsense_gestures.py`, `plots_interpolation.py` | Plots called by `gpsense_gestures.py` and `gestures_interpolation.py`. |
| `gestures_time_leak.py` | Time leak in the 17.10 session: the same movement from the first vs the last block. |
| `gestures_csi_window6.py`, `gestures_csi_rotation_window6.py`, `auc_rotation_window6.py` | `gestures_csi.py`, `gestures_csi_rotation.py` and `auc_rotation.py` with the gesture window +1...+6 s. |
| `gpsense_ablation.py` | Ablation of the reconstructed GPSense (systems, part of the sky, signal choice, number of templates). |
| `gestures_dtw_1hz.py` | Plain DTW on the 1 Hz z-scores of all signals. |
| `gestures_geometric_groups.py` | All-signal pattern with features in geometric groups of signals, and with GPS only. |
| `upsampling/upsampling_methods.py` | The 13 upsampling methods (1 Hz -> 25 Hz), data access, statistics. |
| `upsampling/gpsense_upsampling.py`, `upsampling/pairs_upsampling.py` | GPSense and signal = subcarrier with every upsampling method. |
| `upsampling/table_upsampling.py` | Summary table of both upsampling analyses. |

#### `sensing/breathing/`

| Script | What it does |
|---|---|
| `breathing.py` | Breathing analysis of one recording (C/N0 and carrier phase, band 0.1-0.5 Hz, spectral estimate). |
| `breathing_rate.py` | Breathing rate from the whitened, summed spectrum of all signals (main breathing method). |
| `breathing_csi.py`, `data_breathing.py` | Breathing with signal = subcarrier, and its data loader. |
| `gpsense_core.py`, `gpsense_breathing.py` | Reconstructed GPSense for breathing (25 Hz, phase + C/N0, GPS and BDS) and its analysis. |
| `breathing_new_day_3methods.py` | Three breathing-rate methods compared on a new day. |
| `breathing_new_day_v1.py`, `breathing_new_day_v2.py` | The three-method analysis on 14.11 (v1) and with the 15.11 sessions added (v2). |
| `breathing_rhythm_error.py` | Error of the estimated rate against the metronome (7.5 and 6 per minute). |
| `breathing_rate_per_satellite.py` | Breathing rate per satellite within +-1 per minute. |
| `gpsense_breathing_spectrum.py` | Spectra of the GPSense signal compared with `breathing_rate.py`. |
| `breathing_periodicity.py` | Periodicity-based signal selection (M1, M2) in 60 s windows and whole stages, with controls. |
| `breathing_periodicity_stage_control.py` | Control of `breathing_periodicity.py` on whole-stage windows of the empty background. |
| `same_satellite.py` | Checks whether different methods select the same satellite. |
| `breathing_rate_phase.py` | Breathing rate from the carrier phase (whitened spectrum, 90 s windows). |

### `figures/`

| Script | What it does |
|---|---|
| `make_figures.py` | Builds all thesis figures in one run (steps per goal, confidence intervals); uses `make_figures_base.py`. |
| `make_figures_base.py` | Base of the figure build: goal 1, goal 2, gestures, breathing. |
| `figures_thesis.py` | Result figures of goals 1-3. |
| `figures_goal2.py` | Goal 2: attenuation per signal and elevation band, sky plot, C/N0 in time. |
| `figures_scatter.py` | Scatter plots of the receiver positions. |
| `figures_signals.py` | Figures of the signals themselves (C/N0 images, spectra). |
| `figures_setup.py` | Schematic figures of the setups and gesture pictograms. |
| `external_style.py` | English restyling of figures produced by the analysis scripts. |

### `diagnostics/`

| Script | What it does |
|---|---|
| `clock_cn0_check_data.py`, `clock_cn0_check_report.py`, `clock_cn0_check_figure.py` | Clock and C/N0 resolution checks: GSV vs MSM7 C/N0, Raspberry Pi clock, energy in the gesture windows. |

## Which script produced which result

| `results/...` | Scripts |
|---|---|
| `measurement_accuracy/receiver_positioning` | `rtk_watch.py` (recording), `stat_robust.py`, `reference_cross_day.py`, `make_figures.py` (steps `goal1`, `goal1_cdf`, `ci`); `accuracy_table/`: goal-1 figure code (see its README) |
| `measurement_accuracy/rtklib_ppk` | `ppk_rtklib.ps1`, then `ppk_stats.py` |
| `measurement_accuracy/rtklib_spp` | `rtklib_run.sh` (03.10), `stat_robust.py`, `make_figures.py` |
| `indoor_measurements/attenuation` | `attenuation_goal2.py`, `lost_satellites.py`, `figure_inner_room_lost.py`, `make_figures.py` (steps `goal2`, `goal2_sats`) |
| `indoor_measurements/indoor_positioning` | `spp_goal2.sh`, then `spp_goal2_table.py`, then `fw_goal2.py`; `gga_from_raw.py` (`gga.csv` of the inner room and the basement) |
| `sensing/presence` | `presence_tables.py`, `auc_presence.py`, `auc_presence_figures.py`, `ci_sensing.py` |
| `sensing/counting_mean_signals` | `counting_mean_signals_room.py` (room 17.10), `time_control_mean_counting.py` (garden 24.10) |
| `sensing/counting_wifi_csi` | `counting_csi.py`, `ci_sensing.py` |
| `sensing/gestures_wifi_csi` | `gestures_pairs_in_recording.py`, `gestures_8class_without_first_session.py` (uses `gestures_scenarios.py`, `gestures_new_day_3methods.py`), `confusion_matrices_percent.py`; `gestures_csi.py`, `gestures_csi_rotation.py`, `auc_rotation.py` |
| `sensing/gestures_gpsense` | `gpsense_gestures.py`, and the scripts above for pairs and 8 classes |
| `sensing/breathing_gpsense` | `breathing_periodicity.py`, then `breathing_periodicity_stage_control.py`; `gpsense_breathing_spectrum.py` |
| `sensing/breathing_rate` | `breathing_rate.py`, `breathing_rate_per_satellite.py`, `breathing_new_day_v1.py`, `breathing_new_day_v2.py`, `same_satellite.py`; `figures_signals.py` (`sb_spectrum_*`) |
| `sensing/additional_analyses` | see `results/sensing/additional_analyses/README.md` |
| `sensing/upsampling_methods` | `gpsense_upsampling.py`, `pairs_upsampling.py`, `table_upsampling.py` |
| `sensing/*/zdarzenia.csv`, `fazy.csv`, `protokol.txt` | `pilot.py` |

## Known limitations

- The figure scripts in `figures/` (and `lost_satellites.py`, which imports `figures_goal2.py`) import the thesis
  style module `thesis_style.py` and its fonts, which are not part of this repository, so they do not run without
  it. The numbers shown in the figures come from the analysis scripts and are in `results/`.
- `ppk_stats.py` and the table in `results/measurement_accuracy/receiver_positioning/accuracy_table/` rely on the
  goal-1 figure code of the thesis (`figures_goal1_v4/v5.py`), which is not included.
- A few numbers are not written to a file by any script and were taken from the console output of earlier runs:
  the indoor counting results of `counting_mean_signals_room.py` and some numbers drawn in `figures_thesis.py`.
  `LOG.md`, part B, lists every such number with its source.
- `attenuation_goal2.py`, `fw_goal2.py`, `spp_goal2_table.py` and `counting_all_signals_garden.py` run their
  analysis when imported (they have no `main()`); `stat_robust.py` takes the reference point and the `.pos` files
  as arguments.
- Comments and docstrings were removed from the older scripts when they were copied into this repository. Apart
  from that, and from the paths going through `paths.py`, the code is the code that produced the results.
