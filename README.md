# GNSS measurement and sensing capability

This repository has the data and results from my engineering thesis. I compared two GNSS receivers:

- **Quectel LC29H(DA)**, a dual-band module on a HAT for a Raspberry Pi 3 Model B+. I logged its raw output and also
  used its built-in RTK with ASG-EUPOS corrections.
- **Google Pixel 8 Pro**, a smartphone. Raw measurements were logged with the GnssLogger app (GnssMeasurement API).

Both were mounted on one lighting stand, about 0.28 m apart. I did not have a geodetic antenna, a surveyed point or a
second receiver for a base station, so every reference used here comes from ASG-EUPOS or from the LC29H itself
(see `measurement_accuracy/reference/reference.md`).

The work had three parts, and the top-level folders follow them:

| Folder | What is inside |
|---|---|
| `measurement_accuracy/` | goal 1: positioning accuracy outdoors (urban Krakow, open sky) |
| `indoor_measurements/` | goal 2: signal reception and positioning inside a building |
| `sensing/` | goal 3: using GNSS signals to sense people (gestures, breathing) |
| `results/` | figures and tables for every method, split by device |
| `methods.md` | description of every method and its main result (section numbers used in `results/`) |

Analysis scripts are not in this repository.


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
from ASG-EUPOS (POZGEO D, VRS) with my account. I have not checked whether the ASG-EUPOS terms allow
redistributing them, so please don't share them outside this repository. No login data is stored anywhere in the
repository.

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
│   │   │   └── rtklib_ppk/     ppk_f9p_251.pos: PPK in RTKLIB against the VRS base
│   │   ├── pixel/
│   │   │   ├── chipset_fix/    fw_DDMM.pos: position computed by the phone
│   │   │   ├── rtklib_ppk/     ppk_px35_DDMM.pos, ppk_px40_DDMM.pos (C/N0 mask 35 / 40 dB-Hz)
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
│   └── 2026-10-04/             open sky, 5 h, layout as 03.10 (no SPP, no .nmea; rtk_live/session.log); live RTK kept a
│                               wrong Fix for ~2 h - not in the accuracy tables
├── base_station_asg_eupos/     zipped VRS / base RINEX from ASG-EUPOS, one zip per session
├── config/                     RTKLIB configuration files (rnx2rtkp, RTKLIB EX 2.5.1)
└── reference/reference.md      reference coordinates and how they were obtained
```

The `.pos` files are standard RTKLIB solution files: time, latitude, longitude, height, quality flag (1 = Fix,
2 = Float, 5 = single), number of satellites and standard deviations. `config/` has every RTKLIB config I used,
including a few from test runs.

There was no surveyed point. In Krakow the reference is the median of the LC29H RTK Fix positions from both days.
For the open sky session it is the median of the same session, so for the LC29H those numbers show precision rather
than accuracy. Details are in `reference/reference.md`.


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
│   ├── lc29h/positions/        SPP solutions from RTKLIB (+ gga.csv from the receiver in the room)
│   ├── pixel/raw/              GnssLogger .txt, .26o, .nmea
│   └── pixel/positions/
├── config/                     spp_bez.conf (no C/N0 mask), spp_snr30/35/40.conf
└── ephemeris/                  broadcast ephemeris used for SPP (zip)
```

The position files are named `<place>_<device>_m<elevation mask>_<bez|snr>.pos`. The place codes are Polish
abbreviations: `pok_zamk` / `pok_otw` / `pok_kontr` = room with the window closed / open / control, `glab` = inner
room, `piw` = basement, `ref` = outside. `bez` means no C/N0 mask and `snr` means the C/N0 mask was on (40 dB-Hz for
the LC29H, 35 dB-Hz for the Pixel). Elevation masks are 10, 20 and 30 degrees.


## sensing/

Recordings where a person stood or sat in front of the antennas (about 1 m for gestures, closer for breathing)
and did something on cue. Every recording folder looks the same:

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

On 17.10 the gesture classes were recorded in blocks; the exact order of cues in every recording is in `fazy.csv`.
The stage names and instructions in `protokol.txt` are in Polish, since that is what the person heard during the
recording, e.g. `MACHNIJ_LEWA` = wave with the left arm, `STOJ_G` = stand still, `PUSTKA` = nobody in front of the
antennas.

The presence and people-counting sessions are not included here.


## results/

Results are organised the same way as the methods in the thesis: goal, then method, then device.

```
results/
├── measurement_accuracy/
│   ├── receiver_positioning/   LC29H live RTK, Pixel chipset fix
│   ├── rtklib_ppk/
│   └── rtklib_spp/
├── indoor_measurements/
│   ├── attenuation/            C/N0 drop indoors, tracked satellites
│   └── indoor_positioning/     SPP and receiver position indoors
└── sensing/
    ├── presence/
    ├── counting_mean_signals/
    ├── counting_wifi_csi/
    ├── gestures_wifi_csi/      every signal treated like a WiFi CSI subcarrier
    ├── gestures_gpsense/       my reimplementation of GPSense (Dong et al., MobiCom 2024)
    ├── breathing_gpsense/
    └── breathing_rate/
        (each method)
        ├── lc29h/
        └── pixel/
```

Each device folder contains:

- `results.txt` with the main numbers, a list of the files and where they came from. Start with this file.
- PNG figures. A figure that shows both devices is copied into both folders.
- CSV files with the numbers for that device.

`results/README.md` lists which section of the thesis each folder belongs to. Some older figures still have Polish
labels (the breathing spectra from 15.11 and the people-counting figure); this is noted in their `results.txt`.

Confidence intervals are 95%: block bootstrap for goal 1, Wilson for accuracies and Hanley-McNeil for AUC. For
goal 3 they assume that repetitions within one session are independent, so treat them as rough.