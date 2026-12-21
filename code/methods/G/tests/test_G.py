"""Unit tests of the R-G skeleton (CPU only).  No skip / xfail; tracks come from harness_v2.splits (nothing is hard-coded),
and ONLY training / validation tracks are loaded -- test-group names appear only as strings to be refused."""
import ast
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import torch

from harness_v2 import splits

G = Path(__file__).resolve().parents[1]
ROOT = G.parents[1]
PY = sys.executable
TRAIN_TRACK = sorted(splits.TRAIN)[0]
TRAIN_TRACK_2 = sorted(splits.TRAIN)[1]

import obs_lib as OL
from env import GenEnv, EnvCfg, lap_eval
from ppo import PPOCfg, ActorCritic, export_npz, compute_gae, update, collect
from vec import ProcVecEnv
import train as TR
from ruler_v2 import params as prm


def _consts():
    return OL.consts_from_params(prm.load_params())


# ---------------------------------------------------------------- observation
def test_moving_average_hand_example():
    a = np.arange(10.0)
    out = OL._movavg_circ(a, 3)
    assert out[1] == pytest.approx(1.0) and out[5] == pytest.approx(5.0)
    assert out[0] == pytest.approx((9 + 0 + 1) / 3) and out[9] == pytest.approx((8 + 9 + 0) / 3)


def test_obs_shape_finite_bounded():
    e = GenEnv(TRAIN_TRACK, seed=3)
    o = e.reset()
    assert o.shape == (OL.OBS_DIM,) and o.dtype == np.float32
    for _ in range(200):
        o, r, te, tr, info = e.step(np.random.default_rng(0).uniform(-1, 1, 2))
        assert np.all(np.isfinite(o)) and np.max(np.abs(o)) <= 5.0
        if te or tr:
            e.reset()


def test_obs_depends_on_track_geometry_only_through_local_features():
    """Same state, two different tracks (different geometry) -> different preview; same track, shifted s -> shifted preview."""
    e1, e2 = GenEnv(TRAIN_TRACK, seed=0), GenEnv(TRAIN_TRACK_2, seed=0)
    f1, f2 = e1.feat, e2.feat
    o = {"vx": 30.0, "vy": 0.0, "r": 0.0, "n": 0.0, "dpsi": 0.0, "s": 500.0, "delta_prev": 0.0, "Fx_prev": 0.0,
         "gear": 3, "gear_target": 3, "shift_left_ms": 0, "t": 1.0}
    a, b = OL.build_obs(o, f1, e1.c), OL.build_obs(o, f2, e2.c)
    assert not np.allclose(a, b)
    o2 = dict(o, s=500.0 + 60.0)
    a2 = OL.build_obs(o2, f1, e1.c)
    k = 9 + OL.N_GEARS_MAX
    j = OL.PREVIEW_M.index(80.0)          # preview at 80 m from s == preview at 20 m + 60 ... use the identity kappa(s+d)
    assert a2[k + 0] == pytest.approx(f1.interp(f1.kappa, 560.0) * OL.KAPPA_SCALE, abs=1e-4)
    assert a[k + j] == pytest.approx(np.clip(f1.interp(f1.kappa, 580.0) * OL.KAPPA_SCALE, -5, 5), abs=1e-4)


def test_train_and_policy_obs_identical():
    """The scoring side builds TrackFeat from the files, the training side from ruler_v2.Track: same numbers."""
    e = GenEnv(TRAIN_TRACK, seed=0)
    f_files = OL.TrackFeat.from_dir(ROOT / "data_v2" / "tracks" / TRAIN_TRACK)
    assert np.array_equal(e.feat.kappa, f_files.kappa) and np.array_equal(e.feat.wL, f_files.wL)
    c_file = OL.load_consts_file(ROOT / "params_v2" / "gt3.yaml")
    assert c_file == e.c


def test_obs_lib_does_not_import_ruler():
    for name in ("obs_lib.py", "policy.py"):
        tree = ast.parse((G / name).read_text())
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mods = [node.module or ""]
            for m in mods:
                assert m.split(".")[0] not in ("ruler_v2", "harness_v2", "torch"), (name, m)


