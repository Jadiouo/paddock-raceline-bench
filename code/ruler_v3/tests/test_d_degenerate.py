"""V2-D0 .. V2-D5 (SDD_v2 T.3): degenerate-configuration comparison of the four-wheel ruler (D0) against the frozen v1 ruler.

D0 frozen copy / v1 tree integrity; D1 vector-level step-by-step agreement (sequence S-A' with three seeds x three initial
states, extreme scripts S-B at three speeds); D2 full simulations (Suzuka, Monza) replayed from the live v1 reference controls;
D3 invalid scenarios; D4 anti-vacuity (every new feature changes the result); D5 bit-identical behaviour when a feature cannot act.
Tolerances: TOL-D-XY / PSI / V / R / AX / T (class B), the rest class D.  SDD-quoted non-registered thresholds are named constants.
"""
import hashlib
import math
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from ruler_v3 import params as prm, sim as simmod, track as trk, vehicle as veh
from ruler_v3.tests import phys_common as pc, tolerances

ROOT = Path(__file__).resolve().parents[2]
FROZEN = Path(__file__).resolve().parent / "frozen_v1"
SDD_TEXT = (ROOT / "docs" / "SDD_v2.md").read_text(encoding="utf-8")
N_CTRL = 3000
SB_SPEEDS = (50.0, 60.0, 70.0)
K_STEER_START = 250            # S-B: first control step of the steering segment (5 s)
V_START_D5 = 30.0              # V2-D5 start speed
K_FULL_THROTTLE_END = 100      # S-B: full-throttle segment is the first 2 s
DT_CTRL = pc.DT
STEP_FAULT = 100               # V2-D3 (iv)(v): the violation is committed at control step 100


@lru_cache(maxsize=None)
def _v1():
    v1 = pc.load_frozen_v1()
    p1 = v1.params.load_params()
    return v1, p1, v1.params.params_array(p1)


@lru_cache(maxsize=None)
def _d0():
    v1, p1, P1 = _v1()
    p2, P2 = pc.make_params(pc.d0_overrides(p1))
    return p2, P2


# ---------------------------------------------------------------------------------------------- V2-D0
def _sdd_hash_table():
    rows = re.findall(r"\| `((?:ruler|params)/[A-Za-z0-9_./]+)` \| `([0-9a-f]{64})` \|", SDD_TEXT)
    return dict(rows)


def test_V2_D0_a_frozen_copy_hashes():
    """V2-D0(a): the six files of ruler_v3/tests/frozen_v1 have exactly the sha256 of the table in SDD T.3 (= git 87f473e)."""
    table = _sdd_hash_table()
    assert sorted(table) == sorted(["ruler/vehicle.py", "ruler/sim.py", "ruler/track.py", "ruler/params.py",
                                    "params/gt3.yaml", "params/disturbance.yaml"])
    where = {"ruler/vehicle.py": FROZEN / "vehicle.py", "ruler/sim.py": FROZEN / "sim.py", "ruler/track.py": FROZEN / "track.py",
             "ruler/params.py": FROZEN / "params.py", "params/gt3.yaml": FROZEN / "params" / "gt3.yaml",
             "params/disturbance.yaml": FROZEN / "params" / "disturbance.yaml"}
    for name, path in where.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == table[name], name
    # the frozen copy is the same bytes as the live v1 tree (which V2-D0(b) protects)
    for name in ("vehicle", "sim", "track", "params"):
        assert (FROZEN / f"{name}.py").read_bytes() == (ROOT / "ruler" / f"{name}.py").read_bytes()
    for name in ("gt3", "disturbance"):
        assert (FROZEN / "params" / f"{name}.yaml").read_bytes() == (ROOT / "params" / f"{name}.yaml").read_bytes()


