"""P1 minimal visible slice (SDD_v2 s8.4): run the v2 ruler in-process and write the data the figures and the
DEMO read.  Re-runnable:   .venv/bin/python -I -B scripts/p1_slice.py

Writes (all UNFROZEN, never results_v2/):
  report/slice/slice_data.json   scalars, acceleration curve, per-track reference-controller summary, performance
  report/slice/suzuka_lap2.npz   lap-2 log of the Suzuka run (control-step rows, see Simulator.LOG_COLS)
Runs:  (1) Suzuka, reference controller, two laps, lap 2 counted;  (2) straight-line 0-200 km/h and top speed
(vector level, V2-P5 test controller; during a shift it repeats gear_target, T.1.8 row 7);  (3) reference
controller on all 25 tracks;  (4) wall-clock of two Suzuka laps WITHOUT the controller (replayed commands, median
of 5) next to v1's, plus cold start.  CPU only, single process.
"""
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))          # appended: never shadows stdlib / installed packages (-I drops the script dir)

import numpy as np  # noqa: E402

from ruler_v2 import params as prm, sim, track as trk, vehicle as V, inputs  # noqa: E402
from ruler_v2.controllers.reference import ReferenceController  # noqa: E402
from harness_v2.splits import GROUP_OF, TEST_PUBLIC, TEST_FRESH  # noqa: E402

OUT = ROOT / "report" / "slice"
UP_FRAC = 0.97


def run_track(name, record=False):
    T = trk.load_track(name)
    c = ReferenceController(name)
    controls = []

    def pol(o):
        a = c.act(o)
        controls.append(a)
        return a
    t0 = time.perf_counter()
    res = sim.run_policy(pol, T, record=record)
    wall = time.perf_counter() - t0
    return T, res, controls, wall


def accel_run(p, P, t_max=70.0, v_stop=None):
    """Straight-line vector-level run from vx = 0, gear 1 (V2-P5 test controller).  Returns 1 ms-resolution
    arrays and the interpolated 100/200 km/h times."""
    h = prm.H_STEP
    x = np.zeros(6)
    aux = (0.0, 0.0, 1, 1, 0)
    Fk = 0.0
    prev = (0.0, 0.0)
    rows = []
    t = 0.0
    t100 = t200 = None
    N = len(p["gears"])
    n = 0
    while t < t_max:
        Fp = Fk
        Fk = min(Fk + p["Fx_dot_max"] * prm.DT_CTRL, p["Fd_max"])
        k, ks, tau = int(aux[2]), int(aux[3]), int(aux[4])
        w = float(V.omega_e(x[3], k, P))
        cmd = ks if tau > 0 else k
        if tau == 0 and w >= UP_FRAC * p["omega_max"] and k < N:
            cmd = k + 1
        rsn = inputs.check((0.0, Fk, cmd), (0.0, Fp, 0), aux, P, vx=x[3])
        assert rsn is None, rsn
        aux = inputs.apply_gear_cmd(aux, cmd, x[3], P)
        for _ in range(20):
            ws = V.wheel_state(x, (0.0, Fk), aux, P)
            rows.append((t, x[3], int(aux[2]), int(aux[3]), int(aux[4]), ws["F_r"], ws["F_eng"],
                         float(V.omega_e(x[3], int(aux[2]), P)), ws["a_x"]))
            xo = x
            x, aux = V.rk4_step(x, (0.0, Fk), aux, P, h)
            t += h
            if t100 is None and x[3] >= 100 / 3.6:
                t100 = t - h + h * (100 / 3.6 - xo[3]) / (x[3] - xo[3])
            if t200 is None and x[3] >= 200 / 3.6:
                t200 = t - h + h * (200 / 3.6 - xo[3]) / (x[3] - xo[3])
        n += 1
        if v_stop and x[3] * 3.6 >= v_stop and t200 is not None:
            break
    return np.array(rows), t100, t200