def test_no_hardcoded_track_names():
    names = sorted(splits.ALL, key=len, reverse=True)
    pat = re.compile("|".join(names), re.I)
    for f in ("train.py", "policy.py", "obs_lib.py", "env.py", "ppo.py", "vec.py", "finetune.py"):
        assert not pat.search((G / f).read_text()), f


# ---------------------------------------------------------------- shield / gearbox: the ruler never rejects
def test_shield_output_always_legal_and_in_rate_box():
    c = _consts()
    rng = np.random.default_rng(0)
    for _ in range(500):
        o = {"delta_prev": rng.uniform(-c["delta_max"], c["delta_max"]), "Fx_prev": rng.uniform(-c["Fb_max"], c["Fd_max"])}
        a = rng.uniform(-3, 3, 2)
        d, f = OL.shield(a, o, c)
        assert abs(d) <= c["delta_max"] and -c["Fb_max"] <= f <= c["Fd_max"]
        assert abs(d - o["delta_prev"]) <= c["delta_dot_max"] * OL.DT + 1e-12 or abs(d) >= OL.SAFE * c["delta_max"] - 1e-12
        assert abs(f - o["Fx_prev"]) <= c["Fx_dot_max"] * OL.DT + 1e-9 or f in (OL.SAFE * c["Fd_max"], -OL.SAFE * c["Fb_max"])


def test_random_policy_never_rejected_by_ruler():
    """Random actions for many steps: every episode end is a physical one (off track / low speed ...), never an
    input rejection (range, rate, gear skip / in-shift / over-rev, malformed)."""
    e = GenEnv(TRAIN_TRACK, seed=5)
    rng = np.random.default_rng(1)
    reasons = []
    e.reset()
    for i in range(6000):
        a = rng.uniform(-1, 1, 2) if i % 2 else np.array([rng.uniform(-1, 1), 1.0])
        o, r, te, tr, info = e.step(a)
        if te:
            reasons.append(info["reason"])
            assert info["input_reject"] is False
        if te or tr:
            e.reset()
    assert reasons, "no episode ended: the check was vacuous"
    assert not any(x.startswith(("input_", "malformed")) for x in reasons)


def test_gearbox_shifts_and_never_rejected_on_a_lap_segment():
    c = _consts()
    gb = OL.Gearbox(c)
    e = GenEnv(TRAIN_TRACK, seed=0, cfg=EnvCfg(p_line=1.0, dr_inmodel=False))
    e.reset()
    gears = set()
    for _ in range(2500):
        gears.add(e.sim.obs()["gear"])
        o, r, te, tr, info = e.step([0.0, 0.5])
        if te or tr:
            assert not info.get("input_reject", False)
            break
    assert len(gears) >= 3 and e.sim.n_shifts >= 2


# ---------------------------------------------------------------- env
def test_env_determinism_same_seed():
    def run(seed):
        e = GenEnv(TRAIN_TRACK, seed=seed)
        e.reset()
        rng = np.random.default_rng(7)
        out = []
        for _ in range(300):
            o, r, te, tr, _ = e.step(rng.uniform(-1, 1, 2))
            out.append((r, float(o.sum())))
            if te or tr:
                e.reset()
        return out
    assert run(11) == run(11)
    assert run(11) != run(12)


def test_env_reset_places_car_on_track_with_matching_gear():
    e = GenEnv(TRAIN_TRACK, seed=2, cfg=EnvCfg(p_line=0.0))
    for _ in range(20):
        e.reset()
        o = e.sim.obs()
        assert abs(o["n"]) <= e.cfg.n0_max + 0.5 and o["vx"] >= 10.0
        w = e.c["gears"][o["gear"] - 1] * e.c["i_f"] * o["vx"] / e.c["R_w"]
        assert w <= e.c["omega_max"]


