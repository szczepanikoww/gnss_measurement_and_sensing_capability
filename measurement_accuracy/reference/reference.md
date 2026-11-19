# Reference points (goal 1)

| Site | Session | Reference | Latitude [deg] | Longitude [deg] | h [m] |
|---|---|---|---|---|---|
| Krakow, urban | 2026-10-05, 2026-10-06 | ground truth: mean of the medians of LC29H live RTK Fix epochs of both days | 50.0803865 | 19.9201733 | 256.858 |
| Swietokrzyskie, open sky | 2026-10-03 | median of LC29H live RTK Fix epochs of the same session | 50.801325517 | 21.418279617 | 262.518 |

- Heights are ellipsoidal (ASG-EUPOS VRS frame, GRS80).
- Krakow ground truth: day-to-day agreement 2.8 / 3.7 / 4.0 cm (N / E / U; 4.6 cm horizontally); ECEF 3855794.7917 / 1397313.9127 / 4868728.6335 m.
  Limitation: the point comes from the same receiver (LC29H) that is evaluated.
- Open sky: the reference is the median of the same session, so LC29H results describe precision, not absolute accuracy.
- LC29H and Pixel 8 Pro antennas were 0.28 m apart on the tripod (direction not recorded); the offset is not corrected
  and is part of the Pixel uncertainty.
- Live RTK corrections: ASG-EUPOS VRS, mountpoint RTN4G_VRS_RTCM32 (port 8080). PPK base: VRS RINEX from POZGEO D
  (in `base_station_asg_eupos/`).
