"""V2-T4a-d (crossover bridge), V2-T5 / T5b-g (input rejection, timeouts, process tree), V2-T9 (replay) -- SDD_v2 T.2.

Closed-loop tests run the official subprocess protocol (ruler_v2.loop.run_closed_loop) with test controllers from
ruler_v2/tests/controllers (t5_*.py, t4_*.py).  Tolerances: TOL-M-S (class C), the rest are class D (exact).
SDD-quoted numeric limits that are not registered in T.9.1 are named constants (V2-G3).
"""
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pytest

from ruler_v2 import inputs, loop, params as prm, score, sim as simmod, track as trk, vehicle as veh
from ruler_v2.controllers.reference import ReferenceController
from ruler_v2.tests import phys_common as pc, synth_tracks, tolerances

CTRL = Path(__file__).resolve().parent / "controllers"
AT = 100                       # control step at which a fault is committed (t = 2.0 s)
DT = pc.DT
SHIFT_WINDOW_S = 0.2 + 1e-9    # V2-T5 control: log window after the up-shift command (covers the 3 control steps of a 50 ms shift)
BOUNDARY_LO, BOUNDARY_HI = 0.99, 1.0   # V2-T5 control gear_boundary_ok: down-shift lands at 0.99 omega_max <= . <= omega_max
RANGE_WINDOW_S = 1.5           # V2-T5: range-type faults need a few legal steps first
WALL_LIMIT_S = 10.0            # V2-T5b / T5d / T5e / T5f: killed well before 10 s
TELEPORT_LEAD_M = 20.0         # V2-T4b: teleport 20 m before the crossing
LEAD_M = 15.0                  # V2-T4c: start turning this far before the crossing
S_WALK_M = 60.0                # V2-T4a: walk from s_c - 60 to s_c + 60
S_STEP_M = 0.5                 # V2-T4a: step of the walk
N_OFFSETS = (-3.0, 0.0, 3.0)   # V2-T4a: lateral offsets
HALF_SPAN_M = 200.0            # V2-T4b: teleport target 200 m after the crossing
SEEDS = [101, 202, 303, 404, 505, 606, 707, 808, 909, 1001]     # V2-T9


def _run(script, track_name, extra=(), disturb=None, record=False, tmp_path=None, **kw):
    track = trk.load_track(track_name)
    log = (tmp_path / "stderr.log") if tmp_path is not None else os.devnull
    return loop.run_closed_loop(score.policy_cmd(CTRL / script, track_name, extra), track, prm.load_params(), disturb,
                                stderr_path=log, record=record, **kw)


def _cross_pairs(track):
    out = []
    for c in trk.crossings(track):
        out.append((float(c["s_a"]), float(c["s_b"])) if isinstance(c, dict) else (float(c[0]), float(c[1])))
    return out


# ---------------------------------------------------------------------------------------------- V2-T4a
@pytest.fixture(scope="module")
def synth_built(tmp_path_factory):
    d = tmp_path_factory.mktemp("t4_synth")
    pp = prm.load_params()
    kk = trk.kappa_kin_from_params(float(pp["delta_max"]), float(pp["lf"]) + float(pp["lr"]))
    out = {}
    for name in ("FIG8", "TREFOIL", "LIMACON"):
        synth_tracks.write_raw(name, d)
        trk.build_track(name, d, kk)
        out[name] = trk.load_track(name, d)
    return out


def _global_nearest_s(track, X, Y):
    """the forbidden global nearest-point projection (control group)"""
    return float(track.s[int(np.argmin(np.hypot(track.x - X, track.y - Y)))])


