# Project log (extract)

This file is copied from my working notes. **Part A** describes every recording session: what was recorded, the
setup, how the Pixel was prepared and what went wrong. **Part B** lists the numbers in `results/` and `scripts/`
that come from these notes rather than from a data or result file in this repository; every such place refers to
Part B by the date of the entry.

Times are UTC unless stated otherwise.

---

# Part A: recording sessions

One entry per day of recording: what was recorded, in what order, the setup, how the Pixel was prepared (warm-up)
and what went wrong. Times are UTC; "start–end" is the first and the last time stamp in `zdarzenia.csv` /
`fazy.csv`. Pixel log names are in local time (UTC+2 until 25.10, UTC+1 after). False starts and test runs that
are not in this repository are mentioned only so that the gaps in the times are explained.

**Pixel warm-up, in short.** Indoors the Pixel had to warm up before every recording, i.e. collect enough
satellites before the recording could start. In the room recordings this took 5–11 min (my account, 20.11; the
exact time per recording was not written down). The only measured case is 01.11, when it took about 2.5 h. In the
garden on 24.10 no warm-up was needed; for the garden on 14.11 and 15.11 it was not written down. GnssLogger writes a log only after Start Log, so the warm-up is never inside the Pixel logs.

## Goal 1 and goal 2 sessions

| Date | Folder | What and where | Duration | Pixel: preparation and logs | Notes |
|---|---|---|---|---|---|
| 03.10 | `measurement_accuracy/open_sky_swietokrzyskie/2026-10-03` | open sky, light stand outside the house; LC29H live RTK (VRS `RTN4G_VRS_RTCM32`), 18:55:54–19:55:55 | 1 h | one log, started about 7 min before the LC29H (the LC29H start was delayed by a serial-port problem); not interrupted | RTK Fix in 96.8% of epochs, first Fix after 115 s |
| 03.10 | `indoor_measurements/*` | house: outside reference (= the session above), then room 1.2 m from the window (20:46:56, 30 min; window opened 21:01:50–21:02:03, closed 21:12:05–21:12:16), inner room (21:23:46, 15 min), basement (21:48:03, 15 min, started with a 3 min delay to carry the stand down) | 30 + 15 + 15 min | one log per place, started together with the LC29H, timed logging; no separate warm-up | the first 300 s after every move of the stand are discarded in the analysis (acquisition); 10 s margin around opening / closing the window; room with VRS corrections, inner room and basement without |
| 04.10 | `measurement_accuracy/open_sky_swietokrzyskie/2026-10-04` | open sky, new place about 13 m from 03.10; LC29H live RTK (VRS), 08:50:38–13:50:38; Raspberry Pi on a power bank | 5 h | started about 1 min before the LC29H; logs 1 and 2 crashed (GnssLogger `OutOfMemoryError`, no `.26o`), then logs restarted every ≤ 50 min; two accidental 1 min / 20 s starts removed from the repository | first Fix after 1154 s; breaks in the corrections 11:16–11:51; from about 12:00 a wrong Fix for about 2 h (see `rtk_live/session.log`) |
| 05.10 | `measurement_accuracy/krakow_urban/2026-10-05` | Kraków, stand next to a ground-floor balcony of an apartment block; LC29H live RTK (VRS), 08:12:33–14:12:34 | 6 h | first log started about 4.5 min after the LC29H; 8 logs restarted by hand every 47–50 min; log 7 (15:09:42 local) has no `.26o`; gap of about 14.5 min before log 8 | Fix 23.5%, first Fix after 1558 s |
| 06.10 | `measurement_accuracy/krakow_urban/2026-10-06` | same point and same UTC window as 05.10, 08:41:29–13:41:29 | 5 h | first log 11 s after the LC29H; 7 logs (timed logging), one of them 2.5 min after an accidental stop; gap of about 11 min at 12:14–12:25 local | Fix 41.5%, first Fix after 1873 s |

## Goal 3 sessions (sensing)

Common setup: light stand, LC29H antenna and Pixel side by side 28 cm apart, both flat (Pixel screen up). In the
gesture and counting recordings the antennas were at 110 cm and the person stood on the axis 1.0 m from the
antennas, facing them. Breathing: see each session. Each recording was cued by `pilot.py` (sound + screen), which
wrote `protokol.txt`, `zdarzenia.csv` and `fazy.csv`.

