# PPK in RTKLIB - goal 1 (current results, 03.12.2026)

Script `scripts/measurement_accuracy/ppk_rtklib.ps1` (runs), `scripts/measurement_accuracy/ppk_stats.py` (statistics -> `ppk_stats.csv`). Binary: RTKLIB EX
2.5.1 (rtklibexplorer), Windows release. Base: ASG-EUPOS VRS RINEX from POZGEO D. Kinematic mode, combined
forward/backward solution, elevation mask 15 deg. Solution files are in
`measurement_accuracy/<site>/<date>/<device>/rtklib_ppk/` (names in the script header).

| Run | Config | Purpose |
|---|---|---|
| `ppk_lc29h` | `ppk_lc29h.conf`, all systems, L1 + L5, fix-and-hold, C/N0 mask 40 | main LC29H PPK |
| `ppk_lc29h_l1e1` | `ppk_lc29h_l1e1.conf`, GPS L1 + Galileo E1 only | control: without L5 and BeiDou |
| `ppk_pixel_mask35` | `ppk_px35.conf`, fix-and-hold, C/N0 mask 35 | main Pixel PPK |
| `ppk_pixel_float_mask25` | `ppk_px_noar_snr25.conf`, no ambiguity resolution, mask 25 | control |
| `ppk_pixel_float_nomask` | `ppk_px_noar_snroff.conf`, no ambiguity resolution, no mask | control |

## Signal codes of the base (why the script appends `misc-rnxopt2`)

The VRS RINEX files do not use the same signal codes every day: the 05.10 base has GPS L5X, Galileo L1X/L5X and
BeiDou L5X; the 03.10 and 06.10 bases have GPS L5Q, Galileo L1C/L5Q and BeiDou L5P. Their headers also declare
codes that stay empty, so RTKLIB is told which code to read (`misc-rnxopt2`). The configs carry `-GL5X -EL1X -CL5X`,
which is right for 05.10 only; with it, RTKLIB silently drops Galileo, GPS L5 and BeiDou B2a of the 03.10 and 06.10
bases (no error; only the number of satellites shows it: 03.10 LC29H 12.0 instead of 15.5 on average). The script
appends the matching selection to a temporary copy of every config. Checked 03.12.2026 on single epochs of the
RINEX files (03.10 19:15:00, 05.10 and 06.10 10:30:00 GPST) and by `-sys E` runs (0 epochs before, a solution after).

Superseded by this: `superseded/lc29h/` and `superseded/pixel/` (runs of 13.10-16.11) and the files `ppk_f9p_251.pos`,
`ppk_px35_DDMM.pos`, `ppk_px40_DDMM.pos` in the session folders. They were computed with the old code selection
(03.10, 06.10 without Galileo of the base) and, in Krakow, with an earlier RTKLIB build on the Raspberry Pi
(commit 3aedf054). They are kept only as a record.

## Results

Horizontal error; brackets: 95% CI (moving-block bootstrap, 900 s blocks). Reference as in chapter 4.

| Run | 03.10 open sky: Fix / H50 all / H50 Fix | 05.10 urban | 06.10 urban |
|---|---|---|---|
| LC29H live RTK (receiver) | 96.8% / 0.011 / 0.011 | 23.5% / 2.49 / 0.058 | 41.5% / 0.59 / 0.084 |
| `ppk_lc29h` | 89.1% / 0.013 [0.008, 0.017] / 0.012 (99.8% of Fix < 10 cm) | 27.6% / 1.71 / 0.086 (52% < 10 cm) | 7.6% / 2.25 / 4.82 (7% < 10 cm) |
| `ppk_lc29h_l1e1` | 34.3% / 1.13 / 1.12 (0% of Fix < 10 cm) | 7.6% / 5.60 / 4.44 | 3.2% / 6.73 / 7.26 |
| Pixel chipset fix (phone) | 1.10 [0.80, 1.26] | 2.36 [1.88, 2.72] | 2.71 [1.84, 3.67] |
| `ppk_pixel_mask35` | 47.1% / 0.264 / 0.251 (0% of Fix < 10 cm) | 2.0% / 14.1 / 15.5 | 2.5% / 46.8 / 46.8 |
| `ppk_pixel_float_mask25` | 0% / 0.780 [0.562, 0.975] | 0% / 55.9 [52.8, 58.6] | 0% / 57.3 [54.7, 59.0] |
| `ppk_pixel_float_nomask` | 0% / 0.953 [0.786, 1.043] | 0% / 55.0 [52.0, 59.0] | 0% / 55.2 [51.9, 57.9] |

Decision rule written before the control results (03.12.2026), and its outcome:
- LC29H: if the L1/E1 control reaches on 03.10 a Fix share >= 80% and >= 95% of Fix within 10 cm, the weak PPK is
  attributed to L5/B1. Outcome: 34.3% and 0% -> not attributed; without L5 and BeiDou PPK is worse at all sites.
  With the matching base codes the main run reaches on 03.10 nearly the live RTK result.
- Pixel: float vs chipset fix by H50 and its CI. Outcome: 03.10 intervals overlap (no difference claimed); 05.10 and
  06.10 chipset fix better, intervals far apart. A lower C/N0 mask makes the urban result worse (14 / 47 m with
  mask 35 vs about 55-57 m with 25 or none), consistent with reflected (NLOS) signals from the building passing a
  lower mask (diagnosis of 25.11 in the author's notes; building west of the antenna).
- The PPK results are not used to describe what the receivers can do in general.