@pytest.mark.parametrize("name", ["suzuka", "FIG8", "TREFOIL", "LIMACON"])
def test_V2_T4a_windowed_projection_no_branch_jump(name, synth_built, suzuka, loops):
    """V2-T4a: every crossing, both branches, lateral offsets -3 / 0 / +3 m, walk s_c-60 .. s_c+60 (0.5 m): |s_unw - s_true| < TOL-M-S and
    edge == 0; the same physical point projects onto the two branches > THR-T4A-SEP apart (LIMACON only) / > L/4 (all other tracks) (r7); the global nearest point (control) jumps."""
    track = suzuka if name == "suzuka" else synth_built[name]
    pairs = _cross_pairs(track)
    assert len(pairs) == {"suzuka": 1, "FIG8": 1, "TREFOIL": 3, "LIMACON": 1}[name]
    loops(len(pairs) * 2 * len(N_OFFSETS))
    worst = 0.0
    sep_checks = []
    for s_a, s_b in pairs:
        # physical point where the two branches meet
        xa, ya, tha = track.pose(s_a)
        xb, yb, thb = track.pose(s_b)
        assert math.hypot(xa - xb, ya - yb) < 2.0
        X, Y = 0.5 * (xa + xb), 0.5 * (ya + yb)
        L = track.length
        s_a_u = s_a + L if s_a - S_WALK_M < 0 else s_a              # keep the walk at non-negative unwrapped progress
        s_b_u = s_b + L if s_b - S_WALK_M < 0 else s_b
        pa = track.project(X, Y, tha, s_a_u - 3.0)
        pb = track.project(X, Y, thb, s_b_u - 3.0)
        sep_checks.append((abs(pb["s_unw"] - pa["s_unw"]), L))
        g = _global_nearest_s(track, X, Y)
        cyc = lambda u, v: min(abs(u - v) % L, L - abs(u - v) % L)
        assert max(cyc(g, pa["s_unw"]), cyc(g, pb["s_unw"])) > cyc(pa["s_unw"], pb["s_unw"]) - 2 * track.ds   # control: global nearest bridges
        for s_c in (s_a_u, s_b_u):
            for n_off in N_OFFSETS:
                s_prev = s_c - S_WALK_M
                walk_err = 0.0
                edge_ok = True
                for s_true in np.arange(s_c - S_WALK_M, s_c + S_WALK_M, S_STEP_M):
                    x, y, th = track.pose(s_true)
                    pr = track.project(x - n_off * math.sin(th), y + n_off * math.cos(th), th, s_prev)
                    walk_err = max(walk_err, abs(pr["s_unw"] - s_true))
                    edge_ok = edge_ok and pr["edge"] == 0
                    s_prev = pr["s_unw"]
                worst = max(worst, walk_err)
                assert walk_err < tolerances.TOL_M_S
                assert edge_ok
    print(f"V2-T4a {name}: crossings={len(pairs)} worst |s_unw - s_true| = {worst:.2e} m; branch separation / L = "
          + ", ".join(f"{a / b:.3f}" for a, b in sep_checks))
    for sep, L_ in sep_checks:                     # r7: LIMACON > THR-T4A-SEP (its inner loop is only 0.201 L); every other track > L/4
        assert sep > (tolerances.THR_T4A_SEP if name == "LIMACON" else L_ / 4.0)


# ---------------------------------------------------------------------------------------------- V2-T4b
class TeleSim(simmod.Simulator):
    """test-only subclass: can teleport the CG (never available to controllers)"""

    def set_pose(self, X, Y, psi):
        self.S[simmod.S_X] = X
        self.S[simmod.S_Y] = Y
        self.S[simmod.S_PSI] = psi


def test_V2_T4b_teleport_is_invalid(suzuka, p):
    """V2-T4b: the CG is moved onto the other branch 200 m after the crossing: the next step is invalid (off_track or
    progress_outside_window) and the violation is located before the jump, not credited as branch-B progress."""
    s_a, s_b = _cross_pairs(suzuka)[0]
    ctrl = ReferenceController("suzuka")
    sim = TeleSim(suzuka, p)
    s_stop = s_a - TELEPORT_LEAD_M
    while sim.obs()["s"] < s_stop and not sim.finished:
        sim.step(*ctrl.act(sim.obs()))
    assert not sim.finished
    s_before = sim.obs()["s"]
    x, y, th = suzuka.pose(s_b + HALF_SPAN_M)
    sim.set_pose(x, y, th)
    sim.step(*ctrl.act(sim.obs()))
    res = sim.result()
    assert res["valid"] is False
    assert res["reason"] in ("off_track", "progress_outside_window")
    assert abs(res["s_violation"] - s_before) < tolerances.THR_T4B_SPAN                  # located within THR-T4B-SPAN of the position before the jump (never branch-B progress)


