import argparse
import os

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, Rectangle, Ellipse
from matplotlib.colors import to_rgb

import thesis_style as ts

import paths
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(paths.wyniki("rysunki_pracy"), "figures", "setup")


H_PERSON = 1.79
H_PERSON_B = 1.55
H_ANT = 1.10
ANT_SEP = 0.28
ROOM_D_GLASS = 2.0
GLASS_LO, GLASS_HI, GLASS_W = 1.00, 2.20, 0.90
WALL_T = 0.25
D_PERSON = 1.0
GARDEN_AXIS_AZ = 240.0
GARDEN_REST = 4.0
SIDE_OFF = 0.8
B2_OFF = 0.30
DSERIA_STERNUM = 0.50
DSERIA_ANT_H = 0.75


BODY = "#4D4D4D"
FAR = "#7F7F7F"
GHOST = "#D6D6D6"
MOVE = ts.GREEN
CONE = "#D6ECF8"
WALL = "#BDBDBD"
GLASS = ts.SKY
LINE = ts.GREY
SMALL = 7


def capsule(ax, p0, p1, r, color, z):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    a = np.arctan2(d[1], d[0]) if np.hypot(*d) > 1e-9 else 0.0
    t1 = np.linspace(a - np.pi / 2, a + np.pi / 2, 18)
    t0 = np.linspace(a + np.pi / 2, a + 3 * np.pi / 2, 18)
    pts = np.vstack([p1 + r * np.c_[np.cos(t1), np.sin(t1)],
                     p0 + r * np.c_[np.cos(t0), np.sin(t0)]])
    ax.add_patch(Polygon(pts, closed=True, fc=color, ec="none", zorder=z))


def arrow(ax, p0, p1, color=ts.BLACK, both=False, lw=0.8, z=9, ms=7):
    ax.annotate("", xy=p1, xytext=p0, zorder=z,
                arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=color, lw=lw,
                                mutation_scale=ms, shrinkA=0, shrinkB=0))


def arc_arrow(ax, c, rx, ry, t0, t1, color=MOVE, both=False, lw=1.0, z=9):
    t = np.radians(np.linspace(t0, t1, 80))
    x, y = c[0] + rx * np.cos(t), c[1] + ry * np.sin(t)
    ax.plot(x[2:-2], y[2:-2], color=color, lw=lw, zorder=z, solid_capstyle="butt")
    arrow(ax, (x[-4], y[-4]), (x[-1], y[-1]), color, lw=lw, z=z)
    if both:
        arrow(ax, (x[3], y[3]), (x[0], y[0]), color, lw=lw, z=z)


def dim(ax, p0, p1, text, side="above", off=0.06, fs=SMALL):
    arrow(ax, p0, p1, ts.BLACK, both=True, lw=0.5, ms=5)
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    if abs(p1[0] - p0[0]) >= abs(p1[1] - p0[1]):
        ax.text(mx, my + (off if side == "above" else -off), text, ha="center",
                va="bottom" if side == "above" else "top", fontsize=fs, zorder=10)
    else:
        ax.text(mx + (off if side != "left" else -off), my, text, rotation=90, ha="center",
                va="center", fontsize=fs, zorder=10,
                bbox=dict(fc="white", ec="none", pad=0.5))


def setup_ax(ax, xlim, ylim):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")


def _arm(sh, alpha, L1=0.28, L2=0.27):
    u = np.array([np.sin(np.radians(alpha)), -np.cos(np.radians(alpha))])
    sh = np.asarray(sh, float)
    return sh + L1 * u, sh + (L1 + L2) * u


STAND_SIDE = dict(
    head=(0.03, 1.665), neck=(0.01, 1.53), sh=(0.0, 1.44), hip=(0.0, 0.93),
    elb_n=(0.0, 1.16), wri_n=(0.02, 0.89), elb_f=(-0.03, 1.16), wri_f=(-0.01, 0.89),
    kne_n=(0.01, 0.50), ank_n=(0.0, 0.08), toe_n=(0.16, 0.03),
    kne_f=(-0.03, 0.50), ank_f=(-0.04, 0.08), toe_f=(0.12, 0.03))

_sq_sh = np.array([0.075, 0.99])
SQUAT_SIDE = dict(
    head=tuple(_sq_sh + 0.235 * np.array([0.5, 0.866])), neck=tuple(_sq_sh + 0.09 * np.array([0.5, 0.866])),
    sh=tuple(_sq_sh), hip=(-0.18, 0.55),
    elb_n=(0.355, 0.99), wri_n=(0.62, 1.00), elb_f=(0.33, 0.97), wri_f=(0.60, 0.98),
    kne_n=(0.22, 0.45), ank_n=(0.0, 0.08), toe_n=(0.16, 0.03),
    kne_f=(0.19, 0.44), ank_f=(-0.04, 0.08), toe_f=(0.12, 0.03))

SIT_SIDE = dict(
    head=(0.03, 1.215), neck=(0.01, 1.08), sh=(0.0, 0.99), hip=(0.0, 0.50),
    elb_n=(0.07, 0.73), wri_n=(0.32, 0.62), elb_f=(0.04, 0.73), wri_f=(0.29, 0.62),
    kne_n=(0.45, 0.52), ank_n=(0.45, 0.08), toe_n=(0.61, 0.03),
    kne_f=(0.42, 0.52), ank_f=(0.41, 0.08), toe_f=(0.57, 0.03))