### 17.10, room (`room_session_1`)

Room on the 1st floor, window closed, stand 2.0 m from the glass on its axis (setup in the entry 2026-10-17 in
Part B). `pilot.py` 2.1. Gesture classes in **blocks**: round 1, then round 2 in reverse order, 50 repetitions per
class per round (100 per class), a cue every 6 s (walk: 8 s). Background: 1 m behind the stand. Pixel warm-up before
every recording: 5–11 min (see above). After the crash in the squat recording, GnssLogger was force-stopped and
restarted before each later recording.

| Recording | Start–end | What | Pixel log | Notes |
|---|---|---|---|---|
| `presence_distance_and_duration` | 15:00:29–15:45:43 | background 5 min; in front (0.2–0.3 m) ×8; to the side (negative control) ×6; axis 1.0 m ×6; axis 1.5 m ×6; blocking at 1.0 m for 10 / 5 / 3 / 1 s, ×6 each; background 3 min | `gnss_log_2026_10_17_17_00_10` | a false start at 14:56 is not in the repository |
| `people_counting_1_2_3_persons` | 16:19:01–16:44:31 | empty room 5 min; 1 / 2 / 3 persons, 5 × (30 s in place + 30 s behind the stand) each, in blocks; empty room 5 min. B and C stood 0.8 m to the left / right, outside the window cone | `…_18_18_46` | a false start (old version of the protocol) is not in the repository |
| `gestures_wave_left_right` | 17:12:22–17:38:52 | wave left / right arm, 200 cues | `…_19_12_11` | **from 17:24:22 the Pixel tracked only 4–9 signals** (from the middle of round 1, right arm) to the end: 90 of 200 cues usable on the Pixel |
| `gestures_arm_knee` | 17:53:34–18:20:04 | raise right arm / right knee, 200 cues | `…_19_53_23` | **Pixel 4–9 signals for the whole recording** (until 18:18:30): 5 of 200 cues usable |
| `gestures_squat_stand_up` | 18:48:47–19:09:23 | squat / stand up, alternating, 177 cues | `…_20_48_41` (no `.26o`) | GnssLogger crashed (`OutOfMemoryError`) at 19:09:19 and the recording was stopped: round 1 complete (50 pairs), round 2 about 38 pairs, no final background, on both devices |
| `gestures_turn_walk` | 19:26:41–19:56:31 | turn 360° (left / right alternately) / two steps to the left and back, 200 cues | `…_21_26_37` | final background cut short by 33–46 s |
| `breathing_7_5_per_min` | 20:32:26–20:42:42 | background 1.5 min; **seated** on a chair facing the antennas, sternum 50 cm from the antennas, antennas at 75 cm; breathing in 4 s / out 4 s (7.5 /min), 50 cycles; then 1.5–2 min background; stopped by hand | `…_22_32_19` | an earlier attempt at 2 s / 2 s (20:25) was stopped after about 1.5 min (dizziness) and is not in the repository |

### 24.10, garden (`outdoor_session_1`)

Garden next to the house, stand 110 cm, axis 240° (SW), person 1.0 m from the antennas; rest and background position
4 m from the stand on the opposite side (NE). `pilot.py` 2.3. Gesture classes in **random order**, 25 repetitions
per class per round, 2 rounds (50 per class). Pixel: no warm-up needed outdoors; before each recording GnssLogger
force-stopped and restarted, and the Measurements tab checked (about 44 of 48 signals valid). Order of the day: empty
garden 12:53, squat 13:40, wave 14:01, turn / walk 14:27, arm / knee 14:50, breathing 15:48, counting 16:37.