# ---------------------------------------------------------------------------------------------- V2-T4c
def test_V2_T4c_closed_loop_shortcut(suzuka, tmp_path):
    """V2-T4c: a scripted controller follows branch A to the crossing and steers onto branch B: invalid near the crossing
    (reason in {off_track, progress_outside_window, progress_backward_gt_5m}), no progress jump, never credited with branch B."""
    s_a, s_b = _cross_pairs(suzuka)[0]
    res = _run("t4_crossover_jumper.py", "suzuka", ("--lead", LEAD_M), record=True, tmp_path=tmp_path)
    print(f"V2-T4c reason={res['reason']} t={res['t_violation']:.3f} s={res['s_violation']:.1f} (s_a={s_a:.1f}, s_b={s_b:.1f})")
    assert res["valid"] is False
    assert res["reason"] in ("off_track", "progress_outside_window", "progress_backward_gt_5m")
    assert abs(res["s_violation"] - s_a) <= tolerances.THR_T4_NEAR
    assert res["lap2"] is None
    lg = res["log"]
    cols = {c: i for i, c in enumerate(res["log_cols"])}
    s_trace = lg[:, cols["s_unw"]]
    assert s_trace[0] > 0 and s_trace[-1] > s_a - LEAD_M              # it really drove up to the crossing
    assert float(np.max(np.abs(np.diff(s_trace)))) < tolerances.THR_T4_JUMP     # the ruler never reports a progress jump
    assert float(np.max(s_trace)) < s_b                               # never credited with branch-B progress


# ---------------------------------------------------------------------------------------------- V2-T4d
def test_V2_T4d_positive_control_global_projection_would_bridge(suzuka):
    """V2-T4d: the same scenario at projection level: a (forbidden) global nearest-point projection jumps by s_b - s_a (> 2000 m),
    the windowed projection never jumps by more than the window."""
    s_a, s_b = _cross_pairs(suzuka)[0]
    pts = [suzuka.pose(s) for s in np.arange(s_a - 30.0, s_a, S_STEP_M)] + [suzuka.pose(s) for s in np.arange(s_b, s_b + 40.0, S_STEP_M)]
    s_prev = s_a - 30.0
    sw = []
    for x, y, th in pts:
        pr = suzuka.project(x, y, th, s_prev)
        s_prev = pr["s_unw"]
        sw.append(pr["s_unw"])
    sg = [_global_nearest_s(suzuka, x, y) for x, y, th in pts]
    jump_global = float(np.max(np.abs(np.diff(sg))))
    jump_window = float(np.max(np.abs(np.diff(sw))))
    print(f"V2-T4d global max jump {jump_global:.1f} m (s_b - s_a = {s_b - s_a:.1f}), windowed max jump {jump_window:.2f} m")
    assert jump_global > tolerances.THR_T4_GLOBAL
    assert jump_window < tolerances.THR_T4_JUMP


# ---------------------------------------------------------------------------------------------- V2-T5
REJECT_MODES = [
    ("delta_range", "input_delta_range"), ("fx_range", "input_fx_range"), ("delta_rate", "input_delta_rate"),
    ("fx_rate", "input_fx_rate"), ("garbage", "malformed_output"), ("missing_key", "malformed_output"),
    ("nan", "malformed_output"), ("string", "malformed_output"), ("exit", "controller_exited"),
    ("bigint", "malformed_output"), ("bool", "malformed_output"), ("null", "malformed_output"),
    ("str_num", "malformed_output"), ("list", "malformed_output"), ("oversize", "malformed_output"),
    ("extra_line", "malformed_output"), ("late_extra", "malformed_output"),
    ("gear_range_low", "input_gear_range"), ("gear_range_high", "input_gear_range"),
    ("gear_skip_up", "input_gear_skip"), ("gear_skip_down", "input_gear_skip"),
    ("gear_in_shift_other", "input_gear_in_shift"), ("gear_in_shift_back", "input_gear_in_shift"),
    ("gear_overrev", "input_gear_overrev"), ("gear_missing", "malformed_output"),
    ("gear_float", "malformed_output"), ("gear_bool", "malformed_output"), ("gear_str", "malformed_output"),
    ("gear_null", "malformed_output"), ("gear_nan", "malformed_output"),
]