def pose_side(**changes):
    p = dict(STAND_SIDE)
    p.update(changes)
    return p


def person_side(ax, pose, x0=0.0, y0=0.0, f=+1, s=1.0, color=BODY, far=FAR, z=5,
                hl=(), only=None):
    T = lambda p: (x0 + f * p[0] * s, y0 + p[1] * s)
    P = {k: T(v) for k, v in pose.items()}
    R = lambda r: r * s

    def col(limb, base):
        return MOVE if limb in hl else base

    def arm(side, c, zz):
        capsule(ax, P["sh"], P["elb_" + side], R(0.048), c, zz)
        capsule(ax, P["elb_" + side], P["wri_" + side], R(0.040), c, zz)
        ax.add_patch(Circle(P["wri_" + side], R(0.045), fc=c, ec="none", zorder=zz))

    def leg(side, c, zz):
        capsule(ax, P["hip"], P["kne_" + side], R(0.075), c, zz)
        capsule(ax, P["kne_" + side], P["ank_" + side], R(0.057), c, zz)
        capsule(ax, P["ank_" + side], P["toe_" + side], R(0.038), c, zz)

    parts = only or ("arm_f", "leg_f", "torso", "leg_n", "arm_n")
    for part in parts:
        if part == "arm_f":
            arm("f", col("arm_f", far), z)
        elif part == "leg_f":
            leg("f", col("leg_f", far), z)
        elif part == "torso":
            capsule(ax, P["hip"], P["sh"], R(0.125), color, z + 1)
            capsule(ax, P["sh"], P["neck"], R(0.055), color, z + 1)
            ax.add_patch(Circle(P["head"], R(0.115), fc=color, ec="none", zorder=z + 1))
        elif part == "leg_n":
            leg("n", col("leg_n", color), z + 2)
        elif part == "arm_n":
            arm("n", col("arm_n", color), z + 3)


STAND_FRONT = dict(
    head=(0.0, 1.665), neck=(0.0, 1.53), shR=(-0.20, 1.44), shL=(0.20, 1.44),
    elbR=(-0.25, 1.16), wriR=(-0.27, 0.89), elbL=(0.25, 1.16), wriL=(0.27, 0.89),
    hipR=(-0.10, 0.93), kneR=(-0.11, 0.50), ankR=(-0.12, 0.08),
    hipL=(0.10, 0.93), kneL=(0.11, 0.50), ankL=(0.12, 0.08))


def pose_front(**changes):
    p = dict(STAND_FRONT)
    p.update(changes)
    return p


def person_front(ax, pose, x0=0.0, y0=0.0, s=1.0, color=BODY, z=5, hl=(), only=None):
    T = lambda p: (x0 + p[0] * s, y0 + p[1] * s)
    P = {k: T(v) for k, v in pose.items()}
    R = lambda r: r * s
    col = lambda limb: MOVE if limb in hl else color

    def arm(sd, zz):
        c = col("arm" + sd)
        capsule(ax, P["sh" + sd], P["elb" + sd], R(0.048), c, zz)
        capsule(ax, P["elb" + sd], P["wri" + sd], R(0.040), c, zz)
        ax.add_patch(Circle(P["wri" + sd], R(0.045), fc=c, ec="none", zorder=zz))

    def leg(sd, zz):
        c = col("leg" + sd)
        capsule(ax, P["hip" + sd], P["kne" + sd], R(0.075), c, zz)
        capsule(ax, P["kne" + sd], P["ank" + sd], R(0.057), c, zz)
        a = np.asarray(P["ank" + sd])
        capsule(ax, a, a + np.array([0.0, -0.035 * s]), R(0.05), c, zz)

    for part in (only or ("legR", "legL", "torso", "armR", "armL")):
        if part == "torso":
            poly = [P["shL"], P["shR"], P["hipR"], P["hipL"]]
            poly = [(P["shR"][0] - R(0.02), P["shR"][1]), (P["shL"][0] + R(0.02), P["shL"][1]),
                    (P["hipL"][0] + R(0.07), P["hipL"][1] - R(0.02)),
                    (P["hipR"][0] - R(0.07), P["hipR"][1] - R(0.02))]
            ax.add_patch(Polygon(poly, closed=True, fc=color, ec="none", zorder=z + 1))
            capsule(ax, P["shR"], P["shL"], R(0.06), color, z + 1)
            capsule(ax, P["shR"], P["neck"], R(0.05), color, z + 1)
            capsule(ax, P["neck"], P["head"], R(0.055), color, z + 1)
            ax.add_patch(Circle(P["head"], R(0.115), fc=color, ec="none", zorder=z + 1))
        elif part.startswith("leg"):
            leg(part[-1], z)
        elif part.startswith("arm"):
            arm(part[-1], z + 2)


