#!/usr/bin/env python
"""P2 platform figures (SDD_v2 s10.1, items 1-10) -> results_v2/figures/*.png

    .venv/bin/python -I -B scripts/p2_figs.py

Reads results_v2/p2/p2_data.json (scripts/p2_data.py), results_v2/p2/runs/ (frozen-ruler scorings), data_v2/, params_v2/,
results_v2/gcal/gcal_table.json and the measured-values logs in results_v2/p2/s9/ (pytest -s output).  The physics curves of
figures 3-4 and 7 are evaluated with the ruler's own API / the test oracle (read only; nothing in the hash scope is changed).
"""
import glob
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ruler_v2 import params as prm, track as trk, vehicle as V  # noqa: E402
from ruler_v2.tests import oracle, pinned_tracks, phys_common as pc, test_t_vehicle as tv, tolerances  # noqa: E402
from harness_v2.splits import GROUP_OF  # noqa: E402

FIG = ROOT / "results_v2" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
D = json.loads((ROOT / "results_v2" / "p2" / "p2_data.json").read_text())
TR = D["tracks"]
HF = (ROOT / "RULER_V2.sha256").read_text().split()[0] if (ROOT / "RULER_V2.sha256").exists() else "unfrozen"
STAMP = f"ruler_v2 frozen {HF[:12]} | reference controller | non-official scoring (see report)"
GC = {"train": "#0072B2", "val": "#C84F00", "test": "#6A3FB5"}
GN = {"train": "train", "val": "val", "test": "test"}
WC = ["#0072B2", "#C84F00", "#00805E", "#B5518A"]
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 140, "font.size": 9, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 10, "axes.titleweight": "bold"})
FIGS = {}


def save(fig, name, title):
    fig.text(0.995, 0.003, STAMP, ha="right", va="bottom", fontsize=6.5, color="#666666")
    p = FIG / name
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    FIGS[name] = title
    print("wrote", p.relative_to(ROOT), file=sys.stderr)


def std_series(track):
    rec = json.loads((ROOT / TR[track]["file"]).read_text())
    return {k: np.array(v) for k, v in rec["standard"]["resampled"].items() if isinstance(v, list)}


# ---------------------------------------------------------------- 1 track overview
def fig_tracks():
    names = sorted(GROUP_OF)
    fig, axs = plt.subplots(5, 5, figsize=(15, 16))
    for ax, n in zip(axs.flat, names):
        T = trk.load_track(n)
        pin = pinned_tracks.BY_NAME[n]
        ax.plot(T.x, T.y, color=GC[GROUP_OF[n]], lw=1.6)
        ax.set_aspect("equal")
        ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
        cr = trk.crossings(T)
        for c in cr:
            ax.plot(c["x"], c["y"], "o", mfc="none", mec="k", ms=11, mew=1.5)
        if T.spike_mask is not None and T.spike_mask.any():
            m = T.spike_mask
            idx = np.flatnonzero(m)
            starts = [j for j in idx if not m[(j - 1) % T.N]]
            for st in starts:
                ax.plot(T.x[st], T.y[st], "o", color="#B3261E", ms=4)
        ax.plot(T.x[0], T.y[0], "s", color="k", ms=5)
        k = 6
        ax.annotate("", xy=(T.x[k * 4], T.y[k * 4]), xytext=(T.x[0], T.y[0]),
                    arrowprops=dict(arrowstyle="->", color="k", lw=1.2))
        kap = np.load(ROOT / "data_v2" / "tracks" / n / "curvature_clean.npz")["kappa_clean"]
        rmin_clean = 1.0 / np.max(np.abs(kap))
        ax.set_title(f"{n} [{GN[GROUP_OF[n]]}]", color=GC[GROUP_OF[n]], fontsize=9.5)
        ax.text(0.5, -0.02, f"L={T.length / 1000:.2f} km  w_min={pin['min_w']:.1f} m\n"
                f"R_min raw {pin['R_min']:.1f} -> clean {rmin_clean:.1f} m  v_ref {pin['vbar']:.1f} m/s",
                transform=ax.transAxes, ha="center", va="top", fontsize=7.4)
    fig.suptitle("25 tracks: centreline by group (blue train / orange val / purple test); square+arrow = start line and direction; "
                 "black ring = bridge crossing; red dot = curvature-spike region (cleaned)", fontsize=10, y=0.995)
    fig.tight_layout(rect=(0, 0.01, 1, 0.985))
    save(fig, "f01_tracks.png", "25 tracks overview")