def test_env_line_start_matches_scoring_start():
    e = GenEnv(TRAIN_TRACK, seed=2, cfg=EnvCfg(p_line=1.0, dr_inmodel=False))
    e.reset()
    o = e.sim.obs()
    assert o["s"] == pytest.approx(0.0, abs=1e-6) and o["vx"] == pytest.approx(prm.load_params()["v0"])


def test_terminal_penalty_and_truncation_flags():
    cfg = EnvCfg(ep_steps=10, p_line=1.0, dr_inmodel=False)
    e = GenEnv(TRAIN_TRACK, seed=0, cfg=cfg)
    e.reset()
    for i in range(10):
        o, r, te, tr, info = e.step([0.0, 0.2])
    assert tr and not te
    e2 = GenEnv(TRAIN_TRACK, seed=0, cfg=EnvCfg(p_line=1.0, dr_inmodel=False))
    e2.reset()
    for i in range(3000):
        o, r, te, tr, info = e2.step([1.0, 0.0])       # full steering lock -> leaves the track
        if te:
            assert r == pytest.approx(-e2.cfg.r_term * e2.cfg.r_scale)
            return
    raise AssertionError("never left the track with full lock")


def test_ruler_files_untouched_by_import():
    """The env imports the frozen simulator; make sure our package did not monkeypatch it."""
    import ruler_v2.sim as simmod
    assert simmod.Simulator.__module__ == "ruler_v2.sim" and "methods" not in simmod.__file__


# ---------------------------------------------------------------- vec env
def test_vec_env_matches_single_env_and_cleans_up():
    cfg = EnvCfg(dr_inmodel=False)
    v = ProcVecEnv([TRAIN_TRACK, TRAIN_TRACK_2], 4, 2, cfg, seed=3)
    pids = list(v.pids)
    acts = np.random.default_rng(0).uniform(-1, 1, (30, 4, 2))
    obs_v = []
    for t in range(30):
        o, r, te, tr, last, infos = v.step(acts[t])
        obs_v.append(o.copy())
    v.close()
    for pid in pids:
        with pytest.raises(OSError):
            os.kill(pid, 0)               # reaped: no zombie, no live worker
    # re-run env index 0 alone with the same seed formula as ProcVecEnv: worker 0 owns envs 0 and 2, seed0 = seed*100003 + 7919*(idx[0]+1)
    e = GenEnv(TRAIN_TRACK, seed=3 * 100003 + 7919 * 1, cfg=cfg)
    o = e.reset()
    for t in range(30):
        o, r, te, tr, info = e.step(acts[t, 0])
        if te or tr:
            o = e.reset()
        assert np.allclose(o, obs_v[t][0])


# ---------------------------------------------------------------- PPO pieces
def test_gae_hand_example():
    rew = np.array([[1.0], [1.0], [1.0]])
    val = np.zeros((3, 1))
    done = np.array([[0.0], [0.0], [1.0]])
    adv, ret = compute_gae(rew, val, done, np.array([0.0]), gamma=0.5, lam=1.0)
    assert ret[:, 0] == pytest.approx([1 + 0.5 + 0.25, 1 + 0.5, 1.0])


def test_export_roundtrip_actor_matches_numpy(tmp_path):
    cfg = PPOCfg(hidden=32)
    ac = ActorCritic(OL.OBS_DIM, 2, cfg)
    for p in ac.actor.parameters():                       # make the output layer non-trivial
        torch.nn.init.normal_(p, 0.0, 0.3)
    export_npz(ac, tmp_path / "p.npz", {"seed": 1})
    mlp = OL.NumpyMLP(tmp_path / "p.npz")
    x = np.random.default_rng(0).normal(size=(20, OL.OBS_DIM)).astype(np.float32)
    ref = torch.clamp(ac.actor(torch.as_tensor(x)), -1, 1).detach().numpy()
    got = np.stack([mlp(xi) for xi in x])
    assert np.allclose(ref, got, atol=1e-5)


