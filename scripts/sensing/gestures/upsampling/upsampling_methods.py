"""Shared code for gpsense_upsampling.py: the 13 upsampling methods (1 Hz -> 25 Hz), access to the gesture
recordings in sensing/<session>/gestures_*/ of this repository (through scripts/common/common.py and scripts/sensing/gestures/gestures.py),
and the statistics (Wilson CI, binomial test, exact McNemar).
"""
import math
import os
import sys
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path[:0] = [os.path.join(REPO, "scripts", "common"), os.path.dirname(HERE)]
os.environ.setdefault("GNSS_CACHE", os.path.join(REPO, "cache"))
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy import interpolate as si, signal as ss

import common as W
import gestures as G

CACHE = os.path.join(os.environ["GNSS_CACHE"], "gestures_upsampling")

FS = 25
P = 4
L = G.L
K_SEL = G.K

SESJE = {
    "outdoor_session_1": ("Outdoor 24.10", "outdoor"),
    "room_session_2": ("Indoor 13.11", "indoor"),
    "room_session_3": ("Indoor 14.11", "indoor"),
    "outdoor_session_2": ("Outdoor 14.11", "outdoor"),
    "room_session_4": ("Indoor 15.11", "indoor"),
    "outdoor_session_3": ("Outdoor 15.11", "outdoor"),
}
NAGRANIA = {"g1": "gestures_wave_left_right", "g2": "gestures_arm_knee",
            "g3": "gestures_squat_stand_up", "g4": "gestures_turn_walk"}
PARA_EN = {"g1": "wave L / wave R", "g2": "arm up / knee up", "g3": "squat / stand up", "g4": "turn / walk"}
DEV_DIR = {"LC29H": "lc29h", "Pixel": "pixel"}

METODY = [
    ("raw", "raw 1 Hz", "no upsampling, 6 samples per signal", True),
    ("zoh", "zero-order hold", "each 1 Hz value repeated (step); new", False),
    ("linear", "linear", "piecewise linear", True),
    ("quadratic", "quadratic B-spline", "interpolating spline of degree 2; new", False),
    ("cubic", "cubic spline", "C2 cubic spline, not-a-knot ends", True),
    ("natural", "natural cubic spline", "C2 cubic spline, zero 2nd derivative at the ends; new", False),
    ("pchip", "PCHIP", "monotone piecewise cubic Hermite (Fritsch-Carlson)", True),
    ("akima", "Akima", "Akima 1970 local cubic", True),
    ("makima", "modified Akima", "makima: Akima with weights that avoid overshoot on flat parts; new", False),
    ("smooth", "smoothing spline", "cubic smoothing spline, penalty chosen by GCV (does not pass through the samples); new", False),
    ("sinc", "sinc (FFT)", "band-limited (Whittaker-Shannon) via FFT zero padding, linear trend removed", True),
    ("lanczos", "Lanczos-3", "windowed sinc, a = 3; new", False),
    ("poly", "polyphase FIR", "scipy resample_poly, Kaiser FIR low-pass (beta 5); new", False),
]
KLUCZE = [m[0] for m in METODY]
ETYK = {m[0]: m[1] for m in METODY}


def _lanczos(x, y, xq, a=3):
    d = xq[:, None] - x[None, :]
    w = np.sinc(d) * np.sinc(d / a) * (np.abs(d) < a)
    return (w @ y) / w.sum(1, keepdims=True)


def _sinc_fft(x, y, xq):
    n = len(x)
    tr = y[0] + (y[-1] - y[0]) * (np.arange(n)[:, None] / (n - 1))
    r = ss.resample(y - tr, n * FS, axis=0)
    tq = x[0] + np.arange(n * FS) / FS
    k = np.clip(np.rint((xq - x[0]) * FS).astype(int), 0, len(x) * FS - 1)
    return r[k] + (y[0] + (y[-1] - y[0]) * ((tq[k] - x[0]) / (n - 1))[:, None])


