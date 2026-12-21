"""Batched torch dynamics (tdyn.py) and GPU-resident env (tenv.py) against the frozen numpy ruler.  CPU only.
No skip / xfail.  Test-group tracks are never loaded."""
import math

import numpy as np
import pytest
import torch

from harness_v2 import splits
from ruler_v2 import params as prm, sim as simmod, track as trk
import obs_lib as OL
import tdyn
from tdyn import TrackBank, BatchSim
from tenv import TorchEnv, TEnvCfg

TR = sorted(splits.TRAIN)
TRACKS = [TR[0], TR[1]]


def _corner_start(name):
    """Arc length of the sharpest corner of the track (so that the comparison covers lateral load transfer / LSD)."""
    t = trk.load_track(name)
    k = np.abs(t.kappa_clean if t.kappa_clean is not None else t.kappa)
    return float(t.s[int(np.argmax(k))]) - 60.0


def _numpy_sim_at(name, s0, v0, n0=0.4, dpsi=0.01):
    t = trk.load_track(name)
    sim = simmod.Simulator(t)
    x, y, th = t.pose(s0)
    S, I = sim.S, sim.I
    S[simmod.S_X] = x - n0 * math.sin(th)
    S[simmod.S_Y] = y + n0 * math.cos(th)
    S[simmod.S_PSI] = th + dpsi
    S[simmod.S_VX] = v0
    I[simmod.I_K] = I[simmod.I_KS] = 4
    pr = t.project(S[simmod.S_X], S[simmod.S_Y], S[simmod.S_PSI], s0)
    S[simmod.S_SUNW] = S[simmod.S_SMAX] = pr["s_unw"]
    S[simmod.S_N], S[simmod.S_DPSI], S[simmod.S_WL], S[simmod.S_WR] = pr["n"], pr["dpsi"], pr["wL"], pr["wR"]
    return t, sim


def _load_into(bs, idx, sim):
    S, I = sim.S, sim.I
    f = lambda v, dt=torch.float64: torch.tensor(float(v), dtype=dt)
    bs.X[idx], bs.Y[idx], bs.psi[idx] = f(S[simmod.S_X]), f(S[simmod.S_Y]), f(S[simmod.S_PSI])
    bs.vx[idx], bs.vy[idx], bs.r[idx] = f(S[simmod.S_VX], bs.dt), f(S[simmod.S_VY], bs.dt), f(S[simmod.S_R], bs.dt)
    bs.ax[idx], bs.ay[idx] = f(S[simmod.S_AX], bs.dt), f(S[simmod.S_AY], bs.dt)
    bs.s[idx], bs.smax[idx], bs.n[idx], bs.dpsi[idx] = f(S[simmod.S_SUNW]), f(S[simmod.S_SMAX]), f(S[simmod.S_N]), f(S[simmod.S_DPSI])
    bs.wl[idx], bs.wr[idx] = f(S[simmod.S_WL]), f(S[simmod.S_WR])
    bs.k[idx], bs.ks[idx], bs.tau[idx] = int(I[simmod.I_K]), int(I[simmod.I_KS]), int(I[simmod.I_TAU])
    bs.istep[idx] = int(I[simmod.I_STEP])
    bs.code[idx] = 0
    bs.delta_prev[idx], bs.Fx_prev[idx] = f(sim.delta_prev, bs.dt), f(sim.Fx_prev, bs.dt)


def _random_commands(sim, c, rng, n, track):
    """Legal command stream generated against the numpy sim: the reference controller's intent (so the car stays on the
    track through the corner) plus random action noise, passed through shield + rule-based gearbox."""
    from ruler_v2.controllers.reference import ReferenceController
    import teach
    ref = ReferenceController(track)
    gb = OL.Gearbox(c)
    cmds = []
    for _ in range(n):
        o = sim.obs()
        d0, F0, _g = ref.act(o)
        a = teach.to_action(d0, F0, c) + rng.normal(0, 0.05, 2)
        d, F = OL.shield(a, o, c)
        g = gb(o)
        cmds.append((d, F, g))
        sim.step(d, F, g)
        if sim.finished:
            break
    return cmds


