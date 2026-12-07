# Methods and main results

This file describes every method used in the thesis and its main result. The section numbers are the ones used in
`results/README.md` and in the `results.txt` files. Numbers with confidence intervals, figures and CSV files are in
`results/<goal>/<method>/<device>/`.

Receivers: Quectel LC29H(DA) on a Raspberry Pi 3 Model B+ and Google Pixel 8 Pro (GnssLogger). Both stood on one
lighting stand, about 0.28 m apart, and recorded at the same time. All data are 1 Hz.

## 1. Positioning accuracy

### 1.1. LC29H with corrections from ASG-EUPOS (live RTK)

- The LC29H receives corrections from ASG-EUPOS over NTRIP. RTK works only with the virtual reference station
  (VRS, mountpoint `RTN4G_VRS_RTCM32`, port 8080), which combines the nearest physical stations. With the physical
  station KRA1 the module never reaches RTK.
- A single NTRIP client on the Raspberry Pi owns the serial port (`/dev/serial0`, 115200 baud): it writes the
  corrections to the module, saves the whole output stream to `raw.bin` and sends a GGA sentence to the caster every
  10 s. The RTKLIB tool `str2str` could not be used, because it took bytes from the same port.
- Open sky (03.10) agrees with the accuracy declared by ASG-EUPOS:
  - half of the epochs are within 1 cm,
  - 95% within 3 cm,
  - all Fix epochs are below 10 cm.
- Next to buildings (Krakow, 05.10 and 06.10) there is a Fix only 24% / 42% of the time and some of the Fixes
  are wrong:
  - median of the Fix epochs 5.9 cm (05.10) and 8.4 cm (06.10),
  - but 95% of them only within 4.9 m and 1.5 m,
  - the Fix status alone does not guarantee centimetres.
- After a break in the corrections the module can return to a wrong Fix and keep it for about 2 h: on 04.10
  (open sky, data in `measurement_accuracy/open_sky_swietokrzyskie/2026-10-04/`) the receiver fell back to SPP six
  times between 11:18 and 11:49 UTC (444 s), then returned to Fix shifted by 1.4-1.9 m horizontally and about
  1.9 m vertically until the end of the session. The VRS station ID did not change and the NTRIP connection was
  never lost, so the cause is wrong integer ambiguities. 04.10 is the second open-sky session of the accuracy
  table (reference = median of the Fix epochs before the break, 11:18 UTC).
- For comparison, the Pixel position computed by the phone is never below 10 cm:
  - open sky 1.1 m (median),
  - next to buildings 2.4 m (05.10) and 2.7 m (06.10).

### 1.2. LC29H and Pixel 8 Pro in RTKLIB

RTKLIB EX 2.5.1 (rtklibexplorer): https://github.com/rtklibexplorer/RTKLIB/releases/tag/v2.5.1

- The raw measurements of both receivers were processed in two ways:
  - **SPP** - without corrections,
  - **PPK** - after the session, with the VRS RINEX files ordered from ASG-EUPOS (POZGEO D).
- Next to buildings RTKLIB is much worse than the software in the receivers. Signals reflected from buildings
  shift the position by up to about 60 m; the receiver firmware rejects them, RTKLIB does not.
- **PPK** - `scripts/measurement_accuracy/ppk_rtklib.ps1`, details and full table in
  `results/measurement_accuracy/rtklib_ppk/README.md`. The base signal codes must be selected per base file
  (`misc-rnxopt2`): the 03.10 and 06.10 VRS files use GPS L5Q / Galileo L1C, L5Q / BeiDou L5P, the 05.10 file the X
  codes; a wrong selection silently drops Galileo of the base. Earlier runs made without this selection are kept
  in `results/measurement_accuracy/rtklib_ppk/superseded/` and are not used.