# ---------------------------------------------------------------- 2 lap times
def fig_laps():
    names = sorted(TR, key=lambda n: (["train", "val", "test"].index(TR[n]["group"]), n))
    x = np.arange(len(names))
    fig, axs = plt.subplots(3, 1, figsize=(13, 9.5), sharex=True)
    col = [GC[TR[n]["group"]] if TR[n]["valid"] else "#B3261E" for n in names]
    axs[0].bar(x, [TR[n]["lap2"] for n in names], color=col)
    axs[0].set_ylabel("lap2 [s]"); axs[0].set_ylim(0, 245)
    axs[0].set_title("Reference controller, standard scoring, lap 2 (all 25 valid)")
    for xi, n in zip(x, names):
        axs[0].text(xi, TR[n]["lap2"] + 2, f"{TR[n]['lap2']:.1f}", ha="center", fontsize=6.8, rotation=90)
    axs[1].bar(x, [TR[n]["ratio"] for n in names], color=col)
    axs[1].axhspan(D["thr"]["lap_lo"], D["thr"]["lap_hi"], color="#00805E", alpha=0.12)
    axs[1].axhline(D["thr"]["lap_lo"], color="#00805E", lw=1); axs[1].axhline(D["thr"]["lap_hi"], color="#00805E", lw=1)
    axs[1].set_ylim(0.8, 1.8)
    axs[1].set_ylabel("lap2 / (L / v_ref)")
    axs[1].set_title("Ratio to the reference-profile mean speed; green band = accepted range [0.9, 1.7]")
    for xi, n in zip(x, names):
        axs[1].text(xi, TR[n]["ratio"] + 0.015, f"{TR[n]['ratio']:.2f}", ha="center", fontsize=6.8, rotation=90)
    two = np.array([2 * TR[n]["lap2"] for n in names])
    tl = np.array([TR[n]["T_lim"] for n in names])
    axs[2].bar(x - 0.2, two, 0.4, color="#55606C", label="2 x lap2")
    axs[2].bar(x + 0.2, tl, 0.4, color="#E69F00", label="T_lim = max(400 s, L/10)")
    axs[2].set_ylabel("[s]")
    axs[2].set_title("Time-limit headroom: T_lim vs 2 x lap2 (headroom factor printed)")
    for xi, a, b in zip(x, two, tl):
        axs[2].text(xi, max(a, b) + 8, f"x{b / a:.2f}", ha="center", fontsize=6.8, rotation=90)
    axs[2].legend(loc="upper left", ncol=2)
    axs[2].set_xticks(x)
    axs[2].set_xticklabels(names, rotation=60, ha="right")
    axs[2].set_ylim(0, max(tl.max(), two.max()) * 1.15)
    from matplotlib.patches import Patch
    axs[0].legend(handles=[Patch(color=GC[g], label=g) for g in ("train", "val", "test")], loc="upper left", ncol=3)
    fig.tight_layout()
    save(fig, "f02_laptimes.png", "Reference lap times, ratio band, T_lim headroom")


# ---------------------------------------------------------------- 3 degenerate comparison
def parse_d_log():
    f = ROOT / "results_v2" / "p2" / "s9" / "08.txt"
    txt = f.read_text()
    comp = ["X", "Y", "psi", "vx", "vy", "r", "a_x"]
    rows = []
    for m in re.finditer(r"V2-D1 (S-A'|S-B) (?:seed=(\d+) )?vx0=(\d+):.*?maxdiff(?:\(X,Y,psi,vx,vy,r,a_x\))?=\[([^\]]+)\]", txt):
        rows.append((m.group(1), m.group(2), int(m.group(3)), [float(x) for x in m.group(4).split()]))
    d4 = {}
    for m in re.finditer(r"V2-D4\((\w)\): (.*?)   \(lower bound ([\d.eE+-]+)\)", txt):
        cells = [(c.split(": ")[0], float(c.split(": ")[1])) for c in m.group(2).split(", ")]
        d4[m.group(1)] = (cells, float(m.group(3)))
    return comp, rows, d4