def top_speed(p, P):
    """Terminal speed with full throttle command, top gear reached by the test controller (fuel cut included)."""
    rows, _, _ = accel_run(p, P, t_max=90.0)
    v = rows[-2000:, 1]
    return float(v[-1]), float(np.max(rows[:, 1])), rows


def timing(T, controls):
    """Wall-clock of replaying the recorded commands (no controller)."""
    ts = []
    for _ in range(5):
        s = sim.Simulator(T)
        t0 = time.perf_counter()
        for d, F, g in controls:
            s.step(d, F, g)
            if s.finished:
                break
        ts.append(time.perf_counter() - t0)
    return statistics.median(ts), ts, s.result()


def v1_timing():
    """v1 single-track simulator on its own reference controller's commands (Suzuka, 2 laps)."""
    from ruler import sim as s1, track as t1, params as p1
    from ruler.controllers.reference import ReferenceController as R1
    T1 = t1.load_track("suzuka", ROOT / "data" / "tracks")
    c1 = R1("suzuka")
    ctr = []
    s1.warmup(T1)
    s = s1.Simulator(T1)
    t0 = time.perf_counter()
    while not s.finished:
        a = c1.act(s.obs())
        ctr.append(a)
        s.step(*a)
    w_cl = time.perf_counter() - t0
    r1 = s.result()
    ts = []
    for _ in range(5):
        s = s1.Simulator(T1)
        t0 = time.perf_counter()
        for a in ctr:
            s.step(*a)
            if s.finished:
                break
        ts.append(time.perf_counter() - t0)
    return dict(replay_median_s=statistics.median(ts), closed_loop_s=w_cl, lap2=r1["lap2"], steps=len(ctr))