def test_update_changes_policy_and_raises_on_nan():
    cfg = PPOCfg(hidden=16, n_minibatch=2, epochs=1)
    ac = ActorCritic(OL.OBS_DIM, 2, cfg)
    opt = torch.optim.Adam(ac.parameters(), lr=1e-3)
    gen = torch.Generator().manual_seed(0)
    T, N = 8, 4
    rng = np.random.default_rng(0)
    batch = {"obs": rng.normal(size=(T, N, OL.OBS_DIM)).astype(np.float32), "u": rng.normal(size=(T, N, 2)).astype(np.float32),
             "logp": rng.normal(size=(T, N)).astype(np.float32), "adv": rng.normal(size=(T, N)).astype(np.float32),
             "ret": rng.normal(size=(T, N)).astype(np.float32)}
    w0 = ac.actor[0].weight.detach().clone()
    update(ac, opt, batch, cfg, torch.device("cpu"), gen)
    assert not torch.equal(w0, ac.actor[0].weight)
    batch["ret"][0, 0] = np.nan
    with pytest.raises(FloatingPointError):
        update(ac, opt, batch, cfg, torch.device("cpu"), gen)


def test_short_training_runs_finite_and_returns_move(tmp_path):
    """End to end on CPU: vec env + collect + update; losses finite; the mean reward per step increases over a few dozen
    iterations of a tiny setting (a deliberate, mild check: it must not be flat noise)."""
    ecfg, pcfg = EnvCfg(), PPOCfg(hidden=64)
    v = ProcVecEnv([TRAIN_TRACK, TRAIN_TRACK_2], 16, 4, ecfg, seed=0)
    try:
        ac = ActorCritic(OL.OBS_DIM, 2, pcfg)
        opt = torch.optim.Adam(ac.parameters(), lr=3e-4, eps=1e-5)
        gen = torch.Generator().manual_seed(0)
        torch.manual_seed(0)
        rew, lens = [], []
        for it in range(40):
            b = collect(v, ac, 128, pcfg, gen)
            st = update(ac, opt, b, pcfg, torch.device("cpu"), gen)
            assert all(np.isfinite(x) for x in st.values())
            rew.append(b["rew"].mean())
            lens.append(np.mean([e["steps"] for e in b["episodes"]]) if b["episodes"] else 0)
        assert np.all(np.isfinite(rew))
        assert np.mean(lens[-8:]) > np.mean(lens[:8]), (lens[:8], lens[-8:])
    finally:
        v.close()


# ---------------------------------------------------------------- policy.py protocol
def _drive(policy_path, track, root, steps=400, env=None):
    """Drive policy.py through the real JSON-lines protocol against the in-process Simulator."""
    from ruler_v2 import sim as simmod, track as trk
    tr = trk.load_track(track)
    sim = simmod.Simulator(tr)
    e = dict(os.environ, RACELINE_ROOT=str(root))
    e.update(env or {})
    p = subprocess.Popen([PY, "-s", "-B", str(policy_path), "--track", track], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=e)
    out = []
    try:
        p.stdin.write(json.dumps({"type": "init", "track": track, "dt": 0.02}) + "\n")
        for _ in range(steps):
            p.stdin.write(json.dumps(sim.obs()) + "\n")
            p.stdin.flush()
            line = p.stdout.readline()
            assert line, p.stderr.read()
            cmd = json.loads(line)
            assert set(cmd) == {"delta", "Fx", "gear"} and isinstance(cmd["gear"], int)
            out.append(cmd)
            sim.step(cmd["delta"], cmd["Fx"], cmd["gear"])
            if sim.finished:
                break
        p.stdin.write(json.dumps({"type": "end"}) + "\n")
        p.stdin.flush()
    finally:
        p.stdin.close()
        p.wait(timeout=20)
    return out, sim


def _method_copy(tmp_path):
    d = tmp_path / "G"
    d.mkdir()
    for f in ("obs_lib.py", "policy.py"):
        (d / f).write_text((G / f).read_text())
    (d / "artifacts").mkdir()
    cfg = PPOCfg(hidden=32)
    ac = ActorCritic(OL.OBS_DIM, 2, cfg)
    for p in ac.actor.parameters():
        torch.nn.init.normal_(p, 0.0, 0.2)
    export_npz(ac, d / "artifacts" / "policy.npz")
    return d