def fig_degenerate():
    comp, rows, d4 = parse_d_log()
    tol = {"X": tolerances.TOL_D_XY, "Y": tolerances.TOL_D_XY, "psi": tolerances.TOL_D_PSI, "vx": tolerances.TOL_D_V,
           "vy": tolerances.TOL_D_V, "r": tolerances.TOL_D_R, "a_x": tolerances.TOL_D_AX}
    fig, axs = plt.subplots(1, 2, figsize=(14, 5.2), gridspec_kw={"width_ratios": [1.1, 1]})
    ax = axs[0]
    mx = np.max(np.array([r[3] for r in rows]), axis=0)
    xs = np.arange(len(comp))
    ax.bar(xs - 0.18, np.maximum(mx, 1e-18), 0.36, color="#0072B2", label="max |v2(D0) - v1| over all D1 sequences")
    ax.bar(xs + 0.18, [tol[c] for c in comp], 0.36, color="#E69F00", label="tolerance (frozen tolerances.py)")
    ax.set_yscale("log"); ax.set_ylim(1e-18, 1e-6)
    ax.set_xticks(xs); ax.set_xticklabels(comp)
    ax.set_title("V2-D1: degenerate configuration D0 vs v1 (per control step), log axis")
    for xi, v, t in zip(xs, mx, [tol[c] for c in comp]):
        ax.text(xi - 0.18, max(v, 1e-18) * 2, f"{v:.1e}", ha="center", fontsize=7, rotation=90)
    ax.legend(fontsize=8, loc="upper right")
    ax = axs[1]
    labels = {"a": "lateral load transfer", "b": "differential (LSD)", "c": "torque curve + engine", "d": "gear shift", "e": "wheel track t_f != t_r"}
    ys = []
    for i, (k, (cells, thr)) in enumerate(sorted(d4.items())):
        vals = [v for _, v in cells]
        ax.plot([i] * len(vals), vals, "o", color="#6A3FB5", alpha=0.8)
        ax.hlines(thr, i - 0.3, i + 0.3, color="#B3261E", lw=2)
        ax.text(i + 0.32, thr, f"bound {thr:g}", va="center", fontsize=7, color="#B3261E")
    ax.set_yscale("log")
    ax.set_xticks(range(len(d4))); ax.set_xticklabels([labels[k] for k in sorted(d4)], rotation=18, ha="right")
    ax.set_title("V2-D4: effect of switching each new feature on\n(dots = every cell, red = required lower bound)")
    ax.set_ylabel("max |d r| [rad/s] or |d vx| [m/s] (see tests)")
    fig.tight_layout()
    save(fig, "f03_degenerate.png", "D0 vs v1 errors vs tolerance; D4 feature effect sizes")
    return {"d1_max": dict(zip(comp, mx.tolist())), "d4": {k: [min(v for _, v in c), thr] for k, (c, thr) in d4.items()}}


# ---------------------------------------------------------------- 4 steering gradient vs roll distribution
def fig_steering():
    p0, _ = pc.make_params()
    rho_mid = p0["roll_dist_f"]
    keys = [("lo", 0.35), ("mid", rho_mid), ("hi", 0.75)]
    col = {"lo": "#0072B2", "mid": "#00805E", "hi": "#C84F00"}
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.8))
    ay = np.linspace(0, 8, 60)
    for k, rho in keys:
        pp = {**p0, "roll_dist_f": rho}
        axs[0].plot(ay, [tv._kus(pp, 22.0, a) * 1e4 for a in ay], color=col[k], label=f"rho_f={rho:.2f}")
    axs[0].set_xlabel("a_y [m/s^2]"); axs[0].set_ylabel("K_us [1e-4 s^2/m]")
    axs[0].set_title("K_us(a_y; rho_f), v=22 m/s")
    axs[0].legend()
    # steady r vs steering
    ax = axs[1]
    for k, rho in keys:
        oo = oracle.t3_params({"roll_dist_f": rho})
        pp, PP = pc.make_params({**tv.OPEN, "roll_dist_f": rho})
        kg = pc.k_T2(pp)
        for v, ls in ((20.0, "-"), (25.0, "--")):
            ds = np.linspace(0.004, 0.03, 14)
            rr = []
            for d in ds:
                ref = pc.steady_vx_oracle(oo, v, d, kg)
                rr.append(ref["r"])
            ax.plot(ds, rr, ls, color=col[k], lw=1.2)
    for i, (v, d) in enumerate(tv.POINTS):
        for k, rho in keys:
            res = tv._t2b_run(k, i)
            ax.plot(d, res["r_sim"], "o", color=col[k], ms=7, mfc="none", mew=1.6)
    ax.set_xlabel("steering delta [rad]"); ax.set_ylabel("steady yaw rate r [rad/s]")
    ax.set_title("Steady r vs delta: oracle (solid 20, dashed 25 m/s), sim (o)")
    # a_max vs rho_f
    ax = axs[2]
    rhos = np.linspace(0.30, 0.80, 26)
    amax, lim, uf, ur = [], [], [], []
    for rho in rhos:
        o = oracle.a_max_oracle(100.0, rho)
        amax.append(o["a_max"]); lim.append(o["limit"])
        P = oracle.t3_params(); P.update(oracle.T3_OVERRIDES); P["roll_dist_f"] = float(rho)
        z = o["sol"]["z"]; Vm = o["V_max"]
        _, ws = oracle.steady_eval(z, 100.0, Vm, P, o["k"])
        use = np.hypot(ws["Fx"], ws["Fy"]) / np.maximum(ws["lim"], 1e-9)
        uf.append(float((np.hypot(ws["Fx"], ws["Fy"])[:2].sum()) / ws["lim"][:2].sum()))
        ur.append(float((np.hypot(ws["Fx"], ws["Fy"])[2:].sum()) / ws["lim"][2:].sum()))
    ax.plot(rhos, amax, "-", color="k", label="a_max (oracle, R=100 m)")
    for k, rho in keys:
        im = tv._impl_case(100.0, k)["a_max"]
        ax.plot(rho, im, "o", color=col[k], ms=8, mfc="none", mew=1.8)
    ax.plot([], [], "o", color="k", mfc="none", label="a_max (implementation, 3 rho_f)")
    ax.set_xlabel("rho_f (front roll-stiffness share)"); ax.set_ylabel("a_max [m/s^2]")
    ax2 = ax.twinx(); ax2.grid(False)
    ax2.plot(rhos, uf, "--", color="#0072B2", lw=1, label="front-axle use at limit")
    ax2.plot(rhos, ur, "--", color="#C84F00", lw=1, label="rear-axle use at limit")
    ax2.set_ylim(0.6, 1.02); ax2.set_ylabel("axle tyre use (sum |F| / sum mu Fz)")
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7, loc="lower center")
    ax.set_title("a_max(rho_f) non-monotone; dashed = axle use")
    fig.tight_layout()
    save(fig, "f04_steering.png", "K_us vs roll distribution, steady r vs delta, a_max(rho_f)")
    i_peak = int(np.argmax(amax))
    return {"rho": rhos.tolist(), "a_max": amax, "front_use": uf, "rear_use": ur, "peak_rho": float(rhos[i_peak]),
            "peak_a": float(amax[i_peak]), "limit_types": sorted(set(lim))}