| Recording | Start–end | What | Pixel log | Notes |
|---|---|---|---|---|
| `empty_garden_reference` | 12:53:10, 1200 s | nobody within 5 m; sky reference | `gnss_log_2026_10_24_14_53_08` | raw logs only |
| `gestures_squat_stand_up` | 13:40:33–13:56:03 | squat / stand up, alternating, 100 cues | `…_15_40_25` | |
| `gestures_wave_left_right` | 14:01:56–14:17:56 | 100 cues | `…_16_01_47` | |
| `gestures_turn_walk` | 14:27:23–14:45:03 | 100 cues | `…_16_27_15` | |
| `gestures_arm_knee` | 14:50:59–15:06:59 | 100 cues | `…_16_50_51` | |
| `breathing` | 15:48:42–16:22:12 | background 5 min; 7.5 /min 400 s; break 60 s; free breathing 400 s; break 60 s; 6 /min 400 s; background 5 min. **Seated** on a wooden chair facing the antennas, sternum 50 cm from the antennas, antennas at 75 cm | `…_17_48_34`, `…_18_01_18` | the Pixel log was set to 24 min by mistake: it stopped after the 7.5 /min stage and a second log was started during the break. The breaks were spent seated. |
| `people_counting_1_2_persons` | 16:37:09–16:57:39 | background 5 min; 5 × 1 person and 5 × 2 persons in random order (30 s + 30 s rest); background 5 min. A on the axis at 1.0 m; B (155 cm) 1.0 m along the axis and 0.8 m to the left | `…_18_37_03` | |

### 01.11, room (`room_session_breathing_only`)

Same room and stand position as 17.10, window closed. **Seated**, sternum 50 cm from the antennas, antennas at 75 cm.
Background stages: the person outside the room. `pilot.py` 2.3. Stages in fixed order: background 5 min; 7.5 /min
400 s; break 60 s (seated); free breathing 400 s; break; 6 /min 400 s; background 5 min. Start–end 14:16:48–14:50:18.
Pixel log `gnss_log_2026_11_01_15_16_59`. **Pixel warm-up about 2.5 h** (11 min: 17 signals; 2.5 h: 49 signals; see
the entry 2026-11-01 in Part B); full tracking on during the whole recording. The LC29H was stopped by hand after
the protocol. The RINEX file was made with the rtklibexplorer build of `convbin` (`raw_f3_ex.obs`).

### 13.11, room (`room_session_2`)

First session after the Raspberry Pi and the Pixel had been reset to factory settings and configured again.
`pilot.py` 2.3. Gestures in random order (squat / stand up alternating), 5 repetitions per class per round, 2 rounds
(10 per class). Breathing as on 01.11 (seated, sternum 50 cm, antennas 75 cm). Pixel warm-up before every recording:
5–11 min.

| Recording | Start–end | Pixel log |
|---|---|---|
| `gestures_wave_left_right` | 18:11:09–18:19:09 | `gnss_log_2026_11_13_19_11_03` |
| `gestures_arm_knee` | 18:22:19–18:30:19 | `…_19_22_15` |
| `gestures_squat_stand_up` | 18:32:51–18:40:21 | `…_19_32_44` |
| `gestures_turn_walk` | 18:42:51–18:51:11 | `…_19_42_43` |
| `breathing` (stages as on 01.11) | 19:10:34–19:44:04 | `…_20_10_27` |

### 14.11, garden (`outdoor_session_2`) and room (`room_session_3`)

Gestures: one round, 15 repetitions per class in random order (squat / stand up alternating). Breathing in 90 s
stages: background 5 min; two times [presence (free breathing), 6 /min, 7.5 /min], 90 s each, random order, no
breaks; background 5 min. Seated, sternum 50 cm, antennas 75 cm. `pilot.py` 2.5 in the garden, 2.6 in the room.
Pixel warm-up: room 5–11 min before every recording; garden not written down. In the room the LC29H log has 3–18
missing epochs per recording.

| Recording | Start–end | Pixel log | Notes |
|---|---|---|---|
| garden `gestures_wave_left_right` | 14:19:48–14:27:48 | `gnss_log_2026_11_14_15_19_50` | a first attempt at 14:15 was empty (the module did not confirm `$PAIR432`) and is not in the repository |
| garden `gestures_arm_knee` | 14:30:35–14:38:35 | `…_15_30_31` | |
| garden `gestures_squat_stand_up` | 14:41:53–14:49:53 | `…_15_41_45` | |
| garden `gestures_turn_walk` | 14:51:41–15:00:11 | `…_15_51_34` | |
| garden `breathing_90s_stages` | 15:08:13–15:27:43 | `…_16_08_06` | |
| room `breathing_90s_stages` | 18:04:12–18:23:42 | `…_19_04_08` | |
| room `gestures_wave_left_right` | 18:33:11–18:41:11 | `…_19_33_04` | |
| room `gestures_arm_knee` | 18:43:43–18:51:43 | `…_19_43_41` | |
| room `gestures_squat_stand_up` | 18:57:30–19:05:30 | `…_19_57_22` | |
| room `gestures_turn_walk` | 19:12:40–19:21:10 | `…_20_12_35` | |

