"""Draw the two failure figures from the saved traces (<case>_trace.npz).  CPU only, no simulation.
Run:  .venv/bin/python -B studies/failure_traces/plot_failures.py
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

OUT = Path(__file__).resolve().parent
C = ("t", "s_unw", "X", "Y", "psi", "vx", "vy", "r", "n", "ax", "ay", "gear", "gear_target", "shift_left_ms", "F_r", "F_eng", "Fz_FL", "Fz_FR",
     "Fz_RL", "Fz_RR", "delta", "Fx_cmd", "gear_cmd")
ci = {c: i for i, c in enumerate(C)}

BLUE, GRAY, RED = "#257de0", "#555555", "#ec4647"      # student / teacher (reference, neutral) / failure marker
INK, INK2, GRID, ROAD, EDGE = "#191919", "#666666", "#e6e6e6", "#eeeeee", "#8a8a8a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#b0b0b0", "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False})

CASES = {
    "melbourne": dict(title="Failure 1: the car runs off the track", sub="Melbourne, first lap, 4,189 m from the start line (106 s)",
                      window_s=10.0, map_len=260.0, thr=None),
    "sepang": dict(title="Failure 2: the car slides, and its forward speed drops below the limit", sub="Sepang, second lap, 7,187 m from the start line (186 s)",
                   window_s=10.0, map_len=230.0, thr=5.0),
}


def edges(z):
    th, x, y = z["track_theta"], z["track_x"], z["track_y"]
    nx, ny = -np.sin(th), np.cos(th)
    return (x + z["track_wL"] * nx, y + z["track_wL"] * ny), (x - z["track_wR"] * nx, y - z["track_wR"] * ny)


def draw(case, cfg):
    z = np.load(OUT / f"{case}_trace.npz")
    meta = json.loads(str(z["meta"]))
    L = z["student_log"]; TL = z["teacher_own_log"]
    t, s, X, Y = L[:, ci["t"]], L[:, ci["s_unw"]], L[:, ci["X"]], L[:, ci["Y"]]
    k_end = len(L) - 1
    s_end = s[k_end]
    w0 = np.searchsorted(t, t[k_end] - cfg["window_s"])
    sl = slice(w0, k_end + 1)
    d = s - s_end                                       # metres along the track relative to the failure point (negative = before it)
    tsel = (TL[:, ci["s_unw"]] >= s[w0] - 1.0) & (TL[:, ci["s_unw"]] <= s_end + 40.0)

    fig = plt.figure(figsize=(9.0, 6.2), dpi=100, facecolor="white")
    fig.text(0.02, 0.968, cfg["title"], fontsize=13.5, fontweight="bold", ha="left", va="center")
    fig.text(0.02, 0.930, cfg["sub"], fontsize=10, color=INK2, ha="left", va="center")

    # ---------------- map (left)
    axm = fig.add_axes([0.02, 0.13, 0.45, 0.72])
    (lx, ly), (rx, ry) = edges(z)
    mk = np.flatnonzero(d >= -cfg["map_len"])[0]
    tsel_m = (TL[:, ci["s_unw"]] >= s_end - cfg["map_len"]) & (TL[:, ci["s_unw"]] <= s_end + 30.0)
    px, py = np.r_[X[mk:], TL[tsel_m, ci["X"]]], np.r_[Y[mk:], TL[tsel_m, ci["Y"]]]
    padm = 45.0
    x0, x1, y0, y1 = px.min() - padm, px.max() + padm, py.min() - padm, py.max() + padm
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    box_w = 0.45 * 9.0; box_h = 0.72 * 6.2
    half = max((x1 - x0) / box_w, (y1 - y0) / box_h) * 0.5
    xl, xh, yl, yh = cx - half * box_w, cx + half * box_w, cy - half * box_h, cy + half * box_h
    m = (z["track_x"] > xl - 80) & (z["track_x"] < xh + 80) & (z["track_y"] > yl - 80) & (z["track_y"] < yh + 80)
    # contiguous runs of in-view samples -> road polygons
    idx = np.flatnonzero(m)
    if len(idx):
        runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
        for r in runs:
            if len(r) < 2:
                continue
            poly = np.r_[np.c_[lx[r], ly[r]], np.c_[rx[r], ry[r]][::-1]]
            axm.add_patch(Polygon(poly, closed=True, fc=ROAD, ec="none", zorder=1))
            axm.plot(lx[r], ly[r], color=EDGE, lw=1.1, zorder=2); axm.plot(rx[r], ry[r], color=EDGE, lw=1.1, zorder=2)
    axm.plot(TL[tsel_m, ci["X"]], TL[tsel_m, ci["Y"]], color=GRAY, lw=1.8, zorder=3, solid_capstyle="round")
    axm.plot(X[mk:], Y[mk:], color=BLUE, lw=2.2, zorder=4, solid_capstyle="round")
    axm.plot(X[k_end], Y[k_end], marker="X", ms=11, mfc=RED, mec="white", mew=1.2, ls="none", zorder=6)
    # distance ticks along the network's path (links the map to the panels on the right)
    for dd in (-200.0, -100.0):
        if d[mk] < dd:
            k = np.searchsorted(d, dd)
            axm.plot(X[k], Y[k], marker="o", ms=5, mfc="white", mec=BLUE, mew=1.5, ls="none", zorder=5)
            axm.annotate(f"{int(-dd)} m before", (X[k], Y[k]), xytext=(-10, 9), textcoords="offset points", fontsize=9, color=INK, ha="right", zorder=8,
                         bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
    # direction arrow
    ka = mk + 4
    axm.annotate("", xy=(X[ka + 8], Y[ka + 8]), xytext=(X[ka], Y[ka]), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=0, mutation_scale=16), zorder=7)
    axm.set_xlim(xl, xh); axm.set_ylim(yl, yh); axm.set_aspect("equal", adjustable="box"); axm.axis("off")
    # scale bar
    sb = 50.0
    bx, by = xl + 0.06 * (xh - xl), yl + 0.05 * (yh - yl)
    axm.plot([bx, bx + sb], [by, by], color=INK, lw=2.5, solid_capstyle="butt")
    axm.text(bx + sb / 2, by + 0.025 * (yh - yl), "50 m", ha="center", va="bottom", fontsize=9, color=INK)
    fig.text(0.02, 0.885, "Track seen from above", fontsize=10.5, fontweight="bold", va="center", ha="left")
    # direct labels
    fig.text(0.02, 0.09, "", fontsize=9)
    axm.text(X[k_end], Y[k_end], "  failure", color=RED, fontsize=10, fontweight="bold", ha="left", va="center", zorder=8)

    # ---------------- panels (right)
    gs = dict(left=0.585, right=0.985)
    ys = [0.715, 0.525, 0.335, 0.145]; hh = 0.150
    axs = [fig.add_axes([gs["left"], y, gs["right"] - gs["left"], hh]) for y in ys]
    xr = d[sl]
    ax1, axl, ax2, ax3 = axs
    # speed
    ax1.plot(TL[tsel, ci["s_unw"]] - s_end, TL[tsel, ci["vx"]], color=GRAY, lw=1.8, label="Teacher driving alone")
    ax1.plot(xr, L[sl, ci["vx"]], color=BLUE, lw=2.2, label="Network")
    if cfg["thr"]:
        ax1.axhline(cfg["thr"], color=RED, lw=1.0, ls=(0, (4, 3)))
        ax1.text(-170.0, cfg["thr"] + 1.5, "5 m/s limit", color=RED, fontsize=9, va="bottom", ha="left")
    ax1.set_ylabel("Forward\nspeed (m/s)", fontsize=9.5)
    ax1.legend(loc="lower left", frameon=False, fontsize=9, handlelength=1.6, borderaxespad=0.1, labelcolor=INK)
    # sideways speed (how far the car is sliding across its own heading)
    axl.plot(TL[tsel, ci["s_unw"]] - s_end, np.abs(TL[tsel, ci["vy"]]), color=GRAY, lw=1.8)
    axl.plot(xr, np.abs(L[sl, ci["vy"]]), color=BLUE, lw=2.2)
    axl.set_ylabel("Sideways\nspeed (m/s)", fontsize=9.5)
    # steering
    ax2.plot(TL[tsel, ci["s_unw"]] - s_end, np.degrees(TL[tsel, ci["delta"]]), color=GRAY, lw=1.8)
    ax2.plot(xr, np.degrees(L[sl, ci["delta"]]), color=BLUE, lw=2.2)
    ax2.axhline(0, color=GRID, lw=0.8, zorder=0)
    ax2.set_ylabel("Steering\nangle (deg)", fontsize=9.5)
    # longitudinal force
    ax3.plot(TL[tsel, ci["s_unw"]] - s_end, TL[tsel, ci["Fx_cmd"]] / 1000.0, color=GRAY, lw=1.8)
    ax3.plot(xr, L[sl, ci["Fx_cmd"]] / 1000.0, color=BLUE, lw=2.2)
    ax3.axhline(0, color=GRID, lw=0.8, zorder=0)
    ax3.set_ylabel("Force (kN)\n+ drive / - brake", fontsize=9.5)
    ax3.set_xlabel("Distance along the track relative to the failure point (m)", fontsize=9.5)
    for a in axs:
        a.set_xlim(xr[0], 0); a.grid(axis="y", color=GRID, lw=0.8); a.set_axisbelow(True)
        a.axvline(0, color=RED, lw=1.2)
        a.tick_params(labelsize=9, length=3)
    for a in axs[:3]:
        a.tick_params(labelbottom=False)
    fig.text(gs["left"], 0.885, "Last 10 s before the failure", fontsize=10.5, fontweight="bold", ha="left", va="center")
    fig.text(0.02, 0.012, "Network = the trained driving network, one decision every 20 ms.  Teacher = the optimal-control planner and tracking controller it learned from.\n"
             "Gray is the teacher driving the same track alone, in every view.  All panels share one distance axis.\n"
             "Bottom panel: the teacher brakes in one press; the network lets go of the brake and brakes again.", fontsize=8.3, color=INK2, ha="left", va="bottom", linespacing=1.4)
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"failure_{case}.{ext}", dpi=200 if ext == "png" else None, facecolor="white")
    plt.close(fig)


for c, cfg in CASES.items():
    draw(c, cfg)
print("done")