- **PPK of the LC29H:**
  - open sky (03.10): Fix 89% (live RTK 97%), H50 of all epochs 1.3 cm, 99.8% of the Fixes below 10 cm,
  - Krakow: Fix 28% (05.10) and 8% (06.10); H50 of the Fix epochs 8.6 cm and 4.8 m - weaker than live RTK,
    especially on 06.10,
  - control with GPS L1 + Galileo E1 only (no L5, no BeiDou): worse everywhere (03.10 Fix 34%, no Fix below 10 cm).
- **Pixel in RTKLIB:**
  - PPK with fix-and-hold, mask 35: Fixes are wrong (none below 10 cm); H50 0.26 m (03.10), 14 m and 47 m (Krakow),
  - float (no ambiguity resolution), mask 25 or none: 0.78-0.95 m under open sky (CI overlaps the phone's 1.10 m),
    about 55-57 m in Krakow; a lower C/N0 mask lets more reflected signals in.
- Single jumps of hundreds of metres make the mean and RMS meaningless, so the results are given as percentiles
  (**H50 / H95** = median and 95th percentile of the horizontal error), with 95% confidence intervals from a
  moving-block bootstrap with **900 s blocks** (wrong-Fix episodes last 7-15 min; 60 s blocks gave too narrow
  intervals), 500 resamples. The mean is not reported. The accuracy table of the real-time solutions is in
  `results/measurement_accuracy/receiver_positioning/accuracy_table/`.
- The Pixel chipset fix is trimmed to the session window of the LC29H (03.10: the phone log started about 7 min
  earlier, 3900 -> 3490 epochs) and duplicated time stamps are removed.
- Reference points (no surveyed point was available): Krakow - median of the LC29H live RTK Fix epochs of both
  days (ground truth); open sky - median of the LC29H Fix epochs of the same session, so for the LC29H the open sky
  numbers describe precision, not accuracy. See `measurement_accuracy/reference/reference.md`.

## 2. Signal inside the building

### 2.1. Measurement conditions and attenuation

- One series (03.10) in three places of a house, both receivers at the same time:
  1. room, 1.2 m from the window,
  2. inner room, 5 m from the nearest window,
  3. basement.
- Attenuation = drop of C/N0 against the outdoor curve C/N0(elevation) of the same signal type.
- Results (median, LC29H / Pixel):
  - room: 15 / 17 dB,
  - basement: 21 / 19 dB - in the room and the basement both receivers agree (within 2 dB),
  - inner room: 8 / 15 dB - here they differ. The median of the LC29H mixes two groups: about 0 dB below 20 deg of
    elevation and 28 dB above 40 deg.
- **Attenuation is a lower bound.** It can only be computed on signals that are still tracked; signals attenuated
  below the tracking threshold disappear and do not enter the median. This is why the inner room looks better than
  the room by the window. Share of satellites lost relative to outdoors (per 1 s epoch):

  | Place | LC29H satellites (signals) | Pixel code lock satellites (signals) |
  |---|---:|---:|
  | room 1.2 m from window | 19% (24%) | 41% (48%) |
  | inner room 5 m | 40% (46%) | 69% (70%) |
  | basement | 46% (55%) | 58% (67%) |

- The LC29H tracks **40 -> 33 -> 24 -> 22 satellites** (outside, room, inner room, basement).
- Inside, the Pixel also reports weak satellites it does not track (basement: 31 with C/N0 > 0, but only 10 with
  code lock), so for the Pixel only the code-lock count is comparable: 23 -> 13 -> 7 -> 10.
- The attenuation of the lost satellites cannot be estimated: the LC29H GSV sentences list only tracked satellites.

### 2.2. Positioning inside the building

- **RTKLIB** (SPP): 6-13 m.
- **Firmware** looks stable (< 2 m), but in the same place it moves by 4-7 m between measurements.
- A C/N0 mask rejects all epochs inside, and RTK does not work.
- The **Pixel** needs a long warm-up inside:
  - after 11 min it has 17 signals,
  - after 2.5 h it has 49 signals.
- It also reports many weak satellites that it does not actually track.

## 3. Presence and people counting

These experiments are only a side result: there were too few recordings to check people counting properly.

### 3.1. Presence detection

**Conditions.** Recordings only in the room (window closed). The person stood in front of the antennas at
different distances (1 m, 1.5 m) or passed in front of them for a short time (1, 3, 5, 10 s). 6 events per stage.

**Method.** The 3 signals that drop most when a person stands in front of the antennas are chosen; the person is
detected when their mean drops below a threshold taken from the empty room (5% false alarms). Only signals that are
stable in the empty room are used - in the first version signals that faded by themselves inflated the result
(1.5 m: 0.99 before, 0.61 after removing them).

**Results (AUC):**
- short passes of 3-5 s are clearly visible on both receivers (0.96-0.99),
- a person standing 1 m from the antennas is visible, but less: LC29H 0.82, Pixel 0.92,
- a person standing 1.5 m from the antennas is not detected: LC29H 0.61, Pixel 0.31.

**Why AUC < 0.5 at 1.5 m (Pixel 0.31).** With 6 events an AUC this low occurs by chance in 17% of random
background draws, and both confidence intervals include 0.5 (Hanley-McNeil 0.12-0.51; non-overlapping background
0.07-0.59). C/N0 rises slightly during the events (median +1.3 dB vs +0.2 dB in the background): the person
reflects the signal rather than blocking it. The low value comes in practice from one signal (GAL 7). There are no
fades, so it is not an artefact of the fade rule. Conclusion: a person at 1.5 m is not detected.

### 3.2. People counting

**Recordings:**
1. room: 1, 2 or 3 persons in front of the antennas, recorded in blocks,
2. outdoors: 1 or 2 persons, in random order.

**Method 1 - mean of 3 signals** (as in presence detection): it shows that somebody is there, but not how many
persons - neither in the room nor outdoors. Outdoors (1 vs 2 persons, the 3 signals chosen again in every
leave-one-out fold): LC29H 40% (4/10), Pixel 50% (5/10), chance 50%; time control 56% / 67%.

**Method 2 - every signal as a WiFi CSI subcarrier.** L1 and L5 are separate subcarriers; the classifier uses all
signals at once.

| Conditions | LC29H | Pixel |
|---|---:|---:|
| outdoors, 1 vs 2 persons | 80% | 90% |
| room, 1/2/3 persons | 53% | 60% |

Time control (the same classifier on the rest periods between the events, labelled by stage): outdoors 56% / 78%,
room 7% / 0% (chance 50% and 33%).

**Limits.** Only 10-15 events. The two receivers stand next to each other but do not see a common pattern
(correlation about 0). Most likely the classifier learns the reflections of one particular arrangement of persons,
not the number of persons. The GPSense reimplementation gives chance results (room 40-47%, outdoors 40-60%).

## 4. Gestures

8 gestures in 4 recordings of two classes each: wave left / wave right, arm up / knee up, squat / stand up, turn /
walk. From 24.10 the classes inside a recording were cued in random order. On 17.10 (room) they were recorded in
blocks, so the classes differ also by time; this session is **excluded** from the gesture results. (Check: the
same movement from the first and the last block of 17.10, 12-15 min apart, is told apart in 64-80% of the
repetitions; `results/sensing/additional_analyses/`.)

**How the results are scored.** With 8 classes a model can recognise the recording (time of day, satellites in the
sky, C/N0 level) instead of the gesture: knowing the recording leaves two classes and gives up to 50% accuracy for
free. Therefore:
- **main result = pairs within one recording** (chance 50%): the repetitions of each class are split alternately
  into halves A and B, the model is trained on one half and tested on the other, both ways. Both classes come from
  the same recording, so only the movement differs. A level control (C/N0 level instead of its change) is reported
  next to each result;
- **8 classes only on a day that was not used for training** (chance 12.5%): S1 = trained on the same place,
  other days; S3 = trained on all other sessions. 17.10 is not used for training either.

Sessions: outdoor 24.10, 14.11, 15.11; room 13.11, 14.11, 15.11. 95% Wilson confidence intervals, permutation
tests, Bonferroni correction.

### 4.1. Gestures with signals as subcarriers (as WiFi CSI)

**Method.** Each signal (satellite x band) is treated as a separate WiFi CSI subcarrier; the classifier gets the
changes of all signals at once.

**Pairs within one recording** (mean of 6 sessions; LC29H / Pixel):
- outdoor 68% / 79%, room 68% / 79%,
- squat / stand up 86% and turn / walk 81% on average; wave left / right 62% and arm up / knee up 65% are mostly
  not significant,
- significant after Bonferroni: 7 of 24 pairs (LC29H) and 13 of 24 (Pixel).
- In the room the level control for squat / stand up is high (70-93%): part of that result is the change of body
  height, not the movement itself.

**8 classes on another day** (S3, LC29H / Pixel): mean over the 6 test days 37.5% (95% t-interval 24.1-51.0%) /
33.8% (24.8-42.9%); room 36-48% / 27-42%, outdoor 15-51% / 22-45%; significant on 2 of 6 days for each receiver.
The result comes mainly from squat and stand up.

**Within one day (outdoor 24.10), each class vs the other classes:** squat / stand up AUC 0.99, walk about 0.9,
hand waves and arm / knee 0.65-0.87. Turn: AUC 0.34 on the LC29H - **why AUC < 0.5:** the value is below the
permutation null, but only in one direction of the cross-validation (round 1 -> 2: 0.15, round 2 -> 1: 0.52). The
turn leaves no repeatable trace (repeatability between rounds +0.07, walk +0.58; no candidate signal shows a
response), and the "turn" pattern learned on one round is mostly noise plus a part of walking, so on the other round
walking scores higher than turning. It is not inverted information - the turn is not detected.

**Limits.** Every day different satellites react to the same gesture (different satellite - body - antenna
geometry), so a pattern learned on one day does not fit the next: similarity of the same gesture between days is
0-0.3, within one day 0.5-0.9. Hand waves at 1 Hz and C/N0 alone are below the noise (no signal reacts).

### 4.2. Gestures with GPSense (reimplementation from the paper description)

**Method.** The GPSense code is not public, so the pipeline was reimplemented from the paper (Dong et al.,
MobiCom 2024):
1. C/N0 + carrier phase,
2. cubic-spline interpolation to 25 Hz,
3. sky divided into sectors,
4. in each sector the signal with the largest variability,
5. template matching.

Our data are 1 Hz. The paper uses 25 Hz receivers (97.6% for 8 activities); its smartphone test (Google Pixel 4,
1 Hz interpolated to 25 Hz, the same 8 activities) reached **92.75% - this is the result to compare with**.

**Results:**
- pairs within one recording: 53-58% on average (chance 50%); significant in 1 of 24 pairs per receiver,
- 8 classes on another day: 8-18%, chance level (12.5%) on every day (mean over 6 days 11.4% / 12.1%),
- ablation (pairs within a recording, LC29H / Pixel): base 53.9% / 55.5%; all systems, whole sky, every signal or
  5 templates per class instead of one give 54.6-58.9%, all changes together 56.5% / 58.0% - no single step keeps
  the method at chance level,
- the first step of GPSense (which side of the body moved, left / right) is right in 45-51% of the cases, i.e. at
  chance.

**Why it fails.** At 1 Hz and C/N0 in 1 dB steps the most variable signal of a sector is usually the noisiest one,
not the one that sees the gesture.

**Further analysis (own variant, "best sectors").** When the mean of a sector with weights is used instead of a
single signal, the pairs within one recording reach 79-89% on average (squat / stand up 96%), but 8 classes on
another day stay at 9-41%.

## 5. Breathing

Paced breathing (metronome 7.5 and 6 breaths/min), with stages without paced breathing as a control. On 24.10,
01.11 and 13.11 the stages were 400 s long, in a fixed order (7.5 /min, free breathing, 6 /min, 60 s breaks); on
14.11 and 15.11 they were 90 s long and interleaved. The person was **seated, 50 cm** (chest) from the antennas,
antennas at 75 cm, in all sessions. Sessions: outdoor 24.10, 14.11, 15.11 (x2); room 01.11, 13.11, 14.11,
15.11 (x2).

### 5.1. GPSense (reimplementation) with periodicity-based signal selection

- The GPSense pipeline as described in the paper (2 most variable signals, peak counting; M0) does not detect
  breathing: the most variable signals are the ones that fluctuate by themselves, and the counted peaks are noise.
  Hits 1-17%, error 4-6 breaths/min.
- Changed version: the 2 signals with the strongest **periodicity** in 0.08-0.45 Hz are chosen (highest periodogram
  peak / median power in the band), combined as in GPSense, and the rate is read from the **spectrum** of the
  combined waveform (M1) or after a narrow filter around that peak (M2). Everything is blind - the metronome rate is
  not used.
- Results M1 (hit = error <= 1 breath/min; LC29H / Pixel):

  | Place, window | Hits | Median error [/min] | Control (no paced breathing) |
  |---|---:|---:|---:|
  | outdoor, 60 s | 89% / 77% | 0.12 / 0.25 | 31% / 19% |
  | outdoor, whole stage | 100% / 100% | 0.08 / 0.08 | 36% / 42% |
  | room, 60 s | 75% / 67% | 0.25 / 0.69 | 26% / 30% |
  | room, whole stage | 88% / 94% | 0.08 / 0.09 | 22% / 50% |

- Mean error outdoors in 60 s windows: 0.59 /min on both receivers (GPSense paper: 0.57 /min outdoors).
- Control = windows without paced breathing scored against 7.5 and 6 /min (chance about 9%). For the whole
  stage it is the empty background cut into pieces as long as the stage (only the sessions with 90 s stages).
- M1 also finds a "rhythm" in the control: 19-31% of the 60 s windows and 22-50% of the whole-stage windows
  (44-94% if a hit at either rhythm counts). In the empty background the strongest periodicity lies mostly at the
  low edge of the band (4-8 /min in 69-79% of the control windows - slow drift of C/N0), where both metronome
  rates are. The M1 hit rate therefore overstates detection: against the whole-stage control it is significant
  only for the LC29H outdoors (p 0.006); Pixel outdoors p 0.17, room p 0.09 (LC29H) and 0.79 (Pixel).
- Conclusion: periodicity-based selection repairs the GPSense pipeline (1-17% -> 67-100% hits, error close to the
  paper), but on its own it does not separate breathing from background reliably. The main breathing result is
  5.2, which has no such bias.

### 5.2. Breathing rate from the summed spectrum of all signals

**Method.** Instead of choosing signals, periodicity is searched in all signals at once: the spectrum of every
signal is whitened against its noise and the spectra are summed; the peak in the breathing band is the breathing
rate. Nothing is learned, so the result does not depend on which satellites see the breathing on a given day.

**Results** (paced rhythm recovered without knowing it):

| Day | Stages |
|---|---:|
| 14.11 | 16/16 |
| 15.11 | 32/32 |

- Error 0.01-0.28 breaths/min, on both receivers, in the room and outdoors; when the rhythm changes, the result
  follows it.
- Control (empty background, windows as long as the stage, sessions with 90 s stages): 0-19% hits (LC29H 3% /
  0%, Pixel 14% / 19% outdoors / room), against 93-100% for the stages (Fisher p < 0.001).
- GPSense as described in the paper hits 2 of 32 stages of 15.11 (in 7 of them it selects no signal).