### 15.11, garden (`outdoor_session_3`) and room (`room_session_4`)

Same protocols as 14.11; breathing recorded twice at each site (morning and afternoon). `pilot.py` 2.6. Pixel
warm-up: room 5–11 min before every recording; garden not written down. In the room the LC29H log has 3–18 missing
epochs per recording.

| Recording | Start–end | Pixel log | Notes |
|---|---|---|---|
| garden `gestures_wave_left_right` | 09:59:38–10:07:38 | `gnss_log_2026_11_15_10_59_33` | a first attempt at 09:50 had no `raw.bin` and is not in the repository |
| garden `gestures_arm_knee` | 10:08:29–10:16:29 | `…_11_08_23` | |
| garden `gestures_squat_stand_up` | 10:17:53–10:25:53 | `…_11_17_52` | |
| garden `gestures_turn_walk` | 10:27:01–10:35:31 | `…_11_26_55` | |
| garden `breathing_90s_stages_morning` | 10:37:37–10:57:07 | `…_11_37_35` | |
| room `breathing_90s_stages_morning` | 11:21:11–11:40:41 | `…_12_21_09` | |
| room `gestures_wave_left_right` | 11:46:04–11:54:04 | `…_12_46_00` | |
| room `gestures_arm_knee` | 11:55:07–12:03:07 | `…_12_55_00` | |
| room `gestures_squat_stand_up` | 12:18:38–12:26:38 | `…_13_18_25` | |
| room `gestures_turn_walk` | 12:27:59–12:36:29 | `…_13_27_48` | |
| garden `breathing_90s_stages_afternoon` | 13:08:11–13:27:41 | `…_14_08_00` | |
| room `breathing_90s_stages_afternoon` | 13:38:20–13:57:50 | `…_14_38_15` | |

---

# Part B: sources of numbers used in `results/` and `scripts/`


## 2026-10-13: goal 1, robust accuracy table (Kraków 05.10 / 06.10, open sky 03.10 / 04.10)

Used in: `scripts/figures/figures_thesis.py`, figures `c1_summary` and `c1_rtk_vs_ppk` (numbers typed into the code).

Horizontal error percentiles computed by `scripts/measurement_accuracy/stat_robust.py` from the `.pos` files in `measurement_accuracy/`.
Reference: Kraków = ground truth (`measurement_accuracy/reference/reference.md`); open sky = median of RTK Fix of the
same session. The script printed to the console and wrote `stat_robust.txt` on the Raspberry Pi. That file is not in
this repository, but the input `.pos` files are, so the numbers can be recomputed.

| | Kraków 05.10 | Kraków 06.10 | Open sky 03.10 | Open sky 04.10 |
|---|---|---|---|---|
| LC29H live RTK, Fix only: H50 / < 10 cm | 0.06 m / 65.6% | 0.08 m / 56.2% | 0.01 m / 100% | 0.18 m / 33.2% |
| LC29H live RTK, all epochs: H50 / < 10 cm | 2.49 m / 15.9% | 0.59 m / 25.2% | 0.01 m / 96.8% | 0.84 m / 28.2% |
| Share of RTK Fix epochs | 23.5% | 41.5% | 96.8% | n/a |
| LC29H PPK (RTKLIB), all epochs: < 10 cm | 7.1% | 0.0% | not computed | 1.4% |
| Pixel chipset fix: H50 / < 10 cm | 2.37 m / 0.2% | 2.71 m / 0.2% | 1.02 m / 0.0% | 2.08 m / 0.3% |
| Pixel PPK, C/N0 mask 35: H50 | 12.92 m | 46.37 m | 0.74 m | 1.71 m |
| Pixel PPK, C/N0 mask 40: H50 | 4.87 m | 12.09 m | 1.42 m | 2.75 m |