def test_V2_D0_b_v1_tree_integrity():
    """V2-D0(b)(c): `python -I -B ruler/integrity.py` prints exactly `RULER OK aa6403fe...` (the v1 tree, incl. data/ params/ harness/,
    has no modified or untracked file)."""
    m = re.search(r"輸出必須是 `RULER OK ([0-9a-f]{64})`", SDD_TEXT)
    assert m is not None
    r = subprocess.run([sys.executable, "-I", "-B", "ruler/integrity.py"], cwd=str(ROOT), capture_output=True, text=True, timeout=300)
    assert r.returncode == 0
    assert r.stdout.strip() == "RULER OK " + m.group(1)


# ---------------------------------------------------------------------------------------------- V2-D1
def _within(md):
    """per-component check of the D1 tolerances; md = max abs diff of (X, Y, psi, vx, vy, r, a_x)"""
    return (md[0] <= tolerances.TOL_D_XY and md[1] <= tolerances.TOL_D_XY and md[2] <= tolerances.TOL_D_PSI and
            md[3] <= tolerances.TOL_D_V and md[4] <= tolerances.TOL_D_V and md[5] <= tolerances.TOL_D_R and
            md[6] <= tolerances.TOL_D_AX)


def test_V2_D1_a_random_legal_controls_S_A_prime(loops):
    """V2-D1 S-A' (r5): 3 seeds x 3 initial states x 3000 control steps of v1-state-driven random legal controls; premises first (v1 never
    below 5 m/s, enough steps at >= 95 % axle utilisation), then every control step agrees: X, Y, psi, vx, vy, r, a_x."""
    v1, p1, P1 = _v1()
    p2, P2 = _d0()
    loops(len(pc.SA_SEEDS) * len(pc.SA_X0S))
    tot = np.zeros(7)
    for seed in pc.SA_SEEDS:
        for x0 in pc.SA_X0S:
            run = pc.run_sa_prime(v1, p1, P1, P2, seed, x0, N_CTRL)
            frac = run["util_count"] / run["n"]
            print(f"V2-D1 S-A' seed={seed} vx0={x0[3]:.0f}: min vx(v1)={run['min_vx']:.3f} util>=0.95: {frac:.4f} "
                  f"maxdiff(X,Y,psi,vx,vy,r,a_x)={np.array2string(run['maxdiff'], precision=2)}")
            assert run["min_vx"] >= tolerances.THR_D1_VXMIN                       # premise: no spin-out, T.1.6 low-speed rules identical
            assert frac >= tolerances.THR_D1_UFRAC                      # premise: clipping and the ellipse really are exercised
            assert _within(run["maxdiff"])
            tot = np.maximum(tot, run["maxdiff"])
    assert float(tot[0]) <= tolerances.TOL_D_XY and float(tot[1]) <= tolerances.TOL_D_XY
    assert float(tot[2]) <= tolerances.TOL_D_PSI and float(tot[5]) <= tolerances.TOL_D_R


def test_V2_D1_b_extreme_scripts_S_B(loops):
    """V2-D1 S-B: full throttle 2 s, hard brake 3 s, 4 s of maximum-rate steering sweep, at 50 / 60 / 70 m/s: premise (v1 vx >= 5 m/s
    throughout) then step-by-step agreement."""
    v1, p1, P1 = _v1()
    p2, P2 = _d0()
    loops(len(SB_SPEEDS))
    for v0 in SB_SPEEDS:
        run = pc.run_controls_both(v1, P1, P2, [0.0, 0.0, 0.0, v0, 0.0, 0.0], pc.sb_controls(p1))
        print(f"V2-D1 S-B vx0={v0:.0f}: min vx(v1)={run['min_vx']:.3f} maxdiff={np.array2string(run['maxdiff'], precision=2)}")
        assert run["min_vx"] >= tolerances.THR_D1_VXMIN
        assert _within(run["maxdiff"])


# ---------------------------------------------------------------------------------------------- V2-D2
@lru_cache(maxsize=None)
def _live_v1_run(track_name):
    """live v1: ruler.sim.run_policy(ReferenceController.act, record=True) on the live v1 tree"""
    from ruler import params as prm1, sim as sim1, track as trk1
    from ruler.controllers.reference import ReferenceController
    pl = prm1.load_params()
    tr = trk1.load_track(track_name)
    return sim1.run_policy(ReferenceController(track_name, pl).act, tr, pl, record=True)