def person_top(ax, x, y, facing_deg=0.0, color=BODY, s=1.0, z=6):
    a = np.radians(facing_deg)
    ax.add_patch(Ellipse((x, y), 0.26 * s, 0.48 * s, angle=facing_deg, fc=color, ec="none",
                         zorder=z))
    hx, hy = x + 0.02 * s * np.cos(a), y + 0.02 * s * np.sin(a)
    dark = tuple(0.62 * c for c in to_rgb(color))
    ax.add_patch(Circle((hx, hy), 0.10 * s, fc=dark, ec="none", zorder=z + 1))
    tip = (hx + 0.16 * s * np.cos(a), hy + 0.16 * s * np.sin(a))
    l = (hx + 0.09 * s * np.cos(a + 0.6), hy + 0.09 * s * np.sin(a + 0.6))
    r = (hx + 0.09 * s * np.cos(a - 0.6), hy + 0.09 * s * np.sin(a - 0.6))
    ax.add_patch(Polygon([tip, l, r], closed=True, fc=dark, ec="none", zorder=z + 1))


def stand_top(ax, x=0.0, y=0.0, labels=True, fs=SMALL):
    for a in (0, 120, 240):
        t = np.radians(a)
        ax.plot([x, x + 0.30 * np.cos(t)], [y, y + 0.30 * np.sin(t)], color=LINE, lw=0.8, zorder=3)
    ax.plot([x, x], [y - ANT_SEP / 2, y + ANT_SEP / 2], color=LINE, lw=1.2, zorder=4)
    ax.add_patch(Rectangle((x - 0.05, y - ANT_SEP / 2 - 0.05), 0.10, 0.10, fc=ts.BLUE, ec="none",
                           zorder=5))
    ax.add_patch(Rectangle((x - 0.04, y + ANT_SEP / 2 - 0.08), 0.08, 0.16, fc=ts.VERMILLION,
                           ec="none", zorder=5))
    if labels:
        ax.text(x + 0.09, y - ANT_SEP / 2, "LC29H", color=ts.BLUE, fontsize=fs, va="center",
                ha="left", zorder=10)
        ax.text(x + 0.09, y + ANT_SEP / 2, "Pixel", color=ts.VERMILLION, fontsize=fs,
                va="center", ha="left", zorder=10)


def ant_sep_dim(ax, x=-0.27, fs=SMALL):
    dim(ax, (x, -ANT_SEP / 2), (x, ANT_SEP / 2), "", side="left")
    ax.text(x - 0.04, -ANT_SEP / 2 - 0.05, f"{int(ANT_SEP * 100)} cm", fontsize=fs - 1,
            ha="right", va="top")


def stand_side(ax, x=0.0, h=H_ANT, label=True, fs=SMALL, label_side="right"):
    leg_h = min(0.45, 0.5 * h)
    ax.plot([x, x], [0, h - 0.01], color=LINE, lw=1.1, zorder=3)
    for dx in (-0.28, 0.28):
        ax.plot([x, x + dx], [leg_h, 0], color=LINE, lw=0.8, zorder=3)
    ax.add_patch(Rectangle((x - 0.09, h), 0.18, 0.018, fc=ts.VERMILLION, ec="none", zorder=5))
    ax.add_patch(Rectangle((x - 0.035, h + 0.018), 0.07, 0.045, fc=ts.BLUE, ec="none", zorder=5))
    if label:
        if label_side == "right":
            ax.text(x + 0.13, h + 0.04, "LC29H", color=ts.BLUE, fontsize=fs, ha="left", va="bottom")
            ax.text(x + 0.13, h - 0.02, "Pixel", color=ts.VERMILLION, fontsize=fs, ha="left", va="top")
        else:
            ax.text(x - 0.13, h + 0.04, "LC29H", color=ts.BLUE, fontsize=fs, ha="right", va="bottom")
            ax.text(x - 0.13, h - 0.02, "Pixel", color=ts.VERMILLION, fontsize=fs, ha="right", va="top")


def window_top(ax, x_glass=-ROOM_D_GLASS, ylim=1.25, cone_to=-3.0):
    hw = GLASS_W / 2
    for y0, y1 in ((-ylim, -hw), (hw, ylim)):
        ax.add_patch(Rectangle((x_glass - WALL_T, y0), WALL_T, y1 - y0, fc=WALL, ec="none", zorder=2))
    ax.plot([x_glass - WALL_T / 2] * 2, [-hw, hw], color=GLASS, lw=2.2, zorder=2,
            solid_capstyle="butt")
    k = cone_to / x_glass
    ax.add_patch(Polygon([(0, 0), (cone_to, -hw * k), (cone_to, hw * k)], closed=True, fc=CONE,
                         ec="none", zorder=1))


def window_side(ax, x_glass=-ROOM_D_GLASS, ytop=2.75, cone_to=-3.0, h_ant=H_ANT):
    for y0, y1 in ((0.0, GLASS_LO), (GLASS_HI, ytop)):
        ax.add_patch(Rectangle((x_glass - WALL_T, y0), WALL_T, y1 - y0, fc=WALL, ec="none", zorder=2))
    ax.plot([x_glass - WALL_T / 2] * 2, [GLASS_LO, GLASS_HI], color=GLASS, lw=2.2, zorder=2,
            solid_capstyle="butt")
    k = cone_to / x_glass
    ylo = h_ant + (GLASS_LO - h_ant) * k
    yhi = h_ant + (GLASS_HI - h_ant) * k
    ax.add_patch(Polygon([(0, h_ant), (cone_to, ylo), (cone_to, yhi)], closed=True, fc=CONE,
                         ec="none", zorder=1))
    ax.plot([x_glass, 1e3], [0, 0], color=LINE, lw=0.8, zorder=2)


