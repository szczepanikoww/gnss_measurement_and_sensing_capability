# GNSS measurement and sensing capability

Data, analysis code and results of the engineering thesis on the positioning accuracy and sensing capability of two
low-cost GNSS receivers. Both receivers recorded at the same time:

- **Quectel LC29H(DA)**, a dual-band module on a HAT for a Raspberry Pi 3 Model B+. I logged its raw output and also
  used its built-in RTK with ASG-EUPOS corrections.
- **Google Pixel 8 Pro**, a smartphone. Raw measurements were logged with the GnssLogger app (GnssMeasurement API).

Both were mounted on one lighting stand, about 0.28 m apart. I did not have a geodetic antenna, a surveyed point or a
second receiver for a base station, so every reference used here comes from ASG-EUPOS or from the LC29H itself
(see `measurement_accuracy/reference/reference.md`).

The work had three goals, and the repository follows them:

| Path | Content |
|---|---|
| `measurement_accuracy/` | goal 1 data: positioning accuracy outdoors (urban Krakow, open sky) |
| `indoor_measurements/` | goal 2 data: signal reception and positioning inside a building |
| `sensing/` | goal 3 data: sensing people with GNSS signals (presence, people counting, gestures, breathing) |
| `results/` | figures, tables and summaries for every method, split by goal, method and device ([`results/README.md`](results/README.md)) |
| `scripts/` | recording and analysis code, grouped by goal ([`scripts/README.md`](scripts/README.md)) |
| [`methods.md`](methods.md) | every method and its main result; its section numbers are used throughout `results/` |
| [`SPLITS.md`](SPLITS.md) | for every result: which data the model was trained on and which data it was tested on |
| [`LOG.md`](LOG.md) | project log: every recording session (setup, Pixel warm-up, problems) and the source of every number that is not written to a file by a script |

## Where to start

- **Main numbers:** `methods.md`, then `results/<goal>/<method>/<device>/results.txt`.
- **A recording:** the sections below describe the folder layout of each goal; `LOG.md`, part A, describes how and
  when each session was recorded.
- **Re-running an analysis:** `python scripts/run.py <script>`; `scripts/README.md` lists every script, the result
  it produced and the input data it expects.


## Things to know before using the data

**Time.** The LC29H logs and RTKLIB `.pos` files use GPS time. GPS time = UTC + 18 s. The Pixel log file names
(`gnss_log_YYYY_MM_DD_HH_MM_SS.txt`) use the phone's local time: UTC+2 until 25.10.2026 and UTC+1 after that. The
timestamps inside the Pixel logs are fine; only the file names are in local time.

**Split zip files.** GitHub does not accept files over 100 MB, so some archives are split into 95 MB parts
(`.zip.001`, `.zip.002`, ...). Join the parts before unpacking. On Windows:

```
copy /b krakow_<date>_raw.zip.001+krakow_<date>_raw.zip.002+krakow_<date>_raw.zip.003 krakow_<date>_raw.zip
```

On Linux or macOS use `cat krakow_<date>_raw.zip.0* > krakow_<date>_raw.zip`. 7-Zip can also open the `.001` file
directly.

**ASG-EUPOS data.** The files in `base_station_asg_eupos/` and `indoor_measurements/ephemeris/` were downloaded
from ASG-EUPOS (POZGEO D, VRS) with my account. Source: ASG-EUPOS, Head Office of Geodesy and Cartography (GUGiK).
The ASG-EUPOS office confirmed that data downloaded from the system may be published if the source is given. No
login data is stored anywhere in the repository.

**Polish file names.** In `sensing/` the files `fazy.csv`, `zdarzenia.csv` and `protokol.txt` kept their Polish
names because my scripts read them under those names. They are described below.


## measurement_accuracy/

Outdoor sessions where both devices recorded at the same time. In Krakow the LC29H ran live RTK with corrections
from the ASG-EUPOS VRS (mountpoint `RTN4G_VRS_RTCM32`). Data from the receiver itself, RTKLIB post-processing (PPK
and SPP) and the phone's own position fix are kept separately.