# ---------------------------------------------------------------- 5 load transfer, g-g
def fig_gg():
    p = prm.load_params()
    s = std_series("suzuka")
    g = 9.80665
    fig = plt.figure(figsize=(15, 9))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1])
    ax = fig.add_subplot(gs[0, :])
    names = ["FL", "FR", "RL", "RR"]
    for i, n in enumerate(names):
        ax.plot(s["s"], s[f"Fz_{n}"] / 1000, color=WC[i], lw=0.9, label=f"Fz {n}")
    ax.set_xlabel("s [m]"); ax.set_ylabel("Fz [kN]")
    ax.set_title("Suzuka lap 2: vertical load on each wheel (reference controller, 1 m samples)")
    ax.legend(ncol=4)
    ax = fig.add_subplot(gs[1, 0])
    sc = ax.scatter(s["a_y"] / g, s["a_x"] / g, c=s["v"] * 3.6, s=3, cmap="viridis")
    th = np.linspace(0, 2 * np.pi, 200)
    mu = 0.5 * (p["mu0_f"] + p["mu0_r"])
    for v, ls in ((30.0, ":"), (60.0, "--"), (80.0, "-")):
        a = mu * (1 + p["ClA"] * 0.5 * 1.225 * v * v / (p["m"] * g))
        ax.plot(a * np.cos(th), a * np.sin(th), ls, color="#B3261E", lw=1, label=f"approx. envelope at {v:.0f} m/s: {a:.2f} g")
    ax.set_aspect("equal"); ax.set_xlabel("a_y [g] (left +)"); ax.set_ylabel("a_x [g]")
    ax.set_title("g-g diagram, colour = speed [km/h]")
    ax.legend(fontsize=6.5, loc="lower right")
    fig.colorbar(sc, ax=ax, shrink=0.8)
    ax = fig.add_subplot(gs[1, 1])
    ax.plot(s["s"], s["use_f"], color=WC[0], lw=0.8, label="front axle")
    ax.plot(s["s"], s["use_r"], color=WC[1], lw=0.8, label="rear axle")
    ax.set_xlabel("s [m]"); ax.set_ylabel("tyre use (sum|F| / sum mu Fz)"); ax.set_ylim(0, 1.05)
    ax.set_title("Axle tyre use along the lap"); ax.legend()
    ax = fig.add_subplot(gs[1, 2])
    ax.hist(s["use_f"], bins=40, alpha=0.6, color=WC[0], label="front")
    ax.hist(s["use_r"], bins=40, alpha=0.6, color=WC[1], label="rear")
    ax.set_xlabel("tyre use"); ax.set_ylabel("samples (1 m)")
    ax.set_title(f"Use distribution (max front {s['use_f'].max():.2f}, rear {s['use_r'].max():.2f})"); ax.legend()
    fig.text(0.01, 0.005, "Envelope circles are an approximation: mu0 mean x (1 + aero downforce / weight); they ignore load sensitivity "
             "and the friction ellipse, so they overstate the true limit.", fontsize=7)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    save(fig, "f05_loads_gg.png", "Wheel loads, g-g, axle tyre use (Suzuka lap 2)")
    Fz = np.stack([s[f"Fz_{n}"] for n in names])
    return {"Fz_min": float(Fz.min()), "Fz_max": float(Fz.max()), "ax_range_g": [float(s["a_x"].min() / g), float(s["a_x"].max() / g)],
            "ay_max_g": float(np.abs(s["a_y"]).max() / g), "use_f_max": float(s["use_f"].max()), "use_r_max": float(s["use_r"].max()),
            "lifted_samples": int((Fz < 1.0).any(axis=0).sum())}


