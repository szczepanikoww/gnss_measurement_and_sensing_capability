# Train / test splits

For every result table: what the model (or the selection of signals / satellites) was fitted on, and what was
scored (goals 1 and 2 have no trained model; there the tables say which data the reference was taken from). Rules
were fixed before the results were seen. Sessions: `room_session_1` = 17.10.2026,
`room_session_2` = 13.11, `room_session_3` = 14.11, `room_session_4` = 15.11, `outdoor_session_1` = 24.10,
`outdoor_session_2` = 14.11, `outdoor_session_3` = 15.11.

## Goal 1 - positioning accuracy (`results/measurement_accuracy/`)

No model is trained. The only thing estimated from data is the reference point, and in two cases it comes from
the same epochs that are scored.

| Table / result | Reference (what is estimated, on which data) | What is scored | Notes |
|---|---|---|---|
| Krakow 05.10 and 06.10, all solutions (`accuracy_with_ci.csv`, `accuracy_krakow_both_days.csv`) | Ground truth = mean of the two daily medians of the LC29H live RTK Fix epochs (05.10 and 06.10) | Every epoch of both days (all epochs and Fix epochs only), both receivers, live RTK / chipset fix / RTKLIB PPK / RTKLIB SPP | The reference is taken from the same LC29H Fix epochs that are scored in the "LC29H live RTK, Fix epochs" rows, so it is not independent. Check (`receiver_positioning/lc29h/reference_cross_day.csv`): with the reference taken only from the **other** day, H50 changes 5.8 -> 8.0 cm (05.10) and 8.4 -> 8.5 cm (06.10), H95 by less than 3 cm. The two daily medians differ by 4.6 cm horizontally. For the Pixel and RTKLIB rows (errors of decimetres to metres) the choice of reference does not matter |
| Open sky 03.10 | Median of the LC29H live RTK Fix epochs of the same session | All epochs of the same session | Reference and scored epochs are the same data, so the LC29H numbers describe precision, not accuracy. Pixel numbers = error against that point; the 0.28 m antenna offset is not corrected |
| Wrong Fix 04.10 (`c1_false_fix_0410.png`) | Median of the Fix epochs before 11:18 UTC; compared with the 03.10 reference | Fix epochs after the break in corrections (after 11:49 UTC) | Example only; 04.10 is not in the accuracy tables |

## Goal 2 - signal inside the building (`results/indoor_measurements/`, series 03.10)

No model is trained. All places were recorded on the same evening with the same receivers: outside first, then
inside.

| Table / result | Reference (what is estimated, on which data) | What is scored | Notes |
|---|---|---|---|
| Attenuation (`attenuation.csv`) | Outdoor curve C/N0(elevation) per signal type, from the `outdoor_reference` segment | Every indoor epoch: drop of C/N0 against the outdoor curve at the same elevation | Reference and indoor data are different time segments. Only signals still tracked indoors enter, so the attenuation is a lower bound (see `lost_satellites.csv`) |
| Lost satellites (`lost_satellites.csv`) | Satellites / signals per epoch in `outdoor_reference` | Each indoor place | Pixel counted with code lock only |
| Indoor positioning (`spp_precision.csv`, `firmware_precision.csv`) | Mean position of the same segment | Every epoch of that segment | Precision (scatter around the segment mean), not accuracy: there is no surveyed point indoors |

## Gestures (`gestures_wave_left_right`, `gestures_arm_knee`, `gestures_squat_stand_up`, `gestures_turn_walk`)

Each recording holds exactly two classes (wave left / right, arm / knee, squat / stand up, turn / walk). From
24.10 on, the two classes are interleaved in random order. In `room_session_1` (17.10) the classes were recorded
in blocks, so a classifier can recognise the block (time) instead of the gesture; this session is excluded from
the main tables.