@pytest.mark.parametrize("mode,reason", REJECT_MODES, ids=[m for m, _ in REJECT_MODES])
def test_V2_T5_reject_not_clip(mode, reason, tmp_path):
    """V2-T5: a control-input violation is REJECTED with the exact reason (never clipped / corrected): 17 v1 faults + 13 gear faults."""
    rep = tmp_path / "report.jsonl"
    res = _run("t5_faulty.py", "suzuka", ("--mode", mode, "--at", AT, "--report", rep), tmp_path=tmp_path)
    print(f"V2-T5 {mode}: valid={res['valid']} reason={res['reason']} t={res['t_violation']} s={res['s_violation']:.1f}")
    assert res["valid"] is False
    assert res["reason"] == reason
    assert res["lap2"] is None
    assert AT * DT - tolerances.THR_T5_TEPS <= res["t_violation"] <= AT * DT + RANGE_WINDOW_S      # range faults need a few legal steps first
    if mode.startswith("gear_") and mode not in ("gear_missing", "gear_float", "gear_bool", "gear_str", "gear_null", "gear_nan"):
        recs = [json.loads(line) for line in rep.read_text().splitlines()]
        assert recs                                                   # the fault was really committed
        assert res["t_violation"] == recs[-1]["t"]                    # rejected at the very step that carried it (exact)
        if mode.startswith("gear_in_shift"):
            assert len(recs) == 2 and recs[1]["step"] == recs[0]["step"] + 1 and recs[1]["shift_left_ms"] > 0   # one step after a legal up-shift


@pytest.mark.parametrize("mode", ["gear_repeat_target", "gear_boundary_ok"])
def test_V2_T5_control_legal_gear_commands(mode, p, tmp_path):
    """V2-T5 controls (closed loop): repeating the target gear during a shift (no timer restart) and a down-shift landing at
    0.99 omega_max are LEGAL: the whole run is valid, nothing is rejected."""
    rep = tmp_path / "report.jsonl"
    res = _run("t5_faulty.py", "suzuka", ("--mode", mode, "--at", AT, "--report", rep), record=True, tmp_path=tmp_path)
    recs = [json.loads(line) for line in rep.read_text().splitlines()]
    print(f"V2-T5 control {mode}: valid={res['valid']} reason={res['reason']} lap2={res['lap2']} records={len(recs)}")
    assert res["valid"] is True and res["reason"] is None
    assert len(recs) >= 1                                              # the special command was really issued
    n_ms = int(round(p["t_shift"] * 1000))
    if mode == "gear_repeat_target":
        left = [r["shift_left_ms"] for r in recs if r.get("phase") == 1]
        assert left == [n_ms - 20, n_ms - 40]                          # 30, 10: the repeats did not restart the timer
        assert all(r["gear_target"] == recs[0]["gear"] + 1 for r in recs if r.get("phase") == 1)
        lg = res["log"]
        cols = {c: i for i, c in enumerate(res["log_cols"])}
        t0 = recs[0]["t"]
        t_win = t0 + SHIFT_WINDOW_S
        win = lg[(lg[:, cols["t"]] > t0) & (lg[:, cols["t"]] <= t_win)]
        # after the accepted command the shift runs n_ms ms in total: shift_left of the logged steps counts down 30, 10, 0
        assert [int(v) for v in win[:3, cols["shift_left_ms"]]] == [n_ms - 20, n_ms - 40, 0]
    else:
        assert all(BOUNDARY_LO <= r["ratio"] <= BOUNDARY_HI for r in recs)


def _vector_check(P, aux, gear, vx, Fx):
    return inputs.check((0.0, Fx, gear), (0.0, Fx, None), aux, P, vx=vx)