@pytest.mark.parametrize("dtype,tol_pos,tol_vel", [(torch.float64, 1e-9, 1e-9), (torch.float32, 0.5, 0.2)])
def test_dynamics_equivalence_through_corners(dtype, tol_pos, tol_vel):
    c = OL.consts_from_params(prm.load_params())
    rng = np.random.default_rng(3)
    names = TRACKS
    bank = TrackBank(names, "cpu")
    bs = BatchSim(bank, torch.arange(len(names)), device="cpu", dtype=dtype)
    sims, cmds = [], []
    for i, nm in enumerate(names):
        t, sim = _numpy_sim_at(nm, _corner_start(nm), 24.0)
        _load_into(bs, torch.tensor([i]), sim)
        ref = simmod.Simulator(t)
        ref.__dict__.update({k: v for k, v in sim.__dict__.items() if k not in ("S", "I")})
        ref.S, ref.I = sim.S.copy(), sim.I.copy()
        cmds.append(_random_commands(sim, c, rng, 160, nm))
        sims.append(sim)
    sims_valid = [True] * len(names)          # filled after the replay below
    n = min(len(x) for x in cmds)
    assert n >= 60, n                      # enough steps through the corner for the comparison to mean something
    # replay on a fresh numpy copy of the start state to get per-step references
    refs = []
    for i, nm in enumerate(names):
        t, sim = _numpy_sim_at(nm, _corner_start(nm), 24.0)
        tr = []
        for (d, F, g) in cmds[i][:n]:
            sim.step(d, F, g)
            S = sim.S
            sims_valid[i] = sim.valid
            tr.append([S[simmod.S_X], S[simmod.S_Y], S[simmod.S_VX], S[simmod.S_VY], S[simmod.S_R], S[simmod.S_N], S[simmod.S_SUNW]])
        refs.append(np.array(tr))
    worst_pos = worst_vel = 0.0
    for k in range(n):
        d = torch.tensor([cmds[i][k][0] for i in range(len(names))], dtype=dtype)
        F = torch.tensor([cmds[i][k][1] for i in range(len(names))], dtype=dtype)
        g = torch.tensor([cmds[i][k][2] for i in range(len(names))], dtype=torch.long)
        bs.step(d, F, g)
        for i in range(len(names)):
            r = refs[i][k]
            pos = max(abs(float(bs.X[i]) - r[0]), abs(float(bs.Y[i]) - r[1]))
            vel = max(abs(float(bs.vx[i]) - r[2]), abs(float(bs.vy[i]) - r[3]), abs(float(bs.r[i]) - r[4]))
            worst_pos, worst_vel = max(worst_pos, pos), max(worst_vel, vel)
    for i in range(len(names)):
        assert (int(bs.code[i]) == 0) == bool(sims_valid[i]), (i, int(bs.code[i]))
    assert worst_pos < tol_pos and worst_vel < tol_vel, (worst_pos, worst_vel)


def test_failure_reasons_and_step_match_numpy():
    """Full steering lock: both leave the track at the same control step with the same reason."""
    nm = TRACKS[0]
    t, sim = _numpy_sim_at(nm, 300.0, 45.0)
    bank = TrackBank([nm], "cpu")
    bs = BatchSim(bank, torch.zeros(1, dtype=torch.long), dtype=torch.float64)
    _load_into(bs, torch.tensor([0]), sim)
    c = OL.consts_from_params(prm.load_params())
    gb = OL.Gearbox(c)
    k = 0
    while not sim.finished and k < 1500:
        o = sim.obs()
        d, F = OL.shield([1.0, 0.0], o, c)
        g = gb(o)
        sim.step(d, F, g)
        bs.step(torch.tensor([d], dtype=torch.float64), torch.tensor([F], dtype=torch.float64), torch.tensor([g]))
        k += 1
        assert (bs.code[0] != 0) == (not sim.valid), k
    assert not sim.valid
    assert tdyn.REASONS_T[int(bs.code[0])] == sim.reason


def test_input_rejection_codes_match_ruler():
    nm = TRACKS[0]
    t, sim = _numpy_sim_at(nm, 300.0, 45.0)
    bank = TrackBank([nm], "cpu")
    bs = BatchSim(bank, torch.zeros(1, dtype=torch.long), dtype=torch.float64)
    c = OL.consts_from_params(prm.load_params())
    cases = [(0.5, 0.0, 4), (0.0, 20000.0, 4), (0.03, 0.0, 4), (0.0, 4000.0, 4), (0.0, 0.0, 7), (0.0, 0.0, 6), (0.0, 0.0, 2)]
    for d, F, g in cases:
        _load_into(bs, torch.tensor([0]), sim)
        ref = sim.check_inputs(d, F, g)
        bs.code[:] = 0
        bs.step(torch.tensor([d], dtype=torch.float64), torch.tensor([F], dtype=torch.float64), torch.tensor([g]))
        got = tdyn.REASONS_T.get(int(bs.code[0])) if int(bs.code[0]) else None
        assert got == ref, (d, F, g, got, ref)


