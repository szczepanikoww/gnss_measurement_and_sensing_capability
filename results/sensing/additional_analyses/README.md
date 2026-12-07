# Additional analyses of the sensing results

Checks and summaries that complement the main sensing results (`methods.md` sections 3-5): statistics over all
test days, controls for time leakage, sensitivity to the gesture window, an ablation of the reconstructed GPSense
and signal grouping by geometry. Each item lists the script (in `scripts/sensing/`, run with
`python scripts/run.py <name>`) and its output files. Background and the numbers quoted in the thesis are in
`LOG.md`, part B, entry 2026-12-03.

| Analysis | Script | Output |
|---|---|---|
| Summary statistics: gestures 8 classes over all test days, breathing in 60 s windows and whole stages, Bonferroni denominators, counting in the garden | `aggregate_sensing_results.py` (reads only files in `results/sensing/`) | `results.txt`, `gestures_8_classes_all_test_days.csv`, `breathing_windows.csv`, `breathing_whole_stage_per_session.csv` |
| Time leak in the room session 17.10 (classes recorded in blocks): the same movement from the first and the last block | `gestures/gestures_time_leak.py` | `time_leak_1710.csv`, `.txt` |
| Gesture window +1...+6 s instead of +1...+5 s, per-class AUC | `gestures/gestures_csi_window6.py` | `gesture_window_6s/`, `gesture_window_6s_run.log` |
| The same with the two turn classes merged | `gestures/gestures_csi_rotation_window6.py` | `gesture_window_6s_turn_merged/`, `gesture_window_6s_turn_merged_run.log` |
| Turn vs walk with the window +1...+6 s, permutation null | `gestures/auc_rotation_window6.py` | `turn_vs_walk_window_6s/` |
| Ablation of the reconstructed GPSense: (a) all systems, (b) whole sky, (c) every signal, (d) 5 templates per class | `gestures/gpsense_ablation.py --k 10 --kd 5` | `gpsense_ablation.csv`, `.txt`, `gpsense_ablation_run.log` |
| Plain DTW on the 1 Hz z-scores of all signals | `gestures/gestures_dtw_1hz.py` | `dtw_1hz.csv`, `.txt`, `dtw_1hz_run.log` |
| All-signal pattern with features computed in geometric groups of signals (sides x elevation, cone towards the person) and with GPS only; sidereal-time comparison of the room days | `gestures/gestures_geometric_groups.py` | `geometric_groups.csv`, `.txt`, `geometric_groups_run.log` |

The files inside `gesture_window_6s*/` and `turn_vs_walk_window_6s/` keep the names and Polish class labels written
by `gestures_csi.py` and `auc_rotation.py` (`wyniki_klasy.csv` = per-class results, `raport.txt` = report,
`ZBIORCZO_klasy.png` = summary figure; `MACHNIJ_LEWA` / `MACHNIJ_PRAWA` = wave left / right, `PODNIES_REKE` /
`PODNIES_NOGE` = arm up / knee up, `KUCNIJ` / `WSTAN` = squat / stand up, `OBROT_W_LEWO` / `OBROT_W_PRAWO` /
`OBROT` = turn left / right / any turn, `IDZ` = walk).

## Main findings

- **Gestures, 8 classes on another day** (mean over the 6 test days, t-interval with days as units, trained on all
  other sessions): all-signal pattern LC29H 37.5% (24.1-51.0%), Pixel 33.8% (24.8-42.9%); reconstructed GPSense
  11.4% / 12.1% (chance 12.5%).
- **Breathing, 60 s windows:** false detections are split into the empty background and free breathing
  (`breathing_windows.csv`). Whole stages with the combined spectrum: 14.11 16/16, 15.11 32/32
  (`breathing_whole_stage_per_session.csv`).
- **Time leak 17.10:** the same movement from the first and the last block (11.6-14.9 min apart) is told apart in
  64-74% (LC29H) and 65-80% (Pixel) of the repetitions, about as often as two different gestures. This is why 17.10
  is excluded from the gesture results.
- **Gesture window +1...+6 s:** per-class AUC changes by at most 0.04.
- **GPSense ablation:** no single step keeps the method at chance level; all variants give 52-59% on the pairs
  within a recording. Plain DTW on all signals reaches 79% / 85% on the pairs, but chance level on another day.
- **Geometric groups:** the pairs within a recording improve on the LC29H (67.8% -> 76.3% with sides x elevation)
  and hardly on the Pixel (78.8% -> 79.7%); no gain for 8 classes on another day. GPS only is worse than all
  systems (8 classes: 23.3% / 28.0% vs 37.5% / 33.8%).