def test_V2_T5_control_limiter_hold(p, P, loops):
    """V2-T5 control `limiter_hold` (vector level, straight): lowest-v_lim gear, Fx ramp to Fd_max, start v_lim - 5 m/s for 30 s: every
    command passes inputs.check (the fuel cut is a clip, not a reject) and v <= v_lim + Delta throughout."""
    loops(1)
    N = len(p["gears"])
    tc = np.array(p["torque_curve"])
    ratio_top = p["gears"][N - 1] * p["i_f"] / p["R_w"]
    v_pow = None
    vs = np.linspace(p["omega_idle"] / ratio_top, p["omega_max"] / ratio_top, 4000)
    fv = np.array([p["eta"] * float(np.interp(max(p["omega_idle"], ratio_top * v), tc[:, 0], tc[:, 1])) * ratio_top
                   - pc.f_drag(p, v) - p["F_roll"] for v in vs])
    idx = [i for i in range(len(vs) - 1) if fv[i] > 0 >= fv[i + 1]]
    v_pow = float(vs[idx[-1]])
    cands = [(p["omega_max"] * p["R_w"] / (p["gears"][k - 1] * p["i_f"]), k) for k in range(1, N)]
    v_lim, k_lim = min((v, k) for v, k in cands if v < v_pow)
    ratio = p["gears"][k_lim - 1] * p["i_f"] / p["R_w"]
    F_eng_max = max(p["eta"] * float(np.interp(w, tc[:, 0], tc[:, 1])) * ratio for w in np.linspace(p["omega_idle"], p["omega_max"], 400))
    Delta = 2.0 * max(F_eng_max, pc.f_drag(p, v_lim) + p["F_roll"]) / p["m"] * pc.H
    x = np.array([0.0, 0.0, 0.0, v_lim - 5.0, 0.0, 0.0])
    aux = (0.0, 0.0, k_lim, k_lim, 0)
    F_prev = 0.0
    rejects = 0
    vmax = 0.0
    cut = 0
    for i in range(int(round(30.0 / DT))):
        Fx = min(F_prev + p["Fx_dot_max"] * DT, p["Fd_max"])
        if inputs.check((0.0, Fx, k_lim), (0.0, F_prev, None), aux, P, vx=float(x[3])) is not None:
            rejects += 1
        for _ in range(int(round(DT / pc.H))):
            cut += int(veh.wheel_state(x, (0.0, Fx), aux, P)["F_eng"] == 0.0)
            x, aux = veh.rk4_step(x, (0.0, Fx), aux, P, pc.H)
            vmax = max(vmax, float(x[3]))
        F_prev = Fx
    print(f"V2-T5 limiter_hold k_lim={k_lim} v_lim={v_lim:.4f} max v={vmax:.4f} (v_lim + Delta = {v_lim + Delta:.4f}) cut steps={cut}")
    assert rejects == 0
    assert cut > 0                                                      # the limiter really engaged
    assert vmax <= v_lim + Delta


def test_V2_T5_control_fx_above_eng(p, P, loops):
    """V2-T5 control `fx_above_eng` (vector level): Fx_cmd = Fd_max while F_eng(vx, k) < Fd_max (also in the fuel-cut region) is a legal command."""
    loops(1)
    N = len(p["gears"])
    n_checked = 0
    for k in range(1, N + 1):
        ratio = p["gears"][k - 1] * p["i_f"] / p["R_w"]
        for vx in (10.0, 30.0, 50.0, 1.05 * p["omega_max"] / ratio, 1.5 * p["omega_max"] / ratio):
            aux = (0.0, 0.0, k, k, 0)
            F_eng = veh.wheel_state(np.array([0.0, 0.0, 0.0, vx, 0.0, 0.0]), (0.0, p["Fd_max"]), aux, P)["F_eng"]
            if F_eng < p["Fd_max"]:
                n_checked += 1
                assert _vector_check(P, aux, k, vx, p["Fd_max"]) is None
    assert n_checked >= N                                               # F_eng < Fd_max really occurs (in particular above the limiter)


# ---------------------------------------------------------------------------------------------- V2-T5b .. T5g
def test_V2_T5b_response_timeout(tmp_path):
    """V2-T5b: a reply that takes 3 s is killed at the 1 s step limit: timeout_step, t_violation = AT dt, wall time < 10 s."""
    res = _run("t5_faulty.py", "suzuka", ("--mode", "timeout", "--at", AT), tmp_path=tmp_path)
    assert res["valid"] is False
    assert res["reason"] == "timeout_step"
    assert abs(res["t_violation"] - AT * DT) < tolerances.THR_T5_TEXACT
    assert res["wall_s"] < WALL_LIMIT_S


def test_V2_T5c_total_wallclock_limit(tmp_path):
    """V2-T5c: a run exceeding the total wall-clock limit (0.5 s here) ends invalid with timeout_total."""
    res = _run("t5_faulty.py", "suzuka", ("--mode", "none"), tmp_path=tmp_path, total_timeout=0.5)
    assert res["valid"] is False
    assert res["reason"] == "timeout_total"


def test_V2_T5d_controller_never_reads_stdin(tmp_path):
    """V2-T5d: a controller that never reads its stdin ends the run quickly as invalid (timeout_step)."""
    t0 = time.monotonic()
    res = _run("t5_never_read.py", "suzuka", tmp_path=tmp_path, step_timeout=0.5, startup_grace=0.5)
    assert res["valid"] is False and res["reason"] == "timeout_step"
    assert time.monotonic() - t0 < WALL_LIMIT_S