# ---------------------------------------------------------------- 6 powertrain
def fig_power():
    p = prm.load_params()
    OP = oracle.load_params()
    A = D["accel"]
    s = std_series("suzuka")
    fig, axs = plt.subplots(2, 3, figsize=(16, 8.6))
    tc = np.array(p["torque_curve"])
    ax = axs[0, 0]
    ax.plot(tc[:, 0] * 60 / (2 * np.pi), tc[:, 1], color="#0072B2", label="torque [N m] (after BoP)")
    ax.set_xlabel("engine speed [rpm]"); ax.set_ylabel("torque [N m]")
    ax2 = ax.twinx(); ax2.grid(False)
    ax2.plot(tc[:, 0] * 60 / (2 * np.pi), tc[:, 0] * tc[:, 1] / 1000, color="#C84F00", label="crank power [kW]")
    ax2.set_ylabel("power [kW]")
    ax.axvline(p["omega_max"] * 60 / (2 * np.pi), color="#B3261E", ls="--"); ax.axvline(p["omega_idle"] * 60 / (2 * np.pi), color="#888", ls=":")
    ax.set_title("Torque curve and power (fuel cut at dashed red)")
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels(); ax.legend(h1 + h2, l1 + l2, loc="lower center")
    ax = axs[0, 1]
    cols = plt.cm.viridis(np.linspace(0, 0.9, len(p["gears"])))
    for k in range(1, len(p["gears"]) + 1):
        vmax_k = p["omega_max"] * p["R_w"] / (p["gears"][k - 1] * p["i_f"])
        vv = np.linspace(2.0, vmax_k, 200)
        F = [oracle.engine_force(v, k, OP)[0] if isinstance(oracle.engine_force(v, k, OP), tuple) else oracle.engine_force(v, k, OP) for v in vv]
        ax.plot(vv * 3.6, np.array(F) / 1000, color=cols[k - 1], label=f"gear {k} (cut {vmax_k * 3.6:.0f} km/h)")
    v = np.linspace(2, 85, 100)
    drag = 0.5 * 1.225 * p["CdA"] * v * v + p["Crr"] * (p["m"] * 9.80665) if "Crr" in p else 0.5 * 1.225 * p["CdA"] * v * v
    ax.plot(v * 3.6, drag / 1000, "k--", lw=1, label="aero drag (+rolling if in params)")
    ax.set_xlabel("v [km/h]"); ax.set_ylabel("F_eng [kN]")
    ax.set_title("Engine force F_eng(v) by gear, fuel-cut speeds"); ax.legend(fontsize=7)
    ax = axs[0, 2]
    ser = A["series"]
    t = np.array(ser["t"]); vx = np.array(ser["vx"]) * 3.6
    ax.plot(t, vx, color="#0072B2")
    for sh in A["shifts"]:
        ax.axvspan(sh["t"], sh["t"] + A["t_shift_ms"] / 1000, color="#E69F00", alpha=0.6)
    ax.axhline(100, color="#888", ls=":"); ax.axhline(200, color="#888", ls=":")
    ax.plot([A["t_0_100"]], [100], "ko"); ax.plot([A["t_0_200"]], [200], "ko")
    ax.text(A["t_0_100"] + 0.2, 90, f"0-100: {A['t_0_100']:.2f} s", fontsize=8)
    ax.text(A["t_0_200"] + 0.2, 190, f"0-200: {A['t_0_200']:.2f} s", fontsize=8)
    ax.set_xlabel("t [s]"); ax.set_ylabel("v [km/h]"); ax.set_xlim(0, A["t_0_200"] + 3); ax.set_ylim(0, 230)
    ax.set_title("Full-throttle acceleration; orange = torque interruption (50 ms) at each up-shift")
    ax = axs[1, 0]
    ax.step(s["s"], s["gear"], color="#C84F00", where="post")
    ch = np.flatnonzero(np.diff(s["gear"]) != 0)
    ax.plot(s["s"][ch + 1], s["gear"][ch + 1], "k|", ms=8)
    ax.set_xlabel("s [m]"); ax.set_ylabel("gear")
    ax.set_title(f"Suzuka lap 2: gear sequence ({len(ch)} shifts: {int((np.diff(s['gear'])>0).sum())} up, {int((np.diff(s['gear'])<0).sum())} down)")
    ax = axs[1, 1]
    om = s["v"] / p["R_w"] * np.array([p["gears"][int(g) - 1] for g in s["gear"]]) * p["i_f"] * 60 / (2 * np.pi)
    ax.plot(s["s"], om, color="#6A3FB5", lw=0.8)
    ax.axhline(p["omega_max"] * 60 / (2 * np.pi), color="#B3261E", ls="--", label="fuel cut")
    ax.axhline(p["omega_idle"] * 60 / (2 * np.pi), color="#888", ls=":", label="idle floor")
    ax.set_xlabel("s [m]"); ax.set_ylabel("engine speed [rpm] (no-slip estimate)")
    ax.set_title("Suzuka lap 2: engine speed from vx and gear"); ax.legend(fontsize=7)
    ax = axs[1, 2]
    ax.plot(s["s"], s["F_r"] / 1000, color="#00805E", lw=0.8)
    ax.set_xlabel("s [m]"); ax.set_ylabel("F_r [kN] (rear drive force; braking is not part of F_r)")
    ax.set_title("Suzuka lap 2: longitudinal force at the rear axle")
    fig.tight_layout()
    save(fig, "f06_powertrain.png", "Torque curve, F_eng by gear, shifts, acceleration times")
    shs = ", ".join(f"{s_['frm']}->{s_['to']} at {s_['v'] * 3.6:.0f} km/h" for s_ in A["shifts"])
    return {"t_0_100": A["t_0_100"], "t_0_200": A["t_0_200"], "terminal_kmh": A["terminal_kmh"], "lap_shifts": int(len(ch)),
            "shifts_accel": shs}