def _replay_frozen(track_name, controls):
    v1, p1, P1 = _v1()
    tr = v1.track.load_track(track_name)
    sim = v1.sim.Simulator(tr, p1, None, True)
    for d, F in controls:
        if sim.finished:
            break
        sim.step(d, F)
    return sim.result()


def _replay_v2(track_name, controls):
    p2, P2 = _d0()
    tr = trk.load_track(track_name)
    sim = simmod.Simulator(tr, p2, None, record=True)
    for d, F in controls:
        if sim.finished:
            break
        sim.step(d, F, 1)
    return sim.result()


@pytest.mark.parametrize("track_name", ["suzuka", "monza"])
@pytest.mark.parametrize("which", ["a_frozen_copy_is_live_v1", "b_v2_D0"])
def test_V2_D2_full_simulation_replay(track_name, which):
    """V2-D2: the control sequence of the live v1 reference controller (Suzuka / Monza, ~17.6k / 14.7k steps) replayed
    (a) on the frozen copy: result and log bit-identical to the live run; (b) on the v2 Simulator in D0 (gear = 1): log columns
    t, s_unw, X, Y, psi, vx, vy, r, n and result fields agree within the D tolerances."""
    # the two track files are bit-identical to v1's (excludes track differences)
    for fname in ("processed.npz", "raw.csv"):
        assert (ROOT / "data_v3" / "tracks" / track_name / fname).read_bytes() == (ROOT / "data" / "tracks" / track_name / fname).read_bytes()
    live = _live_v1_run(track_name)
    assert live["valid"] is True
    controls = live["controls"]
    if which == "a_frozen_copy_is_live_v1":
        fr = _replay_frozen(track_name, controls)
        assert np.array_equal(fr["log"], live["log"])                       # bitwise
        for key in ("valid", "reason", "t_violation", "s_violation", "lap2", "t_cross", "t_end", "min_margin", "min_margin_lap2", "steps"):
            assert fr[key] == live[key], key
        return
    r2 = _replay_v2(track_name, controls)
    lg1, lg2 = live["log"], r2["log"]
    c2 = {c: i for i, c in enumerate(r2["log_cols"])}
    assert r2["valid"] == live["valid"] and r2["reason"] == live["reason"] and r2["steps"] == live["steps"]
    assert lg1.shape[0] == lg2.shape[0]
    d = {name: float(np.max(np.abs(lg2[:, c2[name]] - lg1[:, i]))) for i, name in enumerate(("t", "s_unw", "X", "Y", "psi", "vx", "vy", "r", "n"))}
    dlap = abs(r2["lap2"] - live["lap2"])
    dtc = max(abs(a - b) for a, b in zip(r2["t_cross"], live["t_cross"]))
    dmm = max(abs(r2["min_margin"] - live["min_margin"]), abs(r2["min_margin_lap2"] - live["min_margin_lap2"]))
    print(f"V2-D2 {track_name}: steps={r2['steps']} max diffs {d} dlap2={dlap:.2e} dt_cross={dtc:.2e} dmargin={dmm:.2e}")
    assert d["t"] == 0
    assert d["s_unw"] <= tolerances.TOL_D_XY and d["n"] <= tolerances.TOL_D_XY
    assert d["X"] <= tolerances.TOL_D_XY and d["Y"] <= tolerances.TOL_D_XY
    assert d["psi"] <= tolerances.TOL_D_PSI
    assert d["vx"] <= tolerances.TOL_D_V and d["vy"] <= tolerances.TOL_D_V
    assert d["r"] <= tolerances.TOL_D_R
    assert dlap <= tolerances.TOL_D_T and dtc <= tolerances.TOL_D_T
    assert dmm <= tolerances.TOL_D_XY