| Table / result | Training | Test | Notes |
|---|---|---|---|
| Pairs within one recording (`pairs_within_recording`) — **main result** | Same recording only. In each class the repetitions are ordered in time; odd ones = part A, even ones = part B. Train on A, test on B, and the other way round | Every repetition is tested exactly once, by the model trained on the other half of the same recording | Chance 50%. Recordings: `outdoor_session_1..3`, `room_session_2..4`; `room_session_1` only as a reference outside the table. Control: the same classifier on the C/N0 level before the gesture (if it also scores, the result is drift, not gesture). Permutation of test labels within each half (10 000×, model frozen), Wilson 95% CI, Bonferroni over 144 tests |
| 8 classes on an unseen day (`accuracy_8_classes`, `confusion_matrices`, `*_another_day.png`) | All four recordings of other days, never the tested day, never `room_session_1`. **S1′** = all other days of the same place (room or garden, also later days). **S3′** = all other days of both places | All four recordings of the tested day (8 classes) | Chance 12.5%. Test days: room 13.11, 14.11, 15.11; garden 24.10, 14.11, 15.11. Accuracy is split into "recording recognised" and "gesture recognised within the recording". Permutation of test labels (10 000×), Bonferroni over 72 tests |
| Within-day AUC, signal = subcarrier (`auc_within_day`) | Class characteristic (mean 5 s × satellites pattern) from recording round 1 | Round 2, and the other way round. AUC: gesture vs rest, gesture vs other gestures of the same recording | 17.10 and 24.10 (two rounds each). Level control as above; in `room_session_1` it is high (0.69–0.96), so its AUC vs other gestures is not interpretable except squat / stand up |
| Best-detecting satellite (`best_detecting_satellite`) | Satellite chosen on the odd repetitions of a class | Its response shown and scored on the even repetitions | Selection and evaluation never use the same repetitions |
| Effect size and class similarity between days (`b3_effect_size`, `b5_class_similarity`) | None (descriptive) | — | Ratio of the response to the 95th percentile of rest; cosine similarity of class patterns within a day and between days |
| AUC < 0.5 for turn (`turn_*`) | Same split as within-day AUC (round 1 ↔ round 2) | Both directions reported separately | Explanation in `results.txt` of `gestures_wifi_csi` |

## Presence detection (`sensing/room_session_1/presence_distance_and_duration`, 17.10.2026)

No model is trained. The only fitted elements are the signal choice and the threshold; both come from data
that is never scored.

| Table / result | "Training" (what is fitted, on which data) | Test (what is scored) | Notes |
|---|---|---|---|
| Mean of 3 signals (main) | Signals: present in >= 90% of background seconds; the M = 3 with the lowest median ΔC/N0 on the 8 **control** events (person standing in front, before the protocol). Threshold: 5th percentile of background pseudo-events (empty room, start and end of session, 5 s step) -> false-alarm rate ≈ 5% | Stages `negative` (side, 1 m), `dist10`, `dist15`, `time10/5/3/1`; n = 6 events per stage. AUC = P(event score < background score) | The control stage is used for signal selection and is **not** reported as a result. Background windows overlap (5 s step); the same background is used for the threshold and as the negative class of the AUC |
| "Satellite = subcarrier", S2 | No training: each signal gets its own threshold = 5th percentile of its background deltas | Same stages; score = share of signals below their own threshold | |
| "Satellite = subcarrier", S1 | Template = mean z-scored vector of the 8 control events (for a control event: the other 7, leave-one-out) | Same stages; score = cosine similarity to the template | |
| GPSense (reimplementation from the paper description) | One template per class taken from another pair (k-th other pair, K = 3); never the tested pair | Pair (window from event start, baseline 2 s before) vs window in the next segment | |
| AUC < 0.5 check | Same as the main row | Additionally: background re-cut into **non-overlapping** windows (step = event length); null distribution from 6 random background windows labelled as events (2000 draws) | |

Confidence intervals: Wilson (detections) and Hanley–McNeil (AUC); nominal, because events of one session are
treated as independent.

## People counting (`sensing/room_session_1/people_counting_1_2_3_persons`, 17.10.2026, N = 1/2/3 in blocks; `sensing/outdoor_session_1/people_counting_1_2_persons`, 24.10.2026, N = 1/2 in random order)

| Table / result | Training | Test | Notes |
|---|---|---|---|
| "Satellite = subcarrier" | Nearest-centroid classifier on the vector of linear amplitudes A/A0 of all signals present in >= 80% of events, features scaled by the spread of background pseudo-events. **Leave-one-event-out**: the class centroids are computed from all other events | The held-out event: (a) event level (median over the event), (b) 1 Hz level (every second of the event is a vector, majority vote) | Permutation test of class labels. **Time control**: the same classifier on rest periods labelled with the block they belong to (if it scores high, the result is block / time recognition, not counting). Background scaling uses the whole session background (not held out). n: room 15 events, garden 10 events |
| GPSense (reimplementation from the paper description) | Template per class = k-th **other** event of that class | Held-out event; window min(20 s, event + 2 s) | Time control: rest periods labelled with the preceding event |
| Mean of 3 signals | Signals present in >= 90% of background seconds. Event score: mean ΔC/N0 of the 3 signals with the lowest median ΔC/N0 on the **other** events (leave-one-event-out). Threshold: 5th percentile of background pseudo-events (false-alarm rate ≈ 5%). Number of people: nearest centroid on the vector of all signal deltas, leave-one-event-out | Each event scored once (detection vs background; 1 vs 2 vs 3 people) | The 3 signals used for the background threshold are chosen on all events, the tested one included (the event scores themselves are leave-one-out). Spearman / Kruskal–Wallis for score vs number of people; permutation test of the classifier (500×) |

## Breathing (recordings with metronome stages; room 01.11, 13.11, 14.11, 15.11 ×2; garden 24.10, 14.11, 15.11 ×2; room 17.10)

Most breathing results have **no training data at all** (blind estimation or a hypothesis test with a known
metronome rate); only the 4-class classifier is trained.

| Table / result | Training | Test | Notes |
|---|---|---|---|
| Rate estimated blind, combined spectrum — main result | None | Every metronome stage (7.5 and 6 breaths/min): whole stage (main), 60 s windows every 30 s. Hit = abs error <= 1 breath/min | Control: background and presence windows of the same session compared against pretended 7.5 and 6/min (chance level); for the whole stage, empty background cut into pieces as long as the stage |
| Periodicity-based satellite choice + spectrum (M1) | None. The 2 GPS/BDS signals with the strongest spectral peak are chosen **inside the scored window**, without using the metronome | Same windows as above | Control as above. Whole stage: empty background cut into pieces as long as the paced stage (90 s sessions only). M1 hits 19–31% of the 60 s and 22–50% of the whole-stage control windows (peaks at the low band edge), so its hit rate overstates detection; the combined spectrum (row above) is the main result |
| GPSense (reimplementation from the paper description), peak counting (M0) | None (2 sectors chosen blindly inside the window) | Same windows | |
| Known-rhythm test | None | One verdict per stage | Every session has a negative control (background) |
| "Satellite = subcarrier" | None (each signal tested separately) | Share of signals with p <= 0.05 | Controls = background stages |
| 4-class classifier: background / 7.5 / 6 / presence (13–15.11) | **Other sessions only — the tested session is never in training.** 13.11: room 01.11 -> room 13.11 (100 s windows, 50 s step). 14.11 and 15.11 (60 s windows, 30 s step, 10 s margin): **S1** = same place, earlier days only (room 14.11 <- room 01.11 + 13.11; garden 14.11 <- garden 24.10; room 15.11 <- room 01.11 + 13.11 + 14.11; garden 15.11 <- garden 24.10 + 14.11; the other 15.11 session of the same place is **not** in S1). **S3** = all sessions except the tested one (includes the other place and, for 15.11, the second session of the same day) | The whole tested session (all windows) | Main metric: balanced accuracy. Exact permutation test with class labels permuted **between test stages**; Bonferroni over 24 (14.11) / 48 (15.11) main tests. Variant A (raw features) is the main one; variant B centres features on the tested day's own start background (that background is then not scored). The room recording of 17.10 (`room_session_1/breathing_7_5_per_min`, one rhythm) is never in training |

Geometry of all breathing recordings with metronome stages: **sitting, chest 50 cm from the antennas, antennas at 75 cm**
(see the erratum in `README.md`: their `protokol.txt` shows the on-screen text "stand 40 cm"). This includes the room recording of 17.10 (`room_session_1/breathing_7_5_per_min`).