# ---------------------------------------------------------------- 7 differential
def fig_diff():
    p, P = pc.make_params()
    po, Po = pc.make_params({"F_pre": 0.0, "k_pwr": 0.0})
    rs = np.linspace(-0.6, 0.6, 61)
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6))
    for ax, Fr in zip(axs, (2000.0, 6000.0, 9000.0)):
        out = {}
        for tag, PP in (("lsd", P), ("open", Po)):
            rl, rr = [], []
            for r in rs:
                ws = V.wheel_state(np.array([0, 0, 0, 25.0, 0.0, r]), (0.0, Fr), (0.0, 0.0, 4, 4, 0), PP)
                rl.append(ws["Fx"][2]); rr.append(ws["Fx"][3])
            out[tag] = (np.array(rl), np.array(rr))
        ax.plot(rs, out["lsd"][0] / 1000, color=WC[2], label="F_RL (LSD)")
        ax.plot(rs, out["lsd"][1] / 1000, color=WC[3], label="F_RR (LSD)")
        ax.plot(rs, out["open"][0] / 1000, "--", color="#444", label="F_RL = F_RR (open)")
        ax.plot(rs, out["open"][1] / 1000, ":", color="#444")
        ax.set_xlabel("yaw rate r [rad/s] (left turn +)"); ax.set_ylabel("wheel drive force [kN]")
        ax.set_title(f"vx=25 m/s, F_r = {Fr / 1000:.0f} kN")
        ax.legend(fontsize=7)
    fig.suptitle("Rear differential: LSD bias moves drive force to the inner (slow) wheel; the open differential splits it equally "
                 "(V2-P7)", y=1.02, fontsize=10)
    fig.tight_layout()
    save(fig, "f07_diff.png", "LSD vs open differential rear drive forces")