def north_arrow(ax, x, y, axis_az=GARDEN_AXIS_AZ, L=0.35, fs=SMALL):
    th = np.radians(180.0 + axis_az)
    p1 = (x + L * np.cos(th), y + L * np.sin(th))
    arrow(ax, (x, y), p1, ts.BLACK, lw=0.8)
    ax.text(p1[0] + 0.06 * np.cos(th), p1[1] + 0.06 * np.sin(th), "N", ha="center", va="center",
            fontsize=fs)


def elev_line(ax, origin, el_deg, x_end, text=None, color=ts.BLACK, ls=(0, (3, 2)), lw=0.6,
              tx=None, ty_off=0.04, ha="left", fs=SMALL):
    x0, y0 = origin
    y_end = y0 + (x0 - x_end) * np.tan(np.radians(el_deg))
    ax.plot([x0, x_end], [y0, y_end], color=color, ls=ls, lw=lw, zorder=7)
    if text:
        tx = x_end if tx is None else tx
        ty = y0 + (x0 - tx) * np.tan(np.radians(el_deg))
        ax.text(tx, ty + ty_off, text, fontsize=fs, ha=ha, va="bottom", color=color, zorder=10)


def signal_ray(ax, p_ant, el_deg, x_start, x_block=None, color=ts.BLUE):
    t = np.tan(np.radians(el_deg))
    y = lambda x: p_ant[1] + (p_ant[0] - x) * t
    if x_block is None:
        arrow(ax, (x_start, y(x_start)), p_ant, color, lw=0.8)
    else:
        ax.plot([x_start, x_block], [y(x_start), y(x_block)], color=color, lw=0.8, zorder=8)
        ax.plot([x_block, p_ant[0]], [y(x_block), p_ant[1]], color=color, lw=0.8, ls=":",
                zorder=8)


def s1_room_setup():
    xl = (-3.0, 1.55)
    fig, axs = plt.subplots(1, 2, figsize=ts.size(ts.TEXTWIDTH_CM, 6.4), gridspec_kw=dict(width_ratios=[1, 1]))

    ax = axs[0]
    setup_ax(ax, xl, (-1.25, 1.25))
    window_top(ax)
    stand_top(ax)
    person_top(ax, -D_PERSON, 0.0, 0)
    person_top(ax, 1.0, 0.0, 180, color=GHOST)
    ax.plot([-ROOM_D_GLASS, 1.5], [0, 0], color=LINE, lw=0.4, ls=(0, (6, 3)), zorder=1)
    dim(ax, (-ROOM_D_GLASS, -1.0), (0, -1.0), "2.0 m", side="below")
    dim(ax, (-D_PERSON, 0.52), (0, 0.52), "1.0 m")
    ax.text(-2.6, 0.0, "signals\nthrough\nwindow", fontsize=SMALL, ha="center", va="center",
            color=ts.BLUE)
    ax.text(-2.125, 0.62, "window", fontsize=SMALL, ha="center", va="bottom")
    ax.text(1.0, 0.33, "background", fontsize=SMALL, ha="center", va="bottom", color=ts.GREY)
    ax.text(-D_PERSON, -0.33, "person", fontsize=SMALL, ha="center", va="top")
    ant_sep_dim(ax)
    ts.panel(ax, "a")

    ax = axs[1]
    setup_ax(ax, xl, (-0.08, 2.75))
    window_side(ax)
    stand_side(ax)
    person_side(ax, STAND_SIDE, x0=-D_PERSON, f=+1)
    person_side(ax, STAND_SIDE, x0=1.0, f=-1, color=GHOST, far=GHOST, z=2)
    elev_line(ax, (0, H_ANT), np.degrees(np.arctan((H_PERSON - H_ANT) / D_PERSON)), -1.3,
              text="35°", tx=-1.3, ha="right", ty_off=0.05)
    ax.text(-2.55, 2.42, "29°", fontsize=SMALL, ha="center", color=ts.BLUE)
    ax.text(-2.55, 0.80, "−3°", fontsize=SMALL, ha="center", va="top", color=ts.BLUE)
    dim(ax, (0.60, 0), (0.60, H_ANT), "1.10 m")
    dim(ax, (-0.60, 0), (-0.60, H_PERSON), "1.79 m", side="left")
    ax.text(-1.95, GLASS_LO, "1.00 m", fontsize=SMALL - 1, ha="left", va="top")
    ax.text(-1.95, GLASS_HI, "2.20 m", fontsize=SMALL - 1, ha="left", va="bottom")
    ts.panel(ax, "b")
    return fig