def test_V2_T5e_watchdog_kills_process_group(tmp_path):
    """V2-T5e: the watchdog kills the controller's process group at the total timeout even when the step timeout is huge."""
    t0 = time.monotonic()
    res = _run("t5_never_read.py", "suzuka", tmp_path=tmp_path, step_timeout=60.0, startup_grace=0.0, total_timeout=0.5)
    assert res["valid"] is False and res["reason"] == "timeout_total"
    assert time.monotonic() - t0 < WALL_LIMIT_S


def test_V2_T5f_write_to_nonreading_controller_has_deadline(tmp_path):
    """V2-T5f: a blocking write (pipe full) hits its deadline (SendTimeout) instead of hanging the scorer; close() does not block."""
    ctl = loop.ControllerProc(score.policy_cmd(CTRL / "t5_never_read.py", "suzuka"), os.devnull, tmp_path)
    try:
        t0 = time.monotonic()
        try:
            ctl.send({"type": "obs", "pad": "a" * 400_000}, 0.5)
            raised = False
        except loop.SendTimeout:
            raised = True
        assert raised and time.monotonic() - t0 < WALL_LIMIT_S / 2
    finally:
        t1 = time.monotonic()
        ctl.close()
        assert time.monotonic() - t1 < WALL_LIMIT_S / 2


def test_V2_T5g_process_tree_is_killed(tmp_path):
    """V2-T5g: a controller that spawns (also double-forked, setsid) children leaves nothing behind."""
    marker = tmp_path / "pids.txt"
    res = _run("t5_forker.py", "suzuka", ("--pids", marker), tmp_path=tmp_path)
    assert res["valid"] is False
    time.sleep(0.2)
    pids = [int(x) for x in marker.read_text().split()]
    assert len(pids) == 2
    for pid in pids:
        alive = os.path.exists(f"/proc/{pid}") and "Z" not in open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1][:3]
        assert not alive, f"process {pid} survived"


# ---------------------------------------------------------------------------------------------- V2-T9
def test_V2_T9_replay_matches_standard_and_is_not_more_robust(tmp_path, loops):
    """V2-T9: the reference's standard-run controls (delta, Fx, gear) replayed open loop reproduce lap2 and t_cross bit for bit;
    under the K = 10 fixed disturbance seeds the replay succeeds no more often than the closed loop."""
    loops(1)
    from ruler_v2.disturb import load_disturbance_cfg, sample_disturbance
    cfg = load_disturbance_cfg()
    track = trk.load_track("suzuka")
    ref_cmd = score.policy_cmd(score.REFERENCE_POLICY, "suzuka")
    closed = loop.run_closed_loop(ref_cmd, track, prm.load_params(), None, stderr_path=os.devnull, record=True)
    assert closed["valid"]
    cols = {c: i for i, c in enumerate(closed["log_cols"])}
    controls = closed["log"][:, [cols["delta"], cols["Fx_cmd"], cols["gear_cmd"]]]
    ctl_file = tmp_path / "controls.json"
    ctl_file.write_text(json.dumps([[float(a), float(b), int(c)] for a, b, c in controls]))
    replay_cmd = score.policy_cmd(CTRL / "t5_replay.py", "suzuka", ("--controls", ctl_file))
    replay = loop.run_closed_loop(replay_cmd, track, prm.load_params(), None, stderr_path=os.devnull)
    assert replay["valid"]
    assert replay["lap2"] == closed["lap2"]                           # bitwise (class D)
    assert replay["t_cross"] == closed["t_cross"]
    ok_closed = ok_replay = 0
    for seed in SEEDS:
        d = sample_disturbance(seed, cfg)
        rc = loop.run_closed_loop(ref_cmd, track, prm.load_params(), d, stderr_path=os.devnull)
        rr = loop.run_closed_loop(replay_cmd, track, prm.load_params(), d, stderr_path=os.devnull)
        ok_closed += int(bool(rc["valid"]))
        ok_replay += int(bool(rr["valid"]))
        print(f"V2-T9 seed {seed}: closed valid={rc['valid']} lap2={rc['lap2']} | replay valid={rr['valid']} ({rr['reason']}) lap2={rr['lap2']}")
    print(f"V2-T9 success closed-loop {ok_closed}/{len(SEEDS)}  replay {ok_replay}/{len(SEEDS)}")
    assert ok_replay <= ok_closed