Note on `c1_rtk_vs_ppk`, panel (a), "Open sky": the LC29H values (live RTK 28.2%, PPK 1.4%) are from **04.10**,
because on 13.10 PPK of the LC29H existed only for 04.10. The Pixel values in panel (b) are from **03.10**. PPK of the
LC29H for 03.10 was computed later (16.11, `rtklib_0310.sh`). It is described in `methods.md` and
`results/measurement_accuracy/`.

## 2026-10-17: room setup and shadow geometry

Used in: `scripts/figures/figures_setup.py`, caption of `s1_room_setup`.

- Room on the 1st floor, window facing SW. The light stand stood 2.0 m from the glass, on the axis of the window.
- Window closed, no curtains. Glass 90 × 120 cm; lower edge 100 cm and upper edge 220 cm above the floor.
- LC29H and Pixel antennas at 110 cm, side by side parallel to the window, 28 cm apart.
- Window cone computed from this geometry: elevation −3…29°, azimuth ±13° around the window axis (about 212–238°
  if the axis is 225°).
- Person 179 cm tall. Standing 1.0 m from the antennas, the person blocks elevations 0–35°, i.e. the whole window
  cone. At 1.5 m the person blocks 0–25°.
- Floor marks on the axis at 0.3 / 0.5 / 1.0 / 1.5 m. Background position 1 m behind the stand.

These are manual measurements. There is no data file for them.

## 2026-10-23: people counting indoors (17.10, `room_session_1/people_counting_1_2_3_persons`)

Used in: `scripts/figures/figures_thesis.py`, figure `n3_best_method`, indoor bars (numbers typed into the code).

Computed by `scripts/sensing/counting/counting_mean_signals_room.py`, which prints its results only to the console. Method: delta C/N0 against the
neighbouring rest periods, 3 signals chosen leave-one-out, threshold from 86 pseudo-events of the background (5%
false alarms).

| Persons | LC29H AUC vs background | Pixel AUC vs background |
|---|---|---|
| 1 | 0.93 | 0.86 |
| 2 | 0.78 | 0.93 |
| 3 | 0.72 | 0.96 |

Classification of 1 / 2 / 3 persons (nearest centroid, leave-one-out): LC29H 67% (p 0.012), Pixel 40%. The persons
were recorded in blocks, so the LC29H result is confounded with recording time.

## 2026-10-24: garden setup and people counting outdoors (`outdoor_session_1`)

Used in: `scripts/figures/figures_setup.py`, caption of `s2_garden_setup`; `scripts/figures/figures_thesis.py`, figure
`n3_best_method`, outdoor bars.

Setup:
- Light stand at 110 cm. Axis azimuth 240° (SW). Person on the axis 1.0 m from the antennas.
- Background / rest position 4 m from the stand on the side opposite to the axis (NE). From there a 179 cm person
  blocks only elevations below about 10°.

People counting (1 vs 2 persons, random order, 5 events each) was computed by `scripts/sensing/counting/counting_all_signals_garden.py`, which prints
only to the console. The method is the same as for 17.10.

| | LC29H | Pixel |
|---|---|---|
| 1 person: AUC vs background | 0.63 | 0.69 |
| 2 persons: AUC vs background | 0.71 | 0.60 |
| Classification 1 vs 2 (chance 50%) | 70% (p 0.24) | 60% (p 0.38) |

Note: the classification row uses the vector of C/N0 changes of all signals, not the mean of three signals; the
mean of three signals gives 40% / 50% (entry 2026-12-05, used in `results/sensing/counting_mean_signals/`).

## 2026-11-01: Pixel warm-up indoors (`room_session_breathing_only`)

Used in: `results/indoor_measurements/indoor_positioning/pixel/results.txt`; `scripts/figures/figures_thesis.py`, figure
`c2_availability`, panel (b).

Before the breathing recording in the room I read the number of signals off the GnssLogger screen (Measurements tab).
The phone had no SIM card and was in airplane mode. Readings after starting GnssLogger:

| Time after start | Tracked signals | Valid measurements | Valid ADR |
|---|---|---|---|
| 11 min | 17 | 4 | 2 |
| about 2.5 h | 49 | 17 | 6 |

