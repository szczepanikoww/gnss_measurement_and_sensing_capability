# Real-time positioning accuracy (both receivers, all sessions)

The accuracy table of the thesis for the positions computed by the receivers themselves: LC29H live RTK with
ASG-EUPOS VRS corrections and the Pixel 8 Pro chipset fix, for the four sessions (open sky 03.10 and 04.10,
Krakow 05.10 and 06.10).

| File | Content |
|---|---|
| `accuracy_table.csv` | per session and solution: number of epochs, share of the session, H50 and H95 of the horizontal error with 95% confidence intervals, share below 10 cm |
| `accuracy_table_block600.csv` | the same with 600 s bootstrap blocks (sensitivity check of the block length) |
| `c1_cdf.png` | empirical CDF of the horizontal error, real-time solutions only, 2 x 2 panels (open sky first / second session, urban first / second session) |

- Confidence intervals: moving-block bootstrap with 900 s blocks (wrong-Fix episodes last 7-15 min), 500 resamples,
  percentile intervals.
- Share of the session = epochs / session length. The LC29H files have no gaps; the Pixel covers 96.9 / 89.4 / 93.8 /
  95.8% of the sessions.
- The Pixel chipset fix is trimmed to the LC29H session window and duplicated time stamps are removed (03.10: the
  phone log started about 7 min earlier, 3900 -> 3490 epochs).
- References: Krakow = ground truth from both days (`measurement_accuracy/reference/reference.md`); open sky = median
  of the LC29H Fix epochs of the same session (04.10: Fix epochs before the break in corrections at 11:18 UTC).

The per-device folders `../lc29h/` and `../pixel/` contain the same solutions with 60 s bootstrap blocks and without
the trimming, together with the scatter plots, the wrong-Fix figure of 04.10 and the cross-day reference check. Where
they differ from this folder, the numbers here are the ones used in the thesis.

Computed by the goal-1 figure code of the thesis (`figures_goal1_v5.py`), which is not part of this repository;
see `LOG.md`, part B, entry 2026-12-03.