def test_line_start_matches_simulator_reset():
    nm = TRACKS[0]
    t = trk.load_track(nm)
    sim = simmod.Simulator(t)
    bank = TrackBank([nm], "cpu")
    bs = BatchSim(bank, torch.zeros(1, dtype=torch.long), dtype=torch.float64)
    p = prm.load_params()
    z = torch.zeros(1, dtype=torch.float64)
    bs.place(torch.tensor([0]), z, z, z, z + p["v0"], int(round(p["gear0"])), line=True)
    S = sim.S
    assert float(bs.X[0]) == pytest.approx(S[simmod.S_X], abs=1e-12) and float(bs.s[0]) == pytest.approx(S[simmod.S_SUNW], abs=1e-9)
    assert float(bs.n[0]) == pytest.approx(S[simmod.S_N], abs=1e-9) and int(bs.k[0]) == int(sim.I[simmod.I_K])


# ---------------------------------------------------------------- TorchEnv pieces == numpy pieces
def _env_with_numpy_state(name, s0, v0):
    env = TorchEnv([name], 4, TEnvCfg(dr_inmodel=False, p_plan=0.0, p_line=0.0), "cpu", torch.float64, seed=0)
    t, sim = _numpy_sim_at(name, s0, v0)
    _load_into(env.sim, torch.tensor([0]), sim)
    env.lap_off[0] = 1
    return env, t, sim


def test_torch_observation_equals_numpy_build_obs():
    nm = TRACKS[0]
    env, t, sim = _env_with_numpy_state(nm, _corner_start(nm), 40.0)
    c = OL.consts_from_params(prm.load_params())
    feat = OL.TrackFeat.from_track(t)
    gb = OL.Gearbox(c)
    rng = np.random.default_rng(0)
    for _ in range(40):
        o = dict(sim.obs())
        o["lap"] += 1
        ref = OL.build_obs(o, feat, c)
        got = env.obs()[0].numpy()
        assert np.allclose(ref, got, atol=1e-5), np.abs(ref - got).max()
        d, F = OL.shield(rng.uniform(-1, 1, 2), sim.obs(), c)
        g = gb(sim.obs())
        sim.step(d, F, g)
        _load_into(env.sim, torch.tensor([0]), sim)


def test_torch_shield_and_gearbox_equal_numpy():
    nm = TRACKS[0]
    env, t, sim = _env_with_numpy_state(nm, 400.0, 30.0)
    c = OL.consts_from_params(prm.load_params())
    gb = OL.Gearbox(c)
    rng = np.random.default_rng(5)
    env.t_last[:] = -1e9
    for _ in range(300):
        a = rng.uniform(-1.3, 1.3, 2) * np.array([0.15, 1.0])
        o = sim.obs()
        d_np, F_np = OL.shield(a, o, c)
        env.sim.delta_prev[0], env.sim.Fx_prev[0] = o["delta_prev"], o["Fx_prev"]
        d_t, F_t = env.shield(torch.tensor(np.tile(a, (4, 1)), dtype=torch.float64))
        assert float(d_t[0]) == pytest.approx(d_np, abs=1e-12) and float(F_t[0]) == pytest.approx(F_np, abs=1e-9)
        g_np = gb(o)
        g_t = env.gearbox()
        assert int(g_t[0]) == g_np
        sim.step(d_np, F_np, g_np)
        _load_into(env.sim, torch.tensor([0]), sim)


def test_tenv_random_actions_finite_and_never_rejected():
    plans = {}
    import teach
    if TR[0] in teach.available_plans():
        plans[TR[0]] = teach.load_plan(TR[0])
    env = TorchEnv(TRACKS, 16, TEnvCfg(), "cpu", torch.float32, seed=1, plans=plans)
    g = torch.Generator().manual_seed(0)
    codes = []
    for _ in range(12):
        a = torch.rand(16, 2, generator=g) * 2 - 1
        o, r, te, tr, last, info = env.step(a)
        assert torch.isfinite(o).all() and torch.isfinite(r).all()
        codes += [int(x) for x in info["code"][te]]
    assert all(c < 10 or c == 100 for c in codes), codes            # physical ends only, no input_* rejection codes
    assert (env.sim.code == 0).all()                                  # everything finished was reset


def test_tenv_plan_start_is_on_the_teacher_trajectory():
    import teach
    pl = teach.available_plans()
    assert pl, "teacher plans missing"
    nm = pl[0]
    plan = teach.load_plan(nm)
    env = TorchEnv([nm], 64, TEnvCfg(p_plan=1.0, p_line=0.0, dr_inmodel=False, dn_max=0.0, dpsi_max=0.0, dv_lo=1.0, dv_hi=1.0),
                   "cpu", torch.float64, seed=0, plans={nm: plan})
    o = env.sim.obs_dict()
    i = torch.remainder(torch.round(o["s"] / plan["ds"]).long(), len(plan["s"]))
    X = torch.as_tensor(plan["X"])
    assert torch.allclose(o["vx"].double(), X[i, 2], atol=0.5 * 4)            # plan speed within a grid step's variation
    assert float((o["n"] - X[i, 0]).abs().max()) < 0.6                         # offset: lateral clamp / grid rounding only
    assert (env.lap_off == 1).all()