def s2_garden_setup():
    xl = (-1.9, 4.75)
    fig, axs = plt.subplots(2, 1, figsize=ts.size(ts.TEXTWIDTH_CM, 10.0), gridspec_kw=dict(height_ratios=[1.8, 2.5]))
    ax = axs[0]
    setup_ax(ax, xl, (-0.95, 0.85))
    ax.plot([-1.85, 4.6], [0, 0], color=LINE, lw=0.4, ls=(0, (6, 3)), zorder=1)
    stand_top(ax)
    person_top(ax, -D_PERSON, 0.0, 0)
    person_top(ax, GARDEN_REST, 0.0, 180, color=GHOST)
    dim(ax, (-D_PERSON, 0.55), (0, 0.55), "1.0 m")
    dim(ax, (0, -0.62), (GARDEN_REST, -0.62), "4.0 m", side="below")
    ax.text(-D_PERSON, -0.33, "person", fontsize=SMALL, ha="center", va="top")
    ax.text(GARDEN_REST, -0.33, "rest / background", fontsize=SMALL, ha="center", va="top",
            color=ts.GREY)
    ax.text(1.1, 0.05, f"← axis {GARDEN_AXIS_AZ:.0f}° (SW)", fontsize=SMALL, ha="left", va="bottom")
    ant_sep_dim(ax)
    north_arrow(ax, 4.35, 0.25)
    ts.panel(ax, "a")
    ax = axs[1]
    setup_ax(ax, xl, (-0.08, 2.42))
    ax.plot([-1.9, 4.75], [0, 0], color=LINE, lw=0.8)
    stand_side(ax)
    person_side(ax, STAND_SIDE, x0=-D_PERSON, f=+1)
    person_side(ax, STAND_SIDE, x0=GARDEN_REST, f=-1, color=GHOST, far=GHOST, z=2)
    el_cut = np.degrees(np.arctan((H_PERSON - H_ANT) / D_PERSON))
    elev_line(ax, (0, H_ANT), el_cut, -1.3, text=f"{el_cut:.0f}°", tx=-1.3, ha="right", ty_off=0.05)
    el_rest = np.degrees(np.arctan((H_PERSON - H_ANT) / GARDEN_REST))
    ax.plot([0, GARDEN_REST], [H_ANT, H_PERSON], color=ts.BLACK, ls=(0, (3, 2)), lw=0.6, zorder=7)
    ax.text(2.4, H_ANT + 0.6 * (H_PERSON - H_ANT) + 0.05, f"{el_rest:.0f}°", fontsize=SMALL,
            ha="center", va="bottom")
    signal_ray(ax, (0, H_ANT + 0.03), 15, -1.85, x_block=-D_PERSON - 0.12)
    signal_ray(ax, (0, H_ANT + 0.05), 62, -0.6)
    ax.text(-0.55, 2.28, "LOS clear", fontsize=SMALL, color=ts.BLUE, ha="left", va="center")
    ax.text(-1.85, 1.68, "LOS through\nthe body", fontsize=SMALL, color=ts.BLUE, ha="left",
            va="bottom")
    dim(ax, (0.60, 0), (0.60, H_ANT), "1.10 m")
    ts.panel(ax, "b")
    return fig


def s3_gestures():
    fig = plt.figure(figsize=ts.size(ts.TEXTWIDTH_CM, 10.5))
    sub = fig.subfigures(2, 2, wspace=0.02, hspace=0.04)
    titles = ["g1: arm swing (straight arm, forward–back)", "g2: right arm / right knee",
              "g3: squat down / stand up", "g4: turn around / side steps"]
    names = [("a", "swing left hand"), ("b", "swing right hand"), ("c", "raise arm sideways"),
             ("d", "lift knee to waist"), ("e", "squat down"), ("f", "stand up"),
             ("g", "turn around 360°"), ("h", "2 steps left and back")]
    axs = []
    for i, sf in enumerate(sub.flat):
        sf.suptitle(titles[i], fontsize=ts.FONT_PT)
        axs += list(sf.subplots(1, 2))
    for ax, (l, n) in zip(axs, names):
        setup_ax(ax, (-0.78, 0.88), (-0.12, 2.12))
        ax.set_title(f"({l}) {n}", fontsize=SMALL + 0.5)
    side_note = dict(fontsize=SMALL - 1, color=ts.GREY, ha="right", va="bottom")
    front_note = dict(fontsize=SMALL - 1, color=ts.GREY, ha="center", va="bottom")


    for ax, side in ((axs[0], "f"), (axs[1], "n")):
        sh = STAND_SIDE["sh"]
        e_fw, w_fw = _arm(sh, 55)
        e_bk, w_bk = _arm(sh, -35)
        p = pose_side(**{f"elb_{side}": tuple(e_fw), f"wri_{side}": tuple(w_fw)})
        ghost = pose_side(**{f"elb_{side}": tuple(e_bk), f"wri_{side}": tuple(w_bk)})
        person_side(ax, ghost, only=(f"arm_{side}",), color="#A8DCCB", far="#A8DCCB", z=1)
        person_side(ax, p, hl=(f"arm_{side}",))
        arc_arrow(ax, sh, 0.68, 0.68, -128, -32, both=True)
        ax.text(0.86, -0.1, "receiver →", **side_note)


    ax = axs[2]
    sh = np.array(STAND_FRONT["shR"])
    u = np.array([np.cos(np.radians(105)), np.sin(np.radians(105))])
    dx = 0.14
    person_front(ax, STAND_FRONT, x0=dx, only=("armR",), color="#A8DCCB", z=1)
    person_front(ax, pose_front(elbR=tuple(sh + 0.28 * u), wriR=tuple(sh + 0.55 * u)), x0=dx,
                 hl=("armR",))
    arc_arrow(ax, sh + np.array([dx, 0]), 0.64, 0.64, -100, -245)
    ax.text(0.05, -0.1, "front view (from receiver)", **front_note)


    ax = axs[3]
    person_side(ax, STAND_SIDE, only=("leg_n",), color="#A8DCCB", z=1)
    person_side(ax, pose_side(kne_n=(0.43, 0.93), ank_n=(0.41, 0.51), toe_n=(0.56, 0.47)),
                hl=("leg_n",))
    arc_arrow(ax, STAND_SIDE["hip"], 0.58, 0.58, -84, -8)
    ax.text(0.86, -0.1, "receiver →", **side_note)


    for ax, (g, s_, up) in ((axs[4], (STAND_SIDE, SQUAT_SIDE, False)),
                            (axs[5], (SQUAT_SIDE, STAND_SIDE, True))):
        person_side(ax, g, color=GHOST, far=GHOST, z=1)
        person_side(ax, s_, z=5)
        y0, y1 = (1.05, 1.75) if up else (1.75, 1.05)
        arrow(ax, (-0.52, y0), (-0.52, y1), MOVE, lw=1.0)
        ax.text(0.86, -0.1, "receiver →", **side_note)


    ax = axs[6]
    person_front(ax, STAND_FRONT)
    arc_arrow(ax, (0.0, 1.05), 0.44, 0.11, 195, 525)
    ax.text(0.05, -0.1, "front view (from receiver)", **front_note)


    ax = axs[7]
    person_front(ax, STAND_FRONT, x0=0.45, color=GHOST, z=1)
    person_front(ax, pose_front(kneR=(-0.15, 0.50), ankR=(-0.20, 0.08),
                                kneL=(0.16, 0.50), ankL=(0.23, 0.08)), x0=-0.15)
    arrow(ax, (-0.35, 1.95), (0.75, 1.95), MOVE, both=True, lw=1.0)
    ax.text(0.2, 2.0, "2 steps", fontsize=SMALL - 1, ha="center", va="bottom", color=MOVE)
    ax.text(0.05, -0.1, "front view (from receiver)", **front_note)
    return fig