def _poly(x, y, xq):
    r = ss.resample_poly(y, FS, 1, axis=0, window=("kaiser", 5.0), padtype="line")
    k = np.clip(np.rint((xq - x[0]) * FS).astype(int), 0, len(x) * FS - 1)
    return r[k]


def _smooth(x, y, xq):
    out = np.empty((len(xq), y.shape[1]))
    for j in range(y.shape[1]):
        try:
            out[:, j] = si.make_smoothing_spline(x, y[:, j])(xq)
        except Exception:
            out[:, j] = si.CubicSpline(x, y[:, j])(xq)
    return out


def interpoluj(metoda, x, y, xq):
    n = len(x)
    if metoda == "linear" or n < 4:
        return np.stack([np.interp(xq, x, y[:, j]) for j in range(y.shape[1])], 1)
    if metoda == "zoh":
        k = np.clip(np.searchsorted(x, xq + 0.5, side="right") - 1, 0, n - 1)
        return y[k]
    if metoda == "quadratic":
        return si.make_interp_spline(x, y, k=2, axis=0)(xq)
    if metoda == "cubic":
        return si.CubicSpline(x, y, axis=0, bc_type="not-a-knot")(xq)
    if metoda == "natural":
        return si.CubicSpline(x, y, axis=0, bc_type="natural")(xq)
    if metoda == "pchip":
        return si.PchipInterpolator(x, y, axis=0)(xq)
    if metoda == "akima":
        return si.Akima1DInterpolator(x, y, axis=0)(xq)
    if metoda == "makima":
        return si.Akima1DInterpolator(x, y, axis=0, method="makima")(xq)
    if metoda == "smooth":
        return _smooth(x, y, xq)
    if metoda in ("sinc", "lanczos", "poly"):
        xu = np.arange(x[0], x[-1] + 1)
        yu = np.stack([np.interp(xu, x, y[:, j]) for j in range(y.shape[1])], 1)
        return {"sinc": _sinc_fft, "lanczos": _lanczos, "poly": _poly}[metoda](xu.astype(float), yu, xq)
    raise ValueError(metoda)


def ustaw(sesja_dir):
    root = os.path.join(REPO, "sensing", sesja_dir)
    W.M = root
    W.CACHE = os.path.join(CACHE, sesja_dir)
    os.makedirs(W.CACHE, exist_ok=True)
    W.SES = {}
    for g, folder in NAGRANIA.items():
        px = [f for f in os.listdir(os.path.join(root, folder, "pixel")) if f.startswith("gnss_log_") and f.endswith(".txt")]
        W.SES[g] = (folder, os.path.join(root, folder, "pixel", sorted(px)[-1]))


def _lc29h_repo(sesja):
    rec = W.SES[sesja][0]
    W.SES[sesja] = (os.path.join(rec, "lc29h"), W.SES[sesja][1])
    zd, fz = W.zdarzenia, W.fazy
    try:
        W.zdarzenia = lambda s: zd_repo(s, rec)
        return _lc29h_orig(sesja)
    finally:
        W.zdarzenia = zd
        W.SES[sesja] = (rec, W.SES[sesja][1])


def zd_repo(sesja, rec):
    d = pd.read_csv(os.path.join(W.M, rec, "zdarzenia.csv"))
    d["t0"] = d.start_utc.map(W.ts); d["t1"] = d.koniec_utc.map(W.ts)
    return d


_lc29h_orig = W.lc29h
G.lc29h = _lc29h_repo


def wilson(k, n, z=1.96):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


def binom_p(k, n, p0=0.5):
    return float(sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(k, n + 1)))


def mcnemar(a, b):
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    n01 = int(np.sum(a & ~b)); n10 = int(np.sum(~a & b)); n = n01 + n10
    if n == 0:
        return n01, n10, 1.0
    return n01, n10, float(min(1.0, 2 * sum(math.comb(n, i) for i in range(0, min(n01, n10) + 1)) / 2 ** n))