# ---------------------------------------------------------------------------------------------- V2-D3
def _scenario_policy(kind, p):
    """returns (policy(obs) -> (delta, Fx), pre_hook(sim, module) or None)"""
    rate_F = 0.9 * p["Fx_dot_max"] * DT_CTRL

    def right_turn(o):
        return max(-0.25, o["delta_prev"] - 0.01), 0.0

    def brake(o):
        return 0.0, max(o["Fx_prev"] - rate_F, -p["Fb_max"])

    def hold(o):
        return 0.0, 0.0
    state = {"k": 0}

    def delta_rate_at(o):
        k = state["k"]
        state["k"] += 1
        return (0.0 if k < STEP_FAULT else 0.1), 0.0

    def fx_range_at(o):
        k = state["k"]
        state["k"] += 1
        return 0.0, (0.0 if k < STEP_FAULT else p["Fd_max"] + 1.0)
    return {"right_turn": right_turn, "reverse": hold, "brake": brake, "delta_rate": delta_rate_at, "fx_range": fx_range_at}[kind]


def _run_v1_scenario(live, kind, track_name):
    if live:
        from ruler import params as prm_, sim as sim_, track as trk_
        pp, tr = prm_.load_params(), trk_.load_track(track_name)
        mod = sim_
    else:
        v1, pp, _ = _v1()
        mod, tr = v1.sim, v1.track.load_track(track_name)
    sim = mod.Simulator(tr, pp)
    if kind == "reverse":
        sim.S[mod.S_PSI] = sim.S[mod.S_PSI] + math.pi
    pol = _scenario_policy(kind, pp)
    while not sim.finished:
        sim.step(*pol(sim.obs()))
    return sim.result()


def _run_v2_scenario(kind, track_name):
    p2, P2 = _d0()
    tr = trk.load_track(track_name)
    sim = simmod.Simulator(tr, p2)
    if kind == "reverse":
        sim.S[simmod.S_PSI] = sim.S[simmod.S_PSI] + math.pi
    pol = _scenario_policy(kind, p2)
    while not sim.finished:
        d, F = pol(sim.obs())
        sim.step(d, F, 1)
    return sim.result()


@pytest.mark.parametrize("kind,reason", [("right_turn", "off_track"), ("reverse", "progress_backward_gt_5m"),
                                         ("brake", "vx_below_5"), ("delta_rate", "input_delta_rate"),
                                         ("fx_range", "input_fx_range")])
def test_V2_D3_invalid_scenarios_equivalent(kind, reason):
    """V2-D3: invalid scenarios (i) right-hand run off the track, (ii) driving backwards, (iii) braking below 5 m/s, (iv) delta-rate
    violation at step 100, (v) Fx range violation at step 100: valid, reason, t_violation, steps equal; |ds_violation| <= 1e-6 m
    (v1 live, v1 frozen copy, v2 in D0)."""
    track_name = "suzuka"
    r_live = _run_v1_scenario(True, kind, track_name)
    r_fro = _run_v1_scenario(False, kind, track_name)
    r_v2 = _run_v2_scenario(kind, track_name)
    print(f"V2-D3 {kind}: live={r_live['reason']}@{r_live['t_violation']} frozen={r_fro['reason']} v2={r_v2['reason']}@{r_v2['t_violation']} "
          f"steps {r_live['steps']}/{r_v2['steps']} ds={abs(r_v2['s_violation'] - r_live['s_violation']):.1e}")
    assert r_live["valid"] is False
    assert r_live["reason"] == reason                                    # the scenario really produces the intended violation
    for key in ("valid", "reason", "t_violation", "steps"):
        assert r_fro[key] == r_live[key], key                           # the frozen copy is the live v1 (bitwise)
        assert r_v2[key] == r_live[key], key
    assert abs(r_fro["s_violation"] - r_live["s_violation"]) == 0
    assert abs(r_v2["s_violation"] - r_live["s_violation"]) <= tolerances.THR_D3_SV
    assert r_v2["reason"] != "time_limit"                                # the time limit is excluded (T.3 item 3)