def cold_start():
    code = ("import time,sys; sys.path.append(%r); t=time.perf_counter();"
            "from ruler_v2 import sim, track as trk; T=trk.load_track('suzuka'); s=sim.Simulator(T);"
            "s.step(0.0,0.0,s.gear0); print(time.perf_counter()-t)" % str(ROOT))
    import os
    env = {k: v for k, v in os.environ.items() if k != "NUMBA_CACHE_DIR"}   # empty private cache -> true cold start
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, cwd="/tmp", env=env)
    return float(r.stdout.strip().splitlines()[-1])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = prm.load_params()
    P = prm.params_array(p)
    T0 = trk.load_track("suzuka")
    sim.warmup(T0)

    # (1) Suzuka, two laps, lap 2 counted ------------------------------------------------------------
    T, res, controls, wall_cl = run_track("suzuka", record=True)
    L = T.length
    lg = res["log"]
    cols = {c: lg[:, i] for i, c in enumerate(res["log_cols"])}
    tc1, tc2 = res["t_cross"]
    sel = (cols["t"] >= tc1) & (cols["t"] <= tc2 + 0.02)
    lap2 = {c: v[sel] for c, v in cols.items()}
    lap2["s"] = lap2["s_unw"] - L
    np.savez(OUT / "suzuka_lap2.npz", **lap2)
    cr = trk.crossings(T)

    # (2) acceleration + top speed -------------------------------------------------------------------
    rows, t100, t200 = accel_run(p, P, t_max=20.0, v_stop=215.0)
    v_term, v_peak, long_rows = top_speed(p, P)
    shifts = []
    tau = rows[:, 4]
    for i in range(1, len(rows)):
        if tau[i] > 0 and tau[i - 1] == 0:
            shifts.append(dict(t=float(rows[i, 0]), v=float(rows[i, 1]), frm=int(rows[i, 2]), to=int(rows[i, 3])))
    # energy lower bound (V2-P5 anchor i)
    tc = np.array(p["torque_curve"])
    Ppk = float(np.max(tc[:, 0] * tc[:, 1]))
    e100 = 0.5 * p["m"] * (100 / 3.6) ** 2 / (p["eta"] * Ppk)
    e200 = 0.5 * p["m"] * (200 / 3.6) ** 2 / (p["eta"] * Ppk)
    ds = 5
    acc = {k: [round(float(x), 5) for x in rows[::ds, i]] for i, k in
           enumerate(["t", "vx", "gear", "gear_target", "shift_left", "F_r", "F_eng", "omega_e", "ax"])}

    # (3) reference controller on all 25 tracks -------------------------------------------------------
    per_track = {}
    names = sorted(GROUP_OF)
    for nm in names:
        Tn, rn, ctr, w = run_track(nm)
        crn = trk.crossings(Tn)
        per_track[nm] = dict(group=GROUP_OF[nm], valid=bool(rn["valid"]), lap2=rn["lap2"], reason=rn["reason"],
                             s_violation=rn["s_violation"], length=Tn.length, min_margin=rn["min_margin"],
                             crossings=[[a, b] for a, b in [(c["s_a"], c["s_b"]) for c in crn]],
                             wall_cl_s=w, n_shifts=rn["n_shifts"],
                             test_kind=("public" if nm in TEST_PUBLIC else "fresh" if nm in TEST_FRESH else None))
        print(f"{nm:14s} {GROUP_OF[nm]:5s} valid={rn['valid']!s:5s} lap2={rn['lap2']}  {rn['reason']}", file=sys.stderr)

    # (4) performance -----------------------------------------------------------------------------------
    med, ts, rr = timing(T0, controls)
    v1 = v1_timing()
    cold = cold_start()

    out = dict(
        ruler_status="UNFROZEN", note="P1 slice, not frozen, not a leaderboard result",
        suzuka=dict(valid=res["valid"], lap2=res["lap2"], t_cross=res["t_cross"], reason=res["reason"],
                    min_margin=res["min_margin"], min_margin_lap2=res["min_margin_lap2"], steps=res["steps"],
                    n_shifts=res["n_shifts"], track_length=L, v_max_kmh=float(cols["vx"].max() * 3.6),
                    v_min_kmh=float(cols["vx"].min() * 3.6), gears_used=sorted(set(int(g) for g in cols["gear"])),
                    crossings=[dict(s_a=c["s_a"], s_b=c["s_b"], x=c["x"], y=c["y"], angle_deg=c["angle_deg"]) for c in cr],
                    lap2_Fz_min=float(min(lap2[f"Fz_{w}"].min() for w in ("FL", "FR", "RL", "RR"))),
                    lap2_max_abs_ay=float(np.abs(lap2["ay"]).max()), lap2_max_abs_ax=float(np.abs(lap2["ax"]).max()),
                    lap2_n_shifts=int(((lap2["shift_left_ms"][1:] > 0) & (lap2["shift_left_ms"][:-1] == 0)).sum())),
        accel=dict(t_0_100=t100, t_0_200=t200, terminal_kmh=v_term * 3.6, peak_kmh=v_peak * 3.6,
                   energy_bound_100=e100, energy_bound_200=e200, shifts=shifts,
                   torque_interruption_ms_total=int(sum(1 for r in rows if r[4] > 0)), series=acc,
                   omega_max=p["omega_max"], gears=p["gears"], i_f=p["i_f"], R_w=p["R_w"]),
        tracks=per_track,
        perf=dict(v2_two_laps_replay_median_s=med, v2_replay_runs_s=ts, v2_per_lap_s=med / 2.0,
                  v2_closed_loop_s=wall_cl, v2_cold_start_s=cold, v1=v1, ratio_v2_over_v1=med / v1["replay_median_s"],
                  limits=dict(per_lap_abs_s=1.5, ratio=7, closed_loop_s=30, cold_s=120),
                  control_steps=len(controls)),
    )
    (OUT / "slice_data.json").write_text(json.dumps(out, indent=1))
    s = out["suzuka"]
    print(f"VIS DATA suzuka lap2={s['lap2']:.3f} valid={s['valid']} t100={t100:.3f} t200={t200:.3f} "
          f"top={v_term * 3.6:.1f}km/h tracks={len(per_track)} replay2laps={med:.3f}s v1={v1['replay_median_s']:.3f}s")


if __name__ == "__main__":
    main()