**There is no data file for this.** The numbers were read from the screen and written down. The Pixel log in
`sensing/room_session_breathing_only/pixel/` (`gnss_log_2026_11_01_15_16_59`) was started only after the warm-up, so it
does not cover it. One possible explanation is that the phone had no assisted GNSS without a SIM card and network. I
did not check this. Consequence for the procedure: indoors, GnssLogger was started at least 30–60 min before each
recording.

**Warm-up in the other room recordings** (`room_session_1` to `room_session_4`; my account, written down on
20.11.2026). Before every recording in the room, the Pixel had to warm up first, i.e. collect a sufficient number of
satellites. In these recording sessions this took **5 to 11 min**. I started the recording only after that. The exact
time for each session was not written down, and there is no data file for it. GnssLogger writes the log only after
Start Log is pressed, so the warm-up is not in the Pixel logs.

## 2026-11-14: breathing rate without training, test day 14.11

Used in: `scripts/sensing/ci_sensing.py` (the value 15/16 is typed into the code). **No longer used:** the repository
code gives 16/16 for this day, see the entry 2026-12-03 (chapter 6); `results/sensing/breathing_rate/` reports 16/16.

Recordings: `sensing/room_session_3/breathing_90s_stages` and `sensing/outdoor_session_2/breathing_90s_stages`
(seated, sternum 50 cm from the antennas). Blind breathing rate from the combined spectrum (`methods.md` 5.2), one
estimate per 90 s stage, hit = |error| ≤ 1 /min.

- Both devices together: **15 of 16 stages**.
- LC29H: 8 / 8 (room and garden), |error| 0.01–0.24 /min.
- Pixel: 7 / 8. Missed stage: room, 6 /min, repetition 1, estimated 11.4 /min.
- Windows of 60 s: 4 / 4 in every session (median error 0.11–0.21 /min).
- Controls (background, free breathing against the paced rates): 6–19% of 60 s windows, 0–38% of whole stages
  (n = 8).

Computed with `oddech_1411.py` on my laptop. The output table (`rytm_podsumowanie.csv`) is not in this repository.
The recordings are, so the result can be recomputed.

## 2026-11-16: best-detecting satellite (gestures, all 7 days)

Used in: `results/sensing/gestures_gpsense/*/results.txt` and `results/sensing/gestures_wifi_csi/*/results.txt`
(file `best_detecting_satellite_summary.csv`, which is in the repository).

How the satellite was chosen:
- The repetitions of every class and the rest events were split into halves by order: odd ones for choosing, even
  ones for judging.
- On the odd half, the satellite with the strongest response was chosen. Candidates: elevation ≥ 10°, coverage
  ≥ 90%, amplitude only.
- On the even half it was judged "visible": the class median lies outside the 5–95% rest band in at least 2
  consecutive seconds.
- Reference: the share of all candidates that are visible on the even half (a random satellite without choosing).

This choice was made after the earlier results had been seen. It is therefore always reported as a post-hoc variant.
There is no overall significance test, only the comparison with a random candidate.

## 2026-12-03: goal 1 - accuracy table with 900 s blocks, PPK repeated

Used in: chapter 4 (table `tab:acc_realtime`, figure `c1_cdf`, section on PPK). Scripts: `figures_goal1_v5.py`
(goal-1 figure code of the thesis, not in this repository; imports v4 and `thesis_style`), `scripts/measurement_accuracy/ppk_rtklib.ps1`, `scripts/measurement_accuracy/ppk_stats.py`.

Table 4.1 (`results/measurement_accuracy/receiver_positioning/accuracy_table/`):
- block bootstrap with 900 s blocks instead of 60 s (wrong-Fix episodes last 7-15 min); 600 s as a check;
- every row has its share of the session (epochs / session length); the LC29H files have no gaps, so the Fix share
  does not change; the Pixel covers 96.9 / 89.4 / 93.8 / 95.8% of the sessions;
- the Pixel chipset fix is trimmed to the LC29H session window: on 03.10 the phone log started ~7 min earlier
  (3900 epochs, 409 outside the session, 1 duplicate -> 3490); H50 under open sky 1.02 -> 1.10 m;