def chair_side(ax, x0):
    ax.add_patch(Rectangle((x0 - 0.24, 0.42), 0.46, 0.035, fc=WALL, ec="none", zorder=3))
    for x in (-0.22, 0.20):
        ax.plot([x0 + x, x0 + x], [0, 0.42], color=WALL, lw=1.2, zorder=3)
    ax.plot([x0 - 0.24, x0 - 0.26], [0.42, 1.00], color=WALL, lw=1.6, zorder=3)


def s4_breathing_setup():
    xa, xb, yl = (-2.55, 1.35), (-1.05, 1.55), (-0.08, 2.62)
    fig, axs = plt.subplots(1, 2, figsize=ts.size(ts.TEXTWIDTH_CM, 6.6),
                            gridspec_kw=dict(width_ratios=[xa[1] - xa[0], xb[1] - xb[0]]))

    d, h_ant = DSERIA_STERNUM, DSERIA_ANT_H
    ax = axs[0]
    setup_ax(ax, xa, yl)
    window_side(ax, ytop=yl[1], cone_to=-2.55, h_ant=h_ant)
    stand_side(ax, h=h_ant)
    ax.text(0.13, h_ant - 0.22, "antennas\n0.75 m", fontsize=SMALL - 1, ha="left", va="top")
    x_room = -d - 0.125
    chair_side(ax, x_room)
    person_side(ax, SIT_SIDE, x0=x_room, f=+1)
    yb0 = h_ant + (GLASS_LO - h_ant) * d / ROOM_D_GLASS
    yb1 = h_ant + (GLASS_HI - h_ant) * d / ROOM_D_GLASS
    ax.plot([-d + 0.02] * 2, [yb0, yb1], color=MOVE, lw=2.4, zorder=12, solid_capstyle="butt")
    ax.annotate(f"cone crosses\nthe body at\n{yb0:.2f}–{yb1:.2f} m", xy=(-d + 0.01, yb0 + 0.03),
                xytext=(-1.92, 0.62), fontsize=SMALL, ha="left", va="top",
                arrowprops=dict(arrowstyle="-", lw=0.5, color=ts.BLACK, shrinkA=1, shrinkB=1))
    dim(ax, (-d, 1.55), (0, 1.55), "0.50 m")
    ax.plot([-d, -d], [1.20, 1.55], color=LINE, lw=0.4, ls=":")
    ax.plot([0, 0], [h_ant + 0.08, 1.55], color=LINE, lw=0.4, ls=":")
    ax.text(-0.25, 2.25, "seated\n4 s / 4 s, free, 5 s / 5 s", fontsize=SMALL, ha="left",
            va="center")
    ts.panel(ax, "a")

    ax = axs[1]
    setup_ax(ax, xb, yl)
    ax.plot(xb, [0, 0], color=LINE, lw=0.8)

    chair_side(ax, 0.0)
    person_side(ax, SIT_SIDE, x0=0.0, f=+1)
    x_ster = 0.125
    h_ant = DSERIA_ANT_H
    x_ant = x_ster + DSERIA_STERNUM
    stand_side(ax, x=x_ant, h=h_ant, label=False)
    ax.text(x_ant + 0.12, h_ant + 0.13, "LC29H", color=ts.BLUE, fontsize=SMALL, ha="left")
    ax.text(x_ant + 0.12, h_ant - 0.04, "Pixel", color=ts.VERMILLION, fontsize=SMALL, ha="left",
            va="top")
    ax.text(x_ant + 0.12, h_ant - 0.22, "antennas\n0.75 m", fontsize=SMALL - 1,
            ha="left", va="top")
    signal_ray(ax, (x_ant, h_ant + 0.03), 15, -1.0, x_block=-0.13)
    ax.text(-1.0, 1.36, "low-elevation\nLOS through\nthe chest", fontsize=SMALL, color=ts.BLUE,
            ha="left", va="bottom")
    dim(ax, (x_ster, 1.55), (x_ant, 1.55), "0.50 m")
    ax.plot([x_ster, x_ster], [1.05, 1.55], color=LINE, lw=0.4, ls=":")
    ax.plot([x_ant, x_ant], [h_ant + 0.08, 1.55], color=LINE, lw=0.4, ls=":")
    ax.text(-1.0, 2.25, "seated\n4 s / 4 s, free, 5 s / 5 s", fontsize=SMALL, ha="left",
            va="center")
    ts.panel(ax, "b")

    arrow(axs[0], (x_room + 0.115, 0.88), (x_room + 0.265, 0.88), MOVE, both=True, lw=0.9, ms=5)
    arrow(axs[1], (x_ster - 0.01, 0.88), (x_ster + 0.14, 0.88), MOVE, both=True, lw=0.9, ms=5)
    return fig