# ---------------------------------------------------------------- 8 robustness
def fig_robust():
    test4 = D["pooled"]["tracks"]
    sc = D["scenario_names"]
    fig = plt.figure(figsize=(16, 9))
    gs = fig.add_gridspec(2, 4, height_ratios=[1, 1.1])
    ax = fig.add_subplot(gs[0, :2])
    x = np.arange(len(sc))
    w = 0.2
    for i, t in enumerate(test4):
        ps = TR[t]["off"]["per_scenario"]
        rate = [ps[s]["rate"] for s in sc]
        lo = [ps[s]["wilson_lo"] for s in sc]
        ax.bar(x + (i - 1.5) * w, rate, w, color=GC["test"], alpha=0.35 + 0.18 * i, label=t)
        ax.plot(x + (i - 1.5) * w, lo, "_", color="k", ms=9)
    ax.set_xticks(x); ax.set_xticklabels([s.split("_", 1)[0] + "\n" + s.split("_", 1)[1] for s in sc], fontsize=7.5)
    ax.set_ylim(0.6, 1.02); ax.set_ylabel("valid fraction (40 runs per cell)")
    ax.set_title("Valid rate per scenario and track (tick = Wilson 95% lower bound)")
    ax.legend(ncol=4, fontsize=7, loc="lower left")
    ax = fig.add_subplot(gs[0, 2:])
    names = test4 + ["pooled (1120 runs)"]
    rv = [TR[t]["off"]["R_valid"] for t in test4] + [D["pooled"]["R_valid"]]
    rl = [TR[t]["off"]["R_lo"] for t in test4] + [D["pooled"]["R_lo"]]
    ax.barh(range(len(names)), rv, color=GC["test"], alpha=0.5, label="R_valid")
    ax.plot(rl, range(len(names)), "k|", ms=14, mew=2, label="R_lo (Wilson 95%)")
    for i, (a, b) in enumerate(zip(rv, rl)):
        ax.text(0.905, i, f"{a:.3f} / {b:.3f}", va="center", fontsize=8, color="k")
    ax.set_yticks(range(len(names))); ax.set_yticklabels(names); ax.set_xlim(0.9, 1.0)
    ax.invert_yaxis(); ax.set_xlabel("R_valid and R_lo (280 runs per track)")
    ax.set_title("Robustness score per test track (not combined with lap time)"); ax.legend(loc="lower right", fontsize=7, bbox_to_anchor=(1.0, 0.0))
    # failure map
    fl = D["fails"]
    for j, t in enumerate(test4):
        ax = fig.add_subplot(gs[1, j])
        T = trk.load_track(t)
        ax.plot(T.x, T.y, color="#BBBBBB", lw=1.2)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
        mk = {"O1_mu_front": ("o", "#0072B2"), "O2_mu_rear": ("s", "#C84F00"), "O4_mu_common_wide": ("^", "#00805E")}
        n_f = 0
        for f in fl:
            if f["track"] != t or f["replay_s"] is None:
                continue
            i = int(round(f["replay_s"] / T.ds)) % T.N
            m, c = mk.get(f["scenario"], ("x", "#B3261E"))
            ax.plot(T.x[i], T.y[i], m, color=c, ms=7, mfc="none", mew=1.5)
            n_f += 1
        ax.set_title(f"{t}: {n_f} invalid runs located")
    h = [plt.Line2D([], [], marker=m, color=c, ls="", mfc="none", label=k) for k, (m, c) in mk.items()]
    fig.legend(handles=h, loc="lower center", ncol=4, fontsize=8)
    fig.suptitle("Off-model robustness of the reference controller (7 scenarios x 40 runs per track)", y=0.995)
    fig.tight_layout(rect=(0, 0.04, 1, 0.98))
    save(fig, "f08_robust.png", "Off-model robustness: per scenario, Wilson lower bound, failure map")


# ---------------------------------------------------------------- 9 calibration
def fig_calib():
    G = json.loads((ROOT / "results_v2" / "gcal" / "gcal_table.json").read_text())
    rows = []
    txt = (ROOT / "report" / "gcal_v2.md").read_text()
    for line in txt.splitlines():
        if not line.startswith("| TOL-") and not line.startswith("| THR-"):
            continue
        c = [x.strip() for x in re.split(r"(?<!\\)\|", line.strip("|"))]
        if len(c) < 6 or not re.fullmatch(r"(TOL|THR)-[A-Z0-9-]+", c[0]):
            continue
        m = re.match(r"^([\d.]+e?-?\d*)$", c[2])
        e = re.match(r"^([\d.]+e[+-]\d+|0)", c[4])
        if not (m and e):
            continue
        rows.append((c[0], float(c[2]), float(e.group(1))))
    seen, uniq = set(), []
    for r in rows:
        if r[0] in seen or r[2] == 0:
            continue
        seen.add(r[0]); uniq.append(r)
    uniq = [r for r in uniq if r[0].startswith("TOL-")]
    uniq.sort(key=lambda r: r[1] / r[2])
    fig, ax = plt.subplots(figsize=(10, 0.28 * len(uniq) + 2))
    print("calib rows", len(uniq), file=sys.stderr)
    y = np.arange(len(uniq))
    ax.scatter([r[2] for r in uniq], y, color="#0072B2", label="measured error E (G-CAL)", zorder=3)
    ax.scatter([r[1] for r in uniq], y, color="#E69F00", marker="|", s=160, label="provisional tolerance", zorder=3)
    for yi, r in zip(y, uniq):
        ax.plot([r[2], r[1]], [yi, yi], color="#BBBBBB", lw=1, zorder=1)
    ax.set_xscale("log"); ax.set_yticks(y); ax.set_yticklabels([r[0] for r in uniq], fontsize=7.5)
    ax.set_xlabel("relative error / absolute error in the unit of each constant (log)")
    ax.set_title("G-CAL: measured error E vs provisional tolerance (r10/r11 tightened values are in tolerances.py)")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    save(fig, "f09_calibration.png", "G-CAL measured error vs provisional tolerance")
    return {"n_rows": len(uniq)}