- wrong Fix: no Fix epoch has an error between 0.5 and 1 m in any session, so ">0.5 m" and ">1 m" give the same
  shares (05.10: 869 of 5078 = 17.1%; 06.10: 1113 of 7472 = 14.9%; 04.10: 6711 of 14470 = 46.4%).

PPK (`results/measurement_accuracy/rtklib_ppk/README.md`):
- control runs: LC29H with GPS L1 + Galileo E1 only; Pixel without ambiguity
  resolution, C/N0 mask 25 and none; decision rule written down before the results (in that README);
- while checking an implausible control result (4.3 satellites under open sky), it turned out that the
  `misc-rnxopt2 = -GL5X -EL1X -CL5X` of every PPK config fits only the 05.10 base; the 03.10 and 06.10 VRS files use
  GPS L5Q, Galileo L1C/L5Q, BeiDou L5P, so Galileo, GPS L5 and BeiDou B2a of the base were dropped without an error.
  `ppk_rtklib.ps1` now selects the codes per base; all PPK runs repeated (Windows RTKLIB EX 2.5.1 for every day;
  the old Krakow LC29H runs came from the Raspberry Pi build 3aedf054 and are not reproduced exactly);
- results: LC29H 03.10 Fix 89%, H50 1.3 cm (live RTK 97%, 1.1 cm); Krakow Fix 28% / 8%, H50 Fix 8.6 cm / 4.8 m;
  L1/E1 control worse everywhere; Pixel float 0.78-0.95 m under open sky, ~55 m in Krakow.
- input files for the runs were unpacked from the repository zips to a temporary folder (not kept).

## 2026-12-03: chapter 6 - additional analyses (summaries, time leak, gesture window, ablation, geometric groups)

Used in: chapter 6 (gestures on another day, breathing, counting, Bonferroni, time leak of 17.10). Outputs:
`results/sensing/additional_analyses/` (README there). Scripts: `scripts/sensing/aggregate_sensing_results.py` (summaries of
existing result files, no new model), `scripts/sensing/gestures/gestures_time_leak.py`, `scripts/sensing/gestures/gestures_csi_window6.py` and
`scripts/sensing/gestures/auc_rotation_window6.py`. The last three read the raw data through `INZ_ROOT` (author's
layout).

- Gestures, 8 classes on another day, mean over the 6 test days (t-interval, days as units), all-signal pattern,
  S3: LC29H 37.5% (24.1-51.0%), Pixel 33.8% (24.8-42.9%); S1: 31.3% / 30.2%. Reconstructed GPSense S3: 11.4% / 12.1%.
- Breathing in 60 s windows, with false detections split into the empty background (`tlo_*`) and free breathing
  (`obecnosc*`): see `breathing_windows.csv`. Outdoors M1 0.59 /min, hits 77-89%, empty background 19-30%;
  combined spectrum 62-79% hits, mean error 2.4-4.3 /min, empty background 6-9%.
- Combined spectrum, whole stages, computed from `windows.csv` of `breathing_periodicity.py`: 14.11 16/16,
  15.11 32/32. The 15/16 of the entry 2026-11-14 (`oddech_1411.py`, not in this repository) is not reproduced by
  the repository code and is no longer used.
- Gesture window +1..+6 s in `gestures_csi.py` / `auc_rotation.py` (was +1..+5 s): per-class AUC changes by at
  most 0.04 (Wave R LC29H 0.65 -> 0.61, Pixel 0.85 -> 0.81); turn vs walk LC29H 0.37 (0.26-0.48), Pixel 0.53.
- Bonferroni: 144 = 6 sessions x 4 pairs x 2 devices x 3 methods; 72 = 6 test days x 2 training sets x
  3 methods x 2 devices in total (not per day; the column name `significant_bonferroni_72_per_day` is misleading).
- Time leak 17.10: the same movement from the first and the last block (11.6-14.9 min apart) is told apart in
  64-74% (LC29H) and 65-80% (Pixel) of the repetitions; the usual pair task gives 66-80% (LC29H). In the squat /
  stand-up recording the classes alternated (blocks are the two rounds, 0.7 min apart): 64% / 69%.
