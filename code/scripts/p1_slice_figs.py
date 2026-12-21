"""P1 slice figures -> report/slice/*.png.  Reads report/slice/{slice_data.json,suzuka_lap2.npz} (written by
scripts/p1_slice.py) and data_v2/.   Run:  .venv/bin/python -I -B scripts/p1_slice_figs.py
Every figure is stamped "P1 slice - ruler UNFROZEN - not a leaderboard result"."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

from harness_v2.splits import GROUP_OF  # noqa: E402
from ruler_v2 import track as trk  # noqa: E402

OUT = ROOT / "report" / "slice"
D = json.loads((OUT / "slice_data.json").read_text())
Z = np.load(OUT / "suzuka_lap2.npz")
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
GROUP_C = {"train": "#2a78d6", "val": "#eb6834", "test": "#4a3aa7"}
WHEEL_C = {"FL": "#2a78d6", "FR": "#eb6834", "RL": "#1baf7a", "RR": "#e87ba4"}
STAMP = "P1 slice - ruler UNFROZEN - not a leaderboard result"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110,
                     "savefig.facecolor": "#fcfcfb", "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb"})


def stamp(fig):
    fig.text(0.995, 0.005, STAMP, ha="right", va="bottom", fontsize=7.5, color=MUTED)


def edges(T, step=4):
    i = np.r_[np.arange(0, T.N, step), 0]
    nx, ny = -np.sin(T.theta[i]), np.cos(T.theta[i])
    return (T.x[i] + T.wL[i] * nx, T.y[i] + T.wL[i] * ny), (T.x[i] - T.wR[i] * nx, T.y[i] - T.wR[i] * ny)


def fig_line():
    T = trk.load_track("suzuka")
    (lx, ly), (rx, ry) = edges(T)
    fig, ax = plt.subplots(figsize=(11, 6.2))
    for e in ((lx, ly), (rx, ry)):
        ax.plot(*e, color=MUTED, lw=0.9)
    ax.fill(np.r_[lx, rx[::-1]], np.r_[ly, ry[::-1]], color="#ecebe6", zorder=0)
    x, y, v = Z["X"], Z["Y"], Z["vx"] * 3.6
    pts = np.stack([x, y], 1)[:, None, :]
    lc = LineCollection(np.concatenate([pts[:-1], pts[1:]], 1), cmap="Blues", norm=plt.Normalize(-90, 245), lw=2.2)
    lc.set_array(v[:-1])
    ax.add_collection(lc)
    cb = fig.colorbar(lc, ax=ax, fraction=0.025, pad=0.01)
    cb.set_ticks([50, 100, 150, 200])
    cb.set_label("speed [km/h]")
    ax.set_aspect("equal")
    ax.set_title("Suzuka, lap 2 - racing line of the reference controller v2 (centerline follower)", loc="left", color=INK)
    c = D["suzuka"]["crossings"][0]
    ax.plot(x[0], y[0], "o", color="#eb6834", ms=7)
    ax.annotate("start / finish", (x[0], y[0]), xytext=(10, 10), textcoords="offset points", color=INK2)
    # zoom inset on the crossover bridge
    ins = ax.inset_axes([0.02, 0.02, 0.34, 0.40])
    for e in ((lx, ly), (rx, ry)):
        ins.plot(*e, color=MUTED, lw=0.9)
    ins.fill(np.r_[lx, rx[::-1]], np.r_[ly, ry[::-1]], color="#ecebe6", zorder=0)
    lc2 = LineCollection(np.concatenate([pts[:-1], pts[1:]], 1), cmap="Blues", norm=plt.Normalize(-90, 245), lw=2.6)
    lc2.set_array(v[:-1])
    ins.add_collection(lc2)
    R = 120
    ins.set_xlim(c["x"] - R, c["x"] + R)
    ins.set_ylim(c["y"] - R * 0.8, c["y"] + R * 0.8)
    ins.set_aspect("equal")
    ins.set_xticks([])
    ins.set_yticks([])
    ins.grid(False)
    ins.set_title(f"crossover bridge (s = {c['s_a']:.0f} / {c['s_b']:.0f} m, {c['angle_deg']:.0f} deg)", fontsize=8, color=INK2)
    ax.indicate_inset_zoom(ins, edgecolor=INK2)
    ax.grid(False)
    stamp(fig)
    fig.savefig(OUT / "fig1_suzuka_line.png", bbox_inches="tight")
    plt.close(fig)


def fig_v_gear():
    s = Z["s"]
    fig, (a, b) = plt.subplots(2, 1, figsize=(11, 5.6), sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1]))
    a.plot(s, Z["vx"] * 3.6, color="#2a78d6", lw=1.6)
    a.set_ylabel("v [km/h]")
    a.set_title(f"Suzuka lap 2: v(s) and gear(s)   lap time {D['suzuka']['lap2']:.3f} s, valid={D['suzuka']['valid']}", loc="left", color=INK)
    b.step(s, Z["gear"], where="post", color="#eb6834", lw=1.4)
    sh = Z["shift_left_ms"] > 0
    b.fill_between(s, 0.5, 6.5, where=sh, color="#eb6834", alpha=0.25, step="post", lw=0)
    b.set_ylim(0.5, 6.7)
    b.set_yticks(range(1, 7))
    b.set_ylabel("gear")
    b.set_xlabel("s [m]  (shaded = torque interruption)")
    stamp(fig)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(OUT / "fig2_v_gear.png")
    plt.close(fig)


def fig_accel():
    A = D["accel"]["series"]
    t = np.array(A["t"])
    v = np.array(A["vx"]) * 3.6
    n = t <= D["accel"]["t_0_200"] + 1.0
    fig, (a, b, c) = plt.subplots(3, 1, figsize=(11, 7), sharex=True, gridspec_kw=dict(height_ratios=[2, 1.2, 1]))
    a.plot(t[n], v[n], color="#2a78d6", lw=1.8)
    for lvl, tt in ((100, D["accel"]["t_0_100"]), (200, D["accel"]["t_0_200"])):
        a.axhline(lvl, color=MUTED, lw=0.8, ls=":")
        a.plot(tt, lvl, "o", color="#eb6834", ms=7)
        a.annotate(f"0-{lvl} km/h: {tt:.2f} s", (tt, lvl), xytext=(8, -14), textcoords="offset points", color=INK)
    for sdat in D["accel"]["shifts"]:
        if sdat["t"] <= t[n].max():
            a.axvspan(sdat["t"], sdat["t"] + 0.05, color="#eb6834", alpha=0.35, lw=0)
            a.annotate(f"{sdat['frm']}>{sdat['to']}", (sdat["t"], 8), fontsize=8, color=INK2, xytext=(2, 0), textcoords="offset points")
    a.set_ylabel("v [km/h]")
    a.set_title("Straight-line acceleration from standstill (gear 1, full throttle command), shifts shaded", loc="left", color=INK)
    b.plot(t[n], np.array(A["F_r"])[n] / 1000, color="#1baf7a", lw=1.4, label="rear drive force F_r")
    b.plot(t[n], np.array(A["F_eng"])[n] / 1000, color=MUTED, lw=1.0, ls="--", label="engine force F_eng")
    b.set_ylabel("force [kN]")
    b.legend(frameon=False, loc="upper right", fontsize=8)
    c.plot(t[n], np.array(A["omega_e"])[n] * 60 / (2 * np.pi), color="#4a3aa7", lw=1.3)
    c.axhline(D["accel"]["omega_max"] * 60 / (2 * np.pi), color="#e34948", lw=1, ls="--")
    c.annotate("fuel cut 8000 rpm", (0.2, D["accel"]["omega_max"] * 60 / (2 * np.pi)), xytext=(0, -11), textcoords="offset points", fontsize=8, color=INK2)
    c.set_ylabel("engine [rpm]")
    c.set_xlabel("t [s]")
    stamp(fig)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(OUT / "fig3_accel.png")
    plt.close(fig)


def fig_fz():
    s = Z["s"]
    fig, (a, b) = plt.subplots(2, 1, figsize=(11, 6), sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1]))
    for w in ("FL", "FR", "RL", "RR"):
        a.plot(s, Z[f"Fz_{w}"] / 1000, color=WHEEL_C[w], lw=1.0, label=w)
    a.set_ylabel("wheel load Fz [kN]")
    a.legend(ncol=4, frameon=False, loc="upper right")
    a.set_title("Suzuka lap 2: four-wheel vertical load (longitudinal + lateral transfer + downforce)", loc="left", color=INK)
    b.plot(s, Z["ay"], color="#4a3aa7", lw=1.0, label="a_y")
    b.plot(s, Z["ax"], color="#eda100", lw=0.9, label="a_x")
    b.legend(ncol=2, frameon=False, loc="upper right", fontsize=8)
    b.set_ylabel("accel [m/s^2]")
    b.set_xlabel("s [m]")
    stamp(fig)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(OUT / "fig4_fz.png")
    plt.close(fig)


def fig_fz_corner():
    s = Z["s"]
    i = int(np.argmax(np.abs(Z["ay"])))
    j = np.arange(max(0, i - 60), min(len(s), i + 60))
    ws = ("FL", "FR", "RL", "RR")
    fig, a = plt.subplots(figsize=(5.6, 4))
    vals = [Z[f"Fz_{w}"][i] / 1000 for w in ws]
    a.bar(ws, vals, color=[WHEEL_C[w] for w in ws])
    for k, vv in enumerate(vals):
        a.text(k, vv + 0.1, f"{vv:.2f}", ha="center", color=INK2)
    a.set_ylabel("Fz [kN]")
    a.set_title(f"Peak-lateral point: s = {s[i]:.0f} m, a_y = {Z['ay'][i]:.1f} m/s^2", loc="left", fontsize=10, color=INK)
    stamp(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / "fig4b_fz_corner.png")
    plt.close(fig)


def fig_tracks():
    names = sorted(GROUP_OF)
    fig, axs = plt.subplots(5, 5, figsize=(11, 11.4))
    for ax, nm in zip(axs.ravel(), names):
        T = trk.load_track(nm)
        g = GROUP_OF[nm]
        ax.plot(np.r_[T.x, T.x[0]], np.r_[T.y, T.y[0]], color=GROUP_C[g], lw=1.6)
        for c in D["tracks"][nm]["crossings"]:
            x, y, _ = T.pose(c[0])
            ax.plot(x, y, "o", mfc="none", mec=INK, ms=9)
        if T.spike_mask is not None and T.spike_mask.any():
            idx = np.flatnonzero(T.spike_mask)
            ax.plot(T.x[idx], T.y[idx], ".", color="#e34948", ms=2.5)
        ax.set_aspect("equal")
        ax.axis("off")
        r = D["tracks"][nm]
        ax.set_title(f"{nm}  {T.length / 1000:.2f} km", fontsize=9, color=INK)
        ax.text(0.5, -0.02, f"ref lap {r['lap2']:.0f} s", transform=ax.transAxes, ha="center", va="top", fontsize=8, color=INK2)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color=GROUP_C["train"], lw=2, label="train (17)"), Line2D([], [], color=GROUP_C["val"], lw=2, label="validation (4)"),
         Line2D([], [], color=GROUP_C["test"], lw=2, label="test (4)"),
         Line2D([], [], marker="o", mfc="none", mec=INK, ls="", label="crossing"),
         Line2D([], [], marker=".", color="#e34948", ls="", label="curvature spike region (cleaned)")]
    fig.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=5, frameon=False)
    fig.suptitle("25 TUMFTM tracks (north-up, same scale per tile NOT preserved)", y=0.995, x=0.02, ha="left", fontsize=11, color=INK)
    stamp(fig)
    fig.tight_layout(rect=(0, 0.01, 1, 0.93))
    fig.savefig(OUT / "fig5_tracks.png")
    plt.close(fig)


if __name__ == "__main__":
    fig_line(); fig_v_gear(); fig_accel(); fig_fz(); fig_fz_corner(); fig_tracks()
    print("FIGS OK", sorted(p.name for p in OUT.glob("*.png")))