def s5_presence_counting():
    fig = plt.figure(figsize=ts.size(ts.TEXTWIDTH_CM, 10.6))
    top, bot = fig.subfigures(2, 1, height_ratios=[1.0, 0.82], hspace=0.0)
    xa = (-2.75, 1.5)
    axa, axb = top.subplots(1, 2)

    ax = axa
    setup_ax(ax, xa, (-1.2, 1.2))
    window_top(ax, ylim=1.2, cone_to=-2.75)
    stand_top(ax, labels=False)
    pos = [(1.0, 0.0, 180, "1"), (-0.38, 0.0, 0, "2"), (-D_PERSON, -SIDE_OFF, 0, "3"),
           (-D_PERSON, 0.0, 0, "4, 6"), (-1.5, 0.0, 0, "5")]
    for x, y, face, n in pos:
        person_top(ax, x, y, face, color=FAR, s=0.85)
        ax.text(x, y + 0.34, n, fontsize=SMALL - 0.5, ha="center", va="center", zorder=12,
                bbox=dict(boxstyle="round,pad=0.2" if "," in n else "circle,pad=0.15",
                          fc="white", ec=ts.BLACK, lw=0.5))
    ax.text(-0.72, -0.40,
            "one person, positions in order:\n"
            "1  background (1 m behind)\n"
            "2  before (0.2–0.3 m)\n"
            "3  side 1.0 m (negative control)\n"
            "4  axis 1.0 m      5  axis 1.5 m\n"
            "6  axis 1.0 m: occlusion 10/5/3/1 s",
            fontsize=SMALL - 1, ha="left", va="top", linespacing=1.25)
    ts.panel(ax, "a")

    ax = axb
    setup_ax(ax, xa, (-1.2, 1.2))
    window_top(ax, ylim=1.2, cone_to=-2.75)
    stand_top(ax, labels=False)
    for x, y, t, c in ((-D_PERSON, 0.0, "A", BODY), (-D_PERSON, -SIDE_OFF, "B", FAR),
                       (-D_PERSON, SIDE_OFF, "C", FAR)):
        person_top(ax, x, y, 0, color=c, s=0.85)
        ax.text(x - 0.26, y, t, fontsize=SMALL + 1, ha="right", va="center")
    dim(ax, (-0.55, -SIDE_OFF), (-0.55, 0.0), "0.8 m", side="right", off=0.07)
    dim(ax, (-0.55, 0.0), (-0.55, SIDE_OFF), "0.8 m", side="right", off=0.07)
    ax.text(0.5, 0.95, "N = 1: A\nN = 2: A + B\nN = 3: A + B + C", fontsize=SMALL - 0.5,
            ha="left", va="top")
    ax.text(0.5, -0.75, "empty room\n5 min before\nand after", fontsize=SMALL - 0.5, ha="left",
            va="top", color=ts.GREY)
    ts.panel(ax, "b")

    ax = bot.subplots(1, 1)
    setup_ax(ax, (-1.9, 4.75), (-1.15, 0.85))
    ax.plot([-1.85, 4.6], [0, 0], color=LINE, lw=0.4, ls=(0, (6, 3)), zorder=1)
    stand_top(ax)


    person_top(ax, -D_PERSON, B2_OFF, 0, color=BODY)
    person_top(ax, -D_PERSON, -B2_OFF, 0, color=FAR, s=H_PERSON_B / H_PERSON)
    ax.text(-D_PERSON - 0.22, B2_OFF, "A", fontsize=SMALL + 1, ha="right", va="center")
    ax.text(-D_PERSON - 0.22, -B2_OFF, "B", fontsize=SMALL + 1, ha="right", va="center")
    dim(ax, (-0.55, 0.0), (-0.55, B2_OFF), "", side="right")
    dim(ax, (-0.55, -B2_OFF), (-0.55, 0.0), "", side="right")
    ax.text(-0.5, B2_OFF / 2, "0.3 m", fontsize=SMALL - 1, ha="left", va="center")
    ax.text(-0.5, -B2_OFF / 2, "0.3 m", fontsize=SMALL - 1, ha="left", va="center")
    person_top(ax, GARDEN_REST, 0.0, 180, color=GHOST)
    ax.text(GARDEN_REST, -0.3, "rest / background", fontsize=SMALL, ha="center", va="top",
            color=ts.GREY)
    ax.text(1.1, 0.05, f"← axis {GARDEN_AXIS_AZ:.0f}° (SW)", fontsize=SMALL, ha="left", va="bottom")
    ax.text(0.6, 0.55, "N = 1: A alone;  N = 2: A + B, 0.3 m either side of the axis (B 1.55 m tall)",
            fontsize=SMALL, ha="left", va="center")
    dim(ax, (0, -0.85), (GARDEN_REST, -0.85), "4.0 m", side="below")
    north_arrow(ax, 4.45, -1.0)
    ts.panel(ax, "c")
    return fig