# ---------------------------------------------------------------- 10 compute time
def fig_compute():
    f = ROOT / "results_v2" / "p2" / "s9" / "09.txt"
    txt = f.read_text() if f.exists() else ""
    m1 = re.search(r"S5 inproc\s+t_v1=([\d.]+)s t_v2\(D0\)=([\d.]+)s t_v2\(default\)=([\d.]+)s", txt)
    m2 = re.search(r"S5 closed\s+W_v1=([\d.]+)s W_v2=([\d.]+)s ratio=([\d.]+)", txt)
    m3 = re.search(r"S5 cold\s+([\d.]+)s \(imports ([\d.]+)s\)", txt)
    out = {}
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.2))
    if m1 and m2 and m3:
        t1, t2d, t2 = map(float, m1.groups()); w1, w2, ratio = map(float, m2.groups()); cold = float(m3.group(1))
        ax = axs[0]
        ax.bar(["v1", "v2 (D0)", "v2 (default)"], [t1, t2d, t2], color=["#888888", "#0072B2", "#0072B2"])
        ax.axhline(min(7 * t1, 1.5), color="#B3261E", ls="--"); ax.text(2.4, min(7 * t1, 1.5), "limit min(7 t_v1, 1.5 s)", ha="right", va="bottom", fontsize=7, color="#B3261E")
        ax.set_ylabel("one lap, simulator only [s]"); ax.set_title(f"In-process lap time (v2/v1 = {t2d / t1:.2f} at D0)")
        ax = axs[1]
        ax.bar(["v1", "v2"], [w1, w2], color=["#888888", "#0072B2"]); ax.axhline(30, color="#B3261E", ls="--")
        ax.text(1.4, 30, "limit 30 s", ha="right", va="bottom", fontsize=7, color="#B3261E")
        ax.set_ylabel("closed-loop standard scoring [s]"); ax.set_title(f"Closed loop wall clock (ratio {ratio:.2f})")
        ax = axs[2]
        ax.bar(["cold start"], [cold], color="#6A3FB5"); ax.axhline(120, color="#B3261E", ls="--")
        ax.text(0.4, 120, "limit 120 s", ha="right", va="bottom", fontsize=7, color="#B3261E")
        ax.set_ylabel("first Simulator + first step [s]"); ax.set_title("Cold start (empty numba cache)")
        out = dict(t_v1=t1, t_v2_d0=t2d, t_v2=t2, W_v1=w1, W_v2=w2, ratio=ratio, cold=cold)
    else:
        for ax in axs:
            ax.text(0.5, 0.5, "S5 log missing", ha="center", transform=ax.transAxes)
    fig.suptitle("Compute time (V2-S5); wall-clock limits are provisional and this host was not quiet (see report)", y=1.03, fontsize=10)
    fig.tight_layout()
    save(fig, "f10_compute.png", "Compute time t_v2/t_v1, closed loop, cold start")
    return out


def main():
    extra = {}
    fig_tracks()
    fig_laps()
    extra["degenerate"] = fig_degenerate()
    extra["steering"] = fig_steering()
    extra["loads"] = fig_gg()
    extra["power"] = fig_power()
    fig_diff()
    fig_robust()
    extra["calib"] = fig_calib()
    extra["compute"] = fig_compute()
    (ROOT / "results_v2" / "p2" / "figdata.json").write_text(json.dumps(dict(figs=FIGS, extra=extra), indent=1))
    print(f"P2 FIGS OK n={len(FIGS)} ruler={HF[:12]}")


if __name__ == "__main__":
    main()