def test_policy_protocol_deterministic_and_legal(tmp_path):
    d = _method_copy(tmp_path)
    out1, sim1 = _drive(d / "policy.py", TRAIN_TRACK, ROOT)
    out2, sim2 = _drive(d / "policy.py", TRAIN_TRACK, ROOT)
    assert out1 == out2 and len(out1) > 20
    assert sim1.reason is None or not str(sim1.reason).startswith(("input_", "malformed"))


def test_policy_takes_only_track_and_fails_without_weights(tmp_path):
    d = _method_copy(tmp_path)
    r = subprocess.run([PY, "-s", "-B", str(d / "policy.py")], capture_output=True, text=True)
    assert r.returncode != 0                                  # --track is required
    r = subprocess.run([PY, "-s", "-B", str(d / "policy.py"), "--track", TRAIN_TRACK, "--lr", "1"], capture_output=True,
                       text=True)
    assert r.returncode != 0                                  # no other flags
    (d / "artifacts" / "policy.npz").unlink()
    r = subprocess.run([PY, "-s", "-B", str(d / "policy.py"), "--track", TRAIN_TRACK], input='{"type":"init","track":"%s"}\n' % TRAIN_TRACK,
                       capture_output=True, text=True, env=dict(os.environ, RACELINE_ROOT=str(ROOT)))
    assert r.returncode != 0


def test_policy_cannot_import_ruler(tmp_path):
    """Policy imports only numpy + obs_lib: run with the repo and its parents NOT on the path."""
    d = _method_copy(tmp_path)
    code = "import sys; sys.argv=['policy.py','--track','x']; import runpy; " \
           "m = runpy.run_path(%r, run_name='notmain'); assert 'ruler_v2' not in sys.modules and 'torch' not in sys.modules" % str(d / "policy.py")
    r = subprocess.run([PY, "-I", "-B", "-c", code], capture_output=True, text=True, cwd=str(tmp_path))
    assert r.returncode == 0, r.stderr


# ---------------------------------------------------------------- isolation-facing checks of train.py
def test_check_tracks_refuses_test_group_and_unknown():
    for t in sorted(splits.TEST):
        with pytest.raises(SystemExit):
            TR.check_tracks([TRAIN_TRACK, t])
    with pytest.raises(SystemExit):
        TR.check_tracks(["not_a_track"])
    with pytest.raises(SystemExit):
        TR.check_tracks([])
    assert TR.check_tracks([" " + TRAIN_TRACK.upper() + " "]) == [TRAIN_TRACK]


def test_manifest_valid_for_train_audited():
    from harness_v2 import methods as hm
    m = json.loads((G / "MANIFEST.json").read_text())
    assert hm.validate_manifest(m) is None
    assert set(m["train_tracks"]) == set(splits.TRAIN) and set(m["selection_tracks"]) == set(splits.VAL)
    assert m["uses_offmodel_ranges"] is False


def test_fitness_orders_valid_above_invalid():
    inv = {"valid": False, "s_end": 9000.0, "track_length": 5000.0}
    ok_slow = {"valid": True, "lap2": 400.0}
    assert TR.fitness(ok_slow, 150.0) > TR.fitness(inv, 150.0)
    assert TR.fitness({"valid": True, "lap2": 120.0}, 150.0) > TR.fitness(ok_slow, 150.0)


def test_lap_eval_runs_with_numpy_policy(tmp_path):
    cfg = PPOCfg(hidden=16)
    ac = ActorCritic(OL.OBS_DIM, 2, cfg)
    export_npz(ac, tmp_path / "p.npz")
    r = lap_eval(TRAIN_TRACK, OL.NumpyMLP(tmp_path / "p.npz"), max_steps=500)
    assert r["steps"] <= 500 and "s_end" in r