- Figure `g1_wifi_sensing` redrawn with the window +1..+6 s (`scripts/sensing/gestures/gestures_csi_rotation_window6.py`,
  figure code of the thesis, not in this repository).
- The scripts that read the gesture recordings of all days need `GG_DANE` set to the gesture data of all days
  (`skrypty/gesty_nowy_dzien/dane` in the author's layout; the default `skrypty/gpsense_gesty/dane` has only 17.10
  and 24.10).
- All-signal features in geometric groups (`scripts/sensing/gestures/gestures_geometric_groups.py`, person axis room 225 deg measured,
  garden 240 deg): pairs within a recording LC29H 67.8% -> 76.3% (left/right x elevation 40 deg) / 75.1% (cone
  |daz| <= 30 deg, el < 35 deg), Pixel 78.8% -> 79.7% / 79.6%; squat / stand up LC29H 78 -> 90%, Pixel 93 -> 95%;
  waves LC29H 53 -> 64% (cone), Pixel 70 -> 70%. 8 classes on another day (S3, mean of 6 days): 38.4 / 35.9%
  (sides x el) and 33.9 / 33.0% (cone) vs 37.5 / 33.8% pooled - no gain. Cone: 4.3 signals on average (1-7).
- GPS only (same script): 8 classes S3 23.3% (LC29H) / 28.0% (Pixel) vs 37.5 / 33.8% with all systems. Room
  13.11 and 14.11 at nearly the same sidereal time, 15.11 ~6.5 h apart: test 14.11 <- 13.11 42.5 / 31.7%,
  <- 15.11 46.7 / 40.0% (LC29H / Pixel); no advantage of the same sidereal time (also with GPS only).
- Plain DTW on the 1 Hz z-scores of all signals (`scripts/sensing/gestures/gestures_dtw_1hz.py`): pairs within a recording
  79.0% (LC29H) / 84.6% (Pixel) with the mean distance to all templates (1-NN 75.0 / 82.9%); 8 classes on another
  day (S3, signals matched by name) 9.3% / 15.2% - chance level.
- Ablation of the reconstructed GPSense (`scripts/sensing/gestures/gpsense_ablation.py --k 10 --kd 5`, pairs within a
  recording, mean over 24 pairs): base 53.9 / 55.5% (LC29H / Pixel); (a) all systems 55.3 / 55.9; (b) whole sky
  54.6 / 56.8; (c) every signal 55.4 / 56.2; (d) 5 templates per class 57.7 / 58.9; all together 56.5 / 58.0. Pooled
  shares all within 52-55% with CI touching 50%. No single step keeps the method at chance; the input (a few
  interpolated waveforms) does. Thesis: ch. 6.4.3 "Ablation" paragraph, appendix `tab:app_ablation`.

## 2026-12-05: counting in the garden - time control for the "mean of three signals" classifier

Used in: chapter 6, `tab:sens_counting` (row "Mean of three signals"). Script: `scripts/sensing/counting/time_control_mean_counting.py`
(events and rests prepared by `counting_csi.przygotuj`, session `b2`; run with `INZ_ROOT` set to the author's layout). Outputs:
`results/sensing/counting_mean_signals/time_control_mean_counting.{csv,txt}`.
Thesis: the row "Mean of three signals" of `tab:sens_counting` now gives the mean3 values below.

- Finding: the 70% / 60% of the entry 2026-10-24 (`counting_all_signals_garden.py`) do NOT come from the mean of three signals. That
  classifier uses the vector of the C/N0 changes of all signals present in >= 80% of events (NaN -> 0, unscaled).
  Reproduced exactly: 70% (7/10) LC29H, 60% (6/10) Pixel.
- Classifier as described in the thesis (one feature = mean change of the 3 signals with the largest drop, chosen
  again in every leave-one-out fold, nearest centroid): LC29H 40% (4/10, Wilson 17-69%, p 0.77), Pixel 50% (5/10,
  24-76%, p 0.61). Time control (rests, labels from `etap`, 3 signals chosen on all events): 56% (5/9, 27-81%) and
  67% (6/9, 35-88%).
- Time control of the quick_b2 classifier: 67% (6/9, 35-88%) LC29H, 56% (5/9, 27-81%) Pixel.
- Chance 50%; permutation p from 2000 label shuffles. None of the results is significant.