# ---------------------------------------------------------------------------------------------- V2-D4
def _v2_run(ov, x0, controls, gear_cmds=None, gear0=1):
    """vector run of the v2 model with parameter overrides `ov`; gear commands (k_step -> gear) via the real state machine"""
    pp, PP = pc.make_params(ov)
    x = np.array(x0, float)
    aux = (0.0, 0.0, gear0, gear0, 0)
    xs = np.zeros((len(controls), 6))
    for i, (d, F) in enumerate(controls):
        if gear_cmds and i in gear_cmds:
            aux = pc.inputs.apply_gear_cmd(aux, gear_cmds[i], float(x[3]), PP)
        x, aux = pc.v2_advance(x, aux, float(d), float(F), PP)
        xs[i] = x
    return xs


def _d4_features(p1, p):
    """override sets of the five D4 variants (SDD V2-D4) and their baselines"""
    d0 = pc.d0_overrides(p1)
    tdef = {"t_f": p["t_f"], "t_r": p["t_r"]}
    engine = {"engine_model": "torque_curve", "gears": p["gears"], "i_f": p["i_f"], "R_w": p["R_w"], "eta": p["eta"],
              "omega_idle": p["omega_idle"], "omega_max": p["omega_max"], "t_shift": p["t_shift"]}
    base_t = {**d0, **tdef}
    return {
        "a": (base_t, {**base_t, "lat_transfer": "on"}),
        "b": (base_t, {**base_t, "F_pre": p["F_pre"], "k_pwr": p["k_pwr"]}),
        "c": (d0, {**d0, **engine}),
        "d": ({**d0, **engine}, {**d0, **engine}),
        "e": (d0, base_t),
    }


D4C_SB_SPEEDS = (50.0, 60.0)    # V2-D4 (c), r7: S-B initial speeds (the 70 m/s cell is dropped)


def _d4_check(feature):
    v1, p1, P1 = _v1()
    p, _ = pc.make_params()
    base, var = _d4_features(p1, p)[feature]
    angle = feature in ("a", "b", "e")
    thr = tolerances.THR_D4_DR if angle else tolerances.THR_D4_DVX
    comp = 5 if angle else 3                          # r or vx
    rows = []
    # S-B (three speeds): steering segment for (a)(b)(e), full-throttle segment for (c)(d)
    for v0 in SB_SPEEDS:
        if feature == "c" and v0 not in D4C_SB_SPEEDS:                         # r7: (c) is checked on S-B v0 in {50, 60} only
            continue
        ctl = pc.sb_controls(p1)                                              # the V2-D1 S-B sequence: Fx = 3000 N in the steering segment
        N = len(p["gears"])
        g_var = {"c": N, "d": N - 1}.get(feature, 1)                           # the engine variants start in a gear that suits 50-70 m/s
        g_base = g_var if feature == "d" else 1                                # (c): D0 has a single gear; (d): same car, no shift
        gc_var = {10: N} if feature == "d" else None                           # one up-shift 0.2 s into the full-throttle segment
        x0 = [0.0, 0.0, 0.0, v0, 0.0, 0.0]
        xb = _v2_run(base, x0, ctl, None, g_base)
        xv = _v2_run(var, x0, ctl, gc_var, g_var)
        sl = slice(K_STEER_START, None) if angle else slice(0, K_FULL_THROTTLE_END)
        eff = float(np.max(np.abs(xv[sl, comp] - xb[sl, comp])))
        rows.append(("S-B", v0, eff))
    # S-A' (seed 20261006), where the sequence exists (not for the shift test)
    if feature not in ("d", "e"):                                           # r7: (e) is not required on S-A'; (d) has no such sequence
        p2, P2 = _d0()
        for x0 in pc.SA_X0S:
            run = pc.run_sa_prime(v1, p1, P1, P2, pc.SA_SEEDS[0], x0, N_CTRL)
            g_var = len(p["gears"]) if feature == "c" else 1
            xb = _v2_run(base, x0, run["controls"], None, 1)
            xv = _v2_run(var, x0, run["controls"], None, g_var)
            rows.append(("S-A'", x0[3], float(np.max(np.abs(xv[:, comp] - xb[:, comp])))))
    print(f"V2-D4({feature}): " + ", ".join(f"{a} v0={b:.0f}: {c:.3e}" for a, b, c in rows) + f"   (lower bound {thr:g})")
    return rows, thr