FIGS = {
    "s1_room_setup": s1_room_setup,
    "s2_garden_setup": s2_garden_setup,
    "s3_gestures": s3_gestures,
    "s4_breathing_setup": s4_breathing_setup,
    "s5_presence_counting": s5_presence_counting,
}

CAPTIONS = """# Setup figures - draft captions (EN) and sources

Illustrative schematics. To scale: distances along the axis, antenna height, person height,
window size and the window cone. Schematic / not recorded: room extent, left/right order of the
LC29H and Pixel antennas, the house in the garden.

- **s1_room_setup** - Indoor setup (room, 1st floor, window SW; 17.10). (a) Top view: light stand
  2.0 m from the glass on its axis, LC29H and Pixel 28 cm apart, person on the axis 1.0 m from
  the antennas, facing them; background recordings 1 m behind the stand. Shaded: window cone.
  (b) Side view: antennas 1.10 m; the window cone spans elevations -3...29 deg; a 1.79 m person at
  1.0 m blocks the line of sight below ~35 deg, i.e. the whole cone.
  Source: LOG.md, entry 2026-10-17 (setup, shadow geometry).
- **s2_garden_setup** - Outdoor setup (garden, 24.10). (a) Top view: axis 240 deg (SW), person
  1.0 m from the antennas, rest / background position 4 m on the opposite side (NE).
  (b) Side view: the person blocks the line of sight below ~35 deg on its side; at the rest
  position only below ~10 deg. Source: LOG.md, entry 2026-10-24.
- **s3_gestures** - The eight activities of GPSense (Dong et al. 2024, Sec. 5.2) as performed in
  g1-g4: (a,b) straight-arm swing forward-back, left / right; (c) right arm raised sideways over
  the head; (d) right knee lifted to the waist; (e) squat down (and stay); (f) stand up;
  (g) 360 deg turn (alternating left / right); (h) two steps to the left along the window and
  back. Grey: previous pose; green: moving limb. 50 (room: 100) repetitions per pair, prompt
  every 6 s (walking 8 s); garden in random order.
- **s4_breathing_setup** - Breathing sessions, the same seated geometry indoors and outdoors:
  seated on a wooden chair facing the antennas, sternum 0.50 m from the antenna line, antennas at
  0.75 m; paced 4 s / 4 s, free breathing, 5 s / 5 s. (a) Room (stand 2.0 m from the glass, window
  closed): the window cone passes through the body at 0.81-1.11 m. (b) Garden.
- **s5_presence_counting** - (a) Room, protocol a (presence), one person at successive
  positions: 1 background (1 m behind the stand), 2 before (0.2-0.3 m), 3 side 1.0 m (negative
  control, 0.8 m left of the axis), 4 axis 1.0 m, 5 axis 1.5 m, 6 occlusion time 10/5/3/1 s at
  1.0 m. (b) Room, protocol b (counting): A on the axis 1.0 m, B and C 0.8 m left / right (outside
  the window cone); empty room 5 min before and after. (c) Garden, b2: for N = 2, A and B
  (1.55 m) side by side 1.0 m from the antennas, 0.3 m either side of the axis; 1 vs 2 persons in
  random order, rest 4 m away. (Position of A for N = 1: see the 09.11 log entry.)
"""


DESC = "Schematic figures of the measurement setups, gesture pictograms and breathing / presence / counting layouts."

def main():
    ap = argparse.ArgumentParser(description=DESC)
    ap.add_argument("--only", nargs="*", default=None, help="figure names or prefixes (s1 ... s5)")
    ap.add_argument("--format", choices=["pdf", "png", "both"], default="both")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    ts.apply()
    plt.rcParams["axes.grid"] = False
    fmts = ("pdf", "png") if a.format == "both" else (a.format,)
    names = [n for n in FIGS if not a.only or any(n.startswith(o) for o in a.only)]
    for n in names:
        try:
            fig = FIGS[n]()
            ts.save(fig, os.path.join(a.out, n), formats=fmts, dpi=a.dpi)
        except Exception as e:
            print(f"ERROR {n}: {type(e).__name__}: {e}")
    with open(os.path.join(a.out, "captions_setup.md"), "w", encoding="utf-8") as fh:
        fh.write(CAPTIONS)
    print(f"Done: {len(names)} figures in {a.out}")


if __name__ == "__main__":
    main()