```
measurement_accuracy/
├── krakow_urban/
│   ├── 2026-10-05/             ~6 h session
│   │   ├── lc29h/
│   │   │   ├── rtk_live/       gga.csv and rtk_DDMM.pos: live RTK position from the receiver
│   │   │   ├── rtklib_ppk/     ppk_lc29h_DDMM.pos, ppk_lc29h_l1e1_DDMM.pos: PPK in RTKLIB against the VRS base
│   │   │   │                   (scripts/measurement_accuracy/ppk_rtklib.ps1, 03.12); ppk_f9p_251.pos: older run, superseded
│   │   │   └── rtklib_spp/     spp_cn0_mask_40.pos, spp_no_cn0_mask.pos: SPP in RTKLIB with / without the C/N0
│   │   │                       mask of 40 dB-Hz (06.10: only with the mask)
│   │   ├── pixel/
│   │   │   ├── chipset_fix/    fw_DDMM.pos: position computed by the phone
│   │   │   ├── rtklib_ppk/     ppk_pixel_mask35_DDMM.pos, ppk_pixel_float_mask25/_nomask_DDMM.pos (03.12);
│   │   │   │                   ppk_px35_DDMM.pos, ppk_px40_DDMM.pos: older runs, superseded
│   │   │   └── rtklib_spp/     spp35_DDMM.pos, spp40_DDMM.pos
│   │   └── raw/                krakow_<date>_raw.zip.001-003: raw logs (split zip)
│   └── 2026-10-06/             ~5 h session, same layout
├── open_sky_swietokrzyskie/
│   ├── 2026-10-03/             open sky, about 1 h
│   │   ├── lc29h/
│   │   │   ├── raw/            raw.bin (receiver output), raw_f3_251.obs / .nav (RINEX)
│   │   │   ├── rtk_live/
│   │   │   └── rtklib_ppk/
│   │   └── pixel/
│   │       ├── raw/            GnssLogger .txt, .26o (RINEX), .nmea and pixel_0310.obs
│   │       ├── chipset_fix/
│   │       ├── rtklib_ppk/
│   │       └── rtklib_spp/
│   └── 2026-10-04/             open sky, 5 h, layout as 03.10 (no SPP, no .nmea); second open-sky
│                               session, live RTK kept a wrong Fix for ~2 h
├── base_station_asg_eupos/     zipped VRS / base RINEX from ASG-EUPOS, one zip per session
├── config/                     RTKLIB configuration files (rnx2rtkp, RTKLIB EX 2.5.1)
└── reference/reference.md      reference coordinates and how they were obtained
```

The `.pos` files are standard RTKLIB solution files: time, latitude, longitude, height, quality flag (1 = Fix,
2 = Float, 5 = single), number of satellites and standard deviations. `config/` has every RTKLIB config I used,
including a few from test runs. In `spp_no_cn0_mask.pos` (05.10) the time is written as GPS week and seconds of
the week instead of date and time.

`open_sky_swietokrzyskie/2026-10-04/lc29h/rtk_live/session.log` is the summary printed by the NTRIP client at the
end of the 04.10 recording (in Polish). It is the evidence for the wrong-Fix explanation: `rozlaczenia : 0` = no
NTRIP disconnection during the session, `rozklad quality` = share of SPP / Fix / Float epochs, `age of
differential` = age of the corrections (up to 120 s during the break). The VRS station ID is in `gga.csv`
(column `stacja`: 1468 in every epoch with corrections, empty in the SPP epochs).

There was no surveyed point. In Krakow the reference is the median of the LC29H RTK Fix positions from both days.
For the open-sky sessions it is the median of the LC29H Fix positions of the same session (04.10: before the break
in the corrections at 11:18 UTC), so for the LC29H those numbers show precision rather than accuracy. Details are in
`reference/reference.md`.


## indoor_measurements/

One series recorded on 2026-10-03 in a house. Both devices stood on the stand first outside (reference) and then in
three places inside.