@pytest.mark.parametrize("feature,label", [("a", "lat_transfer"), ("b", "differential"), ("c", "torque_curve_engine"),
                                           ("d", "shift"), ("e", "wheel_track")])
def test_V2_D4_feature_is_not_vacuous(feature, label, loops):
    """V2-D4 (r6, cell by cell): switching one new feature on (others D0; t_f, t_r at their defaults in the variants) changes the result by at
    least the SDD lower bound IN EVERY CELL: max over time of |dr| >= THR-D4-DR (lat_transfer, differential, wheel track; steering segment
    of S-B) or of |dvx| >= THR-D4-DVX (torque-curve engine, up-shift; full-throttle segment); each cell must reach the bound by itself (no
    maximum over the family).  r7 scope: (c) S-B v0 in {50, 60} + the three S-A' states; (e) the three S-B speeds only; (a)(b) all six; (d) S-B."""
    rows, thr = _d4_check(feature)
    loops(2)
    short = [(seq, v0, eff) for seq, v0, eff in rows if not eff >= thr]
    assert not short, f"cells below the bound {thr:g}: " + ", ".join(f"{seq} v0={v0:.0f}: {eff:.3e}" for seq, v0, eff in short)


# ---------------------------------------------------------------------------------------------- V2-D5
def _d5_runs(ov_a, ov_b):
    """straight line, delta = 0, vy(0) = r(0) = 0: 3 s full throttle then 3 s hard braking, gear 4 fixed, 1 ms RK4; the two parameter
    variants must produce bit-identical states and auxiliaries at every integration step"""
    pa, PA = pc.make_params(ov_a)
    pb, PB = pc.make_params(ov_b)
    xa = np.array([0.0, 0.0, 0.0, V_START_D5, 0.0, 0.0])
    xb = xa.copy()
    auxa = auxb = (0.0, 0.0, 4, 4, 0)
    n_diff = 0
    n_steps = 0
    max_r = 0.0
    v_max = 0.0
    for seg, F in ((150, pa["Fd_max"]), (150, -pa["Fb_max"])):
        for _ in range(seg * 20):
            xa, auxa = veh.rk4_step(xa, (0.0, F), auxa, PA, pc.H)
            xb, auxb = veh.rk4_step(xb, (0.0, F), auxb, PB, pc.H)
            n_steps += 1
            n_diff += int(not (np.array_equal(xa, xb) and tuple(auxa) == tuple(auxb)))
            max_r = max(max_r, abs(float(xa[5])), abs(float(xa[4])))
            v_max = max(v_max, float(xa[3]))
    return n_steps, n_diff, max_r, v_max, float(xa[3])


def test_V2_D5_a_lat_transfer_inactive_on_straight():
    """V2-D5(a): straight line, lat_transfer = on (default track widths) vs off: all states and auxiliaries bit-identical (a_y = 0)."""
    n, nd, max_lat, v_max, vend = _d5_runs({"lat_transfer": "on"}, {"lat_transfer": "off"})
    assert n == (150 + 150) * 20                                         # every 1 ms step of the 6 s was compared
    assert nd == 0
    assert max_lat == 0                                                  # the premise: nothing lateral ever happens
    assert v_max > V_START_D5 and vend >= 0                              # the car really accelerated and then braked


def test_V2_D5_b_differential_inactive_on_straight():
    """V2-D5(b): straight line, default LSD vs open differential: bit-identical (dv = r t_r = 0 -> tanh(0) = 0)."""
    n, nd, max_lat, v_max, vend = _d5_runs({}, {"F_pre": 0.0, "k_pwr": 0.0})
    assert n == (150 + 150) * 20
    assert nd == 0
    assert max_lat == 0
    assert v_max > V_START_D5 and vend >= 0                              # the car really accelerated and then braked