```
indoor_measurements/
├── outdoor_reference/          lc29h/positions, pixel/positions: solutions from outside, before going in
├── room_1_2m_from_window/      room, 1.2 m from the window (window closed, open, and a control part)
├── inner_room_5m_from_window/  room deeper in the house, about 5 m from the nearest window
├── basement/
│   (each of the three indoor places)
│   ├── lc29h/raw/              raw.bin, raw_f3_251.obs / .nav
│   ├── lc29h/positions/        SPP solutions from RTKLIB + gga.csv (position reported by the receiver)
│   ├── pixel/raw/              GnssLogger .txt, .26o, .nmea
│   └── pixel/positions/
├── config/                     spp_bez.conf (no C/N0 mask), spp_snr30/35/40.conf
└── ephemeris/                  broadcast ephemeris used for SPP (zip)
```

The position files are named `<place>_<device>_m<elevation mask>_<bez|snr>.pos`. The place codes are Polish
abbreviations: `pok_zamk` / `pok_otw` / `pok_kontr` = room with the window closed / open / control, `glab` = inner
room, `piw` = basement, `ref` = outside. `bez` means no C/N0 mask and `snr` means the C/N0 mask was on (40 dB-Hz for
the LC29H, 35 dB-Hz for the Pixel). Elevation masks are 10, 20 and 30 degrees.

`gga.csv` has one row per GGA sentence: `t_rel_s` (seconds from the start), `utc`, `quality`, `numsv`, `hdop`,
`age_s`, `stacja` (base station ID, empty here), `lat` / `ns`, `lon` / `ew` (NMEA format, degrees and minutes) and
`alt_m`. In the room file `t_rel_s` counts from the start of the recording; the inner room and basement files were
extracted later from the NMEA sentences in `raw.bin`, so there `t_rel_s` counts from the first GGA sentence. Checked
on the room session: all other columns are identical, `t_rel_s` differs by at most 0.3 s.


## sensing/

Recordings where a person stood or sat in front of the antennas (about 1 m for gestures, closer for breathing)
and did something on cue. Most recording folders look like this:

```
<recording>/
├── lc29h/          raw.bin + RINEX observations (raw_f3_251.obs, or raw_f3_ex.obs in two breathing sessions)
├── pixel/          GnssLogger log(s) gnss_log_*.txt
├── protokol.txt    the recording protocol: stages, how long each took, what the person was told to do
├── zdarzenia.csv   one row per stage: start and end time (UTC and GPS)
└── fazy.csv        one row per cue inside a stage (e.g. every single squat), time in UTC and GPS
```

Sessions:

| Folder | Date | Place |
|---|---|---|
| `room_session_1` | 2026-10-17 | room |
| `room_session_breathing_only` | 2026-11-01 | room |
| `room_session_2` | 2026-11-13 | room |
| `room_session_3` | 2026-11-14 | room |
| `room_session_4` | 2026-11-15 | room |
| `outdoor_session_1` | 2026-10-24 | garden |
| `outdoor_session_2` | 2026-11-14 | garden |
| `outdoor_session_3` | 2026-11-15 | garden |

`room_session_breathing_only` is a single recording, so its files sit directly in the session folder. The other
sessions contain these recordings:

- `gestures_wave_left_right`: wave with the left / right arm
- `gestures_arm_knee`: raise an arm / raise a knee
- `gestures_squat_stand_up`: squat / stand up
- `gestures_turn_walk`: turn around / walk
- `breathing`, `breathing_7_5_per_min`: paced breathing, longer stages
- `breathing_90s_stages`: paced breathing at 7.5 and 6 breaths per minute in 90 s stages, with background stages
  before and after. On 15.11 it was recorded twice, in the morning and in the afternoon.
- `presence_distance_and_duration` (`room_session_1`): a person stands in front of the antennas at 1.0 m and at
  1.5 m (30 s each), then at 1.0 m for 10, 5, 3 and 1 s; negative control: the person stands to the side
- `people_counting_1_2_3_persons` (`room_session_1`): 1, 2 or 3 people in front of the antennas, in blocks
- `people_counting_1_2_persons` (`outdoor_session_1`): 1 or 2 people, in random order
- `empty_garden_reference` (`outdoor_session_1`): nobody within 5 m of the stand, used as an open-sky reference

The presence and people-counting recordings have no `fazy.csv` (each stage in `zdarzenia.csv` is one event), and
their `lc29h/` folder has only `raw.bin`. `empty_garden_reference` has only the raw logs.

On 17.10 the gesture classes were recorded in blocks; the exact order of cues in every recording is in `fazy.csv`.
The stage names and instructions in `protokol.txt` are in Polish, since that is what the person heard during the
recording, e.g. `MACHNIJ_LEWA` = wave with the left arm, `STOJ_G` = stand still, `PUSTKA` = nobody in front of the
antennas.

**Erratum: breathing recordings, posture and distance.** In all breathing recordings (listed below), `protokol.txt` says
`STOJ` / `STAN na tasmie 40 cm przed antenami` (stand 40 cm in front of the antennas). That is what the recording
program `pilot.py` showed on the screen, because its texts were never changed for these protocols, and the files are
kept exactly as written during the recording. In reality the person **sat on a chair facing the antennas, sternum
50 cm from the antennas, antennas at 75 cm**:

- `room_session_1/breathing_7_5_per_min`
- `outdoor_session_1/breathing`
- `outdoor_session_2/breathing_90s_stages`
- `outdoor_session_3/breathing_90s_stages_morning`, `outdoor_session_3/breathing_90s_stages_afternoon`
- `room_session_2/breathing`
- `room_session_3/breathing_90s_stages`
- `room_session_4/breathing_90s_stages_morning`, `room_session_4/breathing_90s_stages_afternoon`
- `room_session_breathing_only`

The first line of each `protokol.txt` (`wersja pilot.py: …`) gives the version of `pilot.py` that ran the
recording: 2.3 (24.10, 01.11, 13.11), 2.5 (garden, 14.11) or 2.6 (room 14.11, 15.11). The 17.10 recordings and
`outdoor_session_1/people_counting_1_2_persons` have no version line. When the recordings were copied into this
repository, the header lines written by `pilot.py` (`protokol: …`, `parametry: …` with the random seed `ziarno`,
`start (UTC): …`, `czas protokolu: …`) were removed from 38 of the 41 `protokol.txt` files; only
`room_session_1/presence_distance_and_duration`, `room_session_1/people_counting_1_2_3_persons` and
`outdoor_session_1/people_counting_1_2_persons` keep them. The complete original files are kept by the author.
More about every session is in `LOG.md`.

**Antenna-to-person axis.** Direction from the antennas towards the person. The stand was in the same place in all
sessions of a given site.

| Sessions | Site | Axis |
|---|---|---|
| `room_session_1` … `room_session_4`, `room_session_breathing_only` | room, window side | 225° (SW), measured with a phone compass |
| `outdoor_session_1` … `outdoor_session_3` | garden | 240° (SW), measured with a phone compass |


## results/ and scripts/

Results are organised like the methods of the thesis: goal, then method, then device
(`results/<goal>/<method>/<device>/`). Each device folder has a `results.txt` with the main numbers and the sources
of its files, the figures (PNG) and the numbers (CSV). `results/README.md` maps every folder to its section of
`methods.md`; `results/sensing/additional_analyses/` and `results/sensing/upsampling_methods/` have their own README.

The scripts are grouped in the same way (`scripts/measurement_accuracy/`, `scripts/indoor_measurements/`,
`scripts/sensing/<task>/`, plus `common/`, `recording/`, `figures/` and `diagnostics/`) and are started through the
launcher `scripts/run.py`. `scripts/README.md` describes every script, says which result it produced and explains the
input data layout the analysis scripts expect.

Confidence intervals are 95%: moving-block bootstrap for goal 1, Wilson for accuracies and Hanley-McNeil for AUC.
For goal 3 they assume that repetitions within one session are independent, so they are nominal.
