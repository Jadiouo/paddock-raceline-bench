"""T4 speed benchmark for the generalist driver R-G (UNAUDITED, provisional, not ranked).  Runs on Colab through
    scripts/colab_job.py --preset t4bench      (full, about 45-60 min)      /  --preset t4check  (quick, about 10 min)
and never locally.  Every measurement is an `item`: an exception is recorded (traceback) and the run goes on, the json is
rewritten after every item, so a deadline kill keeps the partial result.  Progress and per-step times are printed as it goes.

Items (in this order):  info, warmup (GPU clocks settle), breakdown (profiler: kernel count / GPU time of one eager sim step,
fp32 vs fp64 probe), ruler_equiv (float64 vs float32 against the frozen numpy ruler, replayed commands), env_equiv (env-level
agreement of the speed options), env_N{4096,16384,65536} (tdyn+tenv car-control-steps/s for each option set, peak VRAM),
update (PPO update time: fp16 on/off, compile on/off, minibatch count; fp16 vs fp32 agreement), collect (rollout with the
policy, best env option set), e2e (one collect + one update, the numbers the 2e9-step estimate is built from).
"""
import argparse
import gc
import json
import platform
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "methods" / "G"))
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import numpy as np  # noqa: E402
import torch  # noqa: E402

T0 = time.time()
R = {"status": "unaudited", "ranking": "none (provisional, not ranked)", "items": {}}
OUT = None
BUDGET_S = 3600.0
DEV = "cuda"
TRACKS = ("sakhir", "oschersleben", "brandshatch", "sepang", "spielberg", "sochi", "zandvoort", "montreal")   # training group only
CONFIGS = {                                  # name -> options
    "eager": {},                                                         # original code path (host syncs in reset)
    "simgraph": {"sim_graph": 1},                                        # existing: CUDA graph of the simulator step only
    "sync_eager": {"sync": 1},                                           # pure-function sub-steps + masked reset, no graph
    "envgraph": {"env_graph": 1},                                        # whole env step in one CUDA graph
    "envgraph_p32": {"env_graph": 1, "proj32": 1},
    "compile": {"compile": 1},                                           # torch.compile of the sub-step, no graph
    "compile_envgraph": {"compile": 1, "env_graph": 1},
    "compile_envgraph_p32": {"compile": 1, "env_graph": 1, "proj32": 1},
    "compile_envgraph_trig": {"compile": 1, "env_graph": 1, "trig": 1},
    "compile_envgraph_trig_p32": {"compile": 1, "env_graph": 1, "trig": 1, "proj32": 1},
    "compile_envgraph_trig_rel": {"compile": 1, "env_graph": 1, "trig": 1, "rel": 1},
    "compile_envgraph_rel": {"compile": 1, "env_graph": 1, "rel": 1},
}
PLAN = {4096: ["eager", "simgraph", "sync_eager", "envgraph", "envgraph_p32", "compile", "compile_envgraph", "compile_envgraph_trig", "compile_envgraph_trig_p32"],
        16384: ["eager", "simgraph", "envgraph", "envgraph_p32", "compile_envgraph", "compile_envgraph_trig", "compile_envgraph_trig_p32"],
        65536: ["eager", "simgraph", "envgraph", "envgraph_p32", "compile_envgraph", "compile_envgraph_p32", "compile_envgraph_trig", "compile_envgraph_trig_p32"]}
PLAN2 = {n: ["compile_envgraph", "compile_envgraph_trig", "compile_envgraph_trig_p32", "compile_envgraph_trig_rel", "compile_envgraph_rel"] for n in (1024, 4096, 16384, 65536)}
_PLANS = {}


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def save():
    if OUT:
        Path(OUT).parent.mkdir(parents=True, exist_ok=True)
        Path(OUT).write_text(json.dumps(R, indent=1, default=str))


def left():
    return BUDGET_S - (time.time() - T0)


ONLY = None


def item(name, fn, need_s=0.0):
    if ONLY and name not in ONLY:
        return None
    if left() < need_s:
        R["items"][name] = {"ok": False, "skipped": f"budget ({left():.0f}s left < {need_s:.0f}s)"}
        log(f"SKIP {name}")
        save()
        return None
    log(f"== {name}")
    t = time.time()
    try:
        r = fn()
        R["items"][name] = {"ok": True, "wall_s": time.time() - t, "result": r}
    except Exception as e:                                   # noqa: BLE001  (fail-soft by design)
        R["items"][name] = {"ok": False, "wall_s": time.time() - t, "error": repr(e), "traceback": traceback.format_exc()[-3000:]}
        log(f"FAILED {name}: {e!r}")
    cleanup()
    save()
    return R["items"][name].get("result")


def sync():
    torch.cuda.synchronize()


def cleanup():
    gc.collect()
    try:
        torch._dynamo.reset()
    except Exception:                                        # noqa: BLE001
        pass
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def smi():
    try:
        q = "clocks.sm,clocks.max.sm,temperature.gpu,power.draw,clocks_throttle_reasons.active,memory.used"
        return subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception as e:                                   # noqa: BLE001
        return f"nvidia-smi failed: {e!r}"


def plans():
    if not _PLANS:
        import teach
        from harness_v2 import splits
        assert all(t in splits.TRAIN | splits.VAL for t in TRACKS)
        for t in TRACKS:
            if t in teach.available_plans():
                _PLANS[t] = teach.load_plan(t)
    return _PLANS


def build_env(N, cfg, dtype=torch.float32, seed=0):
    from tenv import TorchEnv, TEnvCfg
    c = CONFIGS[cfg]
    env = TorchEnv(list(TRACKS), N, TEnvCfg(), DEV, dtype, seed=seed, plans=plans())
    if c.get("sim_graph"):
        env.sim.enable_cuda_graph()
    elif c.get("sync") or c.get("compile") or c.get("env_graph") or c.get("proj32") or c.get("trig") or c.get("rel"):
        env.enable_syncfree(compile_sim=bool(c.get("compile")), proj32=bool(c.get("proj32")), fastrig=bool(c.get("trig")), projrel=bool(c.get("rel")))
        if c.get("env_graph"):
            env.enable_graph()
    return env


def vram():
    return {"vram_peak_alloc_MiB": torch.cuda.max_memory_allocated() / 2 ** 20, "vram_peak_reserved_MiB": torch.cuda.max_memory_reserved() / 2 ** 20}


def time_env(env, N, secs):
    """policy steps/s of env.step with a fixed action; calibrates on 2 steps first, prints progress."""
    a = torch.zeros(N, 2, device=DEV)
    a[:, 1] = 0.3
    env.step(a)
    sync()
    t = time.time()
    env.step(a)
    env.step(a)
    sync()
    per = (time.time() - t) / 2
    chunk = int(min(50, max(1, 1.0 / max(per, 1e-6))))
    minsteps = 2
    n, t0, last = 0, time.time(), time.time()
    while True:
        for _ in range(chunk):
            env.step(a)
        sync()
        n += chunk
        el = time.time() - t0
        if time.time() - last > 5:
            log(f"    {n} policy steps, {el:.1f}s, {n / el:.2f} steps/s")
            last = time.time()
        if (el >= secs and n >= minsteps) or el > 3 * secs + 10:
            break
    rep = env.cfg.action_repeat
    return {"calib_s_per_step": per, "n_steps": n, "wall_s": el, "policy_steps_per_s": n / el,
            "car_ctrl_steps_per_s": N * rep * n / el}


def env_matrix(N, secs, cfgs=None):
    out = {}
    for cfg in (cfgs or PLAN[N]):
        if left() < 120:
            out[cfg] = {"skipped": "budget"}
            continue
        torch.cuda.reset_peak_memory_stats()
        log(f"-- N={N} {cfg}")
        t = time.time()
        try:
            env = build_env(N, cfg)
            sync()
            b = time.time() - t
            log(f"   built in {b:.1f}s (compile / capture included)")
            r = time_env(env, N, secs)
            r["build_s"] = b
            r.update(vram())
            r["smi"] = smi()
            log(f"   {cfg}: {r['car_ctrl_steps_per_s']:.3e} car-ctrl-steps/s  ({r['policy_steps_per_s']:.2f} policy steps/s)")
            del env
        except Exception as e:                               # noqa: BLE001
            r = {"error": repr(e), "traceback": traceback.format_exc()[-2500:]}
            log(f"   {cfg} FAILED: {e!r}")
        out[cfg] = r
        R["items"].setdefault(f"env_N{N}", {"ok": True, "partial": True, "result": out})
        R["items"][f"env_N{N}"]["result"] = out
        save()
        cleanup()
    return out


def warmup(seconds):
    x = torch.randn(4096, 4096, device=DEV, dtype=torch.float16)
    y = torch.randn(4096, 4096, device=DEV, dtype=torch.float16)
    f = torch.randn(2048, 2048, device=DEV)
    t, n, rows = time.time(), 0, []
    while time.time() - t < seconds:
        for _ in range(20):
            x @ y
            f @ f
        sync()
        n += 1
        if n % 10 == 0:
            rows.append(smi())
            log("   ", rows[-1])
    del x, y, f
    # fp32 matmul TFLOPS after warm-up
    a = torch.randn(4096, 4096, device=DEV)
    sync()
    t = time.time()
    for _ in range(10):
        a @ a
    sync()
    return {"fp32_matmul_TFLOPS": 10 * 2 * 4096 ** 3 / (time.time() - t) / 1e12, "smi_samples": rows[-3:], "smi_end": smi()}


def breakdown(N=4096):
    """One eager sim step: how many kernels, how much GPU time vs wall (launch-bound?), plus an fp32 / fp64 throughput probe."""
    from tenv import TorchEnv, TEnvCfg
    env = TorchEnv(list(TRACKS), N, TEnvCfg(), DEV, torch.float32, seed=0, plans=plans())
    sim = env.sim
    d = torch.zeros(N, device=DEV)
    F = torch.zeros(N, device=DEV)
    g = sim.k.clone()
    sim.step(d, F, g)
    sync()
    t = time.time()
    sim.step(d, F, g)
    sync()
    wall = time.time() - t
    res = {"N": N, "eager_sim_control_step_wall_s": wall}
    from torch.profiler import profile, ProfilerActivity
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        sim.step(d, F, g)
        sync()
    ev = [e for e in prof.key_averages() if e.device_type == torch.autograd.DeviceType.CUDA]
    res["n_kernel_launches"] = int(sum(e.count for e in ev))
    res["cuda_time_total_ms"] = float(sum(getattr(e, "device_time_total", getattr(e, "cuda_time_total", 0.0)) for e in ev)) / 1e3
    top = sorted(ev, key=lambda e: -getattr(e, "device_time_total", getattr(e, "cuda_time_total", 0.0)))[:8]
    res["top_kernels"] = [(e.key[:90], int(e.count), float(getattr(e, "device_time_total", getattr(e, "cuda_time_total", 0.0))) / 1e3) for e in top]
    # time of project (float64 search) vs float32 search vs step_core, 20 reps
    from tdyn import project
    X, Y, s = sim.X.clone(), sim.Y.clone(), sim.s.clone()

    def tm(fn, reps=20):
        fn()
        sync()
        t = time.time()
        for _ in range(reps):
            fn()
        sync()
        return (time.time() - t) / reps
    res["project_f64_ms"] = 1e3 * tm(lambda: project(sim.bank, sim.tid, X, Y, s, False))
    res["project_f32search_ms"] = 1e3 * tm(lambda: project(sim.bank, sim.tid, X, Y, s, True))
    dist = (sim.mu0f, sim.mu0r, sim.CdA, sim.ClA)
    res["step_core_rk4_fp32_ms"] = 1e3 * tm(lambda: sim.veh.step_core(sim.X, sim.Y, sim.psi, sim.vx, sim.vy, sim.r, d, F, sim.ax, sim.ay, sim.k, sim.ks, sim.tau, dist))
    # throughput probe: 64 fma per element
    for dt in (torch.float32, torch.float64):
        x = torch.randn(1 << 24, device=DEV, dtype=dt)
        y = torch.randn(1 << 24, device=DEV, dtype=dt)

        def fma():
            z = x
            for _ in range(64):
                z = torch.addcmul(y, z, y)
            return z
        t_ = tm(fma, 5)
        res[f"probe_fma_{str(dt)[6:]}_GFLOPS"] = 64 * 2 * (1 << 24) / t_ / 1e9
    return res


def replay2(tracks, recs, dtype, functional, proj32, fastrig=False, projrel=False):
    from tdyn import TrackBank, BatchSim
    from ruler_v2 import params as prm
    bank = TrackBank(tracks, DEV)
    tid = torch.arange(len(tracks), device=DEV)
    bs = BatchSim(bank, tid, device=DEV, dtype=dtype)
    bs.proj32 = proj32
    bs.fastrig = fastrig
    bs.projrel = projrel
    if projrel:
        bank.build_rel()
    if functional:
        bs.set_functional(False)
    p = prm.load_params()
    idx = torch.arange(len(tracks), device=DEV)
    z = torch.zeros(len(tracks), dtype=torch.float64, device=DEV)
    bs.place(idx, z, z, z, z + p["v0"], int(round(p["gear0"])), line=True)
    n = min(len(r[0]) for r in recs)
    out = np.zeros((n, len(tracks), 9))
    for t in range(n):
        d = torch.tensor([r[0][t][0] for r in recs], dtype=dtype, device=DEV)
        F = torch.tensor([r[0][t][1] for r in recs], dtype=dtype, device=DEV)
        g = torch.tensor([r[0][t][2] for r in recs], dtype=torch.long, device=DEV)
        bs.step(d, F, g)
        out[t] = torch.stack([bs.X, bs.Y, bs.psi, bs.vx.double(), bs.vy.double(), bs.r.double(), bs.n, bs.s, bs.k.double()], dim=1).cpu().numpy()
    return out, bs


def ruler_equiv(steps, tracks=("sakhir", "montreal")):
    import equiv
    recs = [equiv.record(t, steps) for t in tracks]
    variants = {"f64_eager": (torch.float64, False, False), "f32_eager": (torch.float32, False, False),
                "f32_functional": (torch.float32, True, False), "f32_functional_p32": (torch.float32, True, True),
                "f64_functional_trig": (torch.float64, True, False, True), "f32_functional_trig": (torch.float32, True, False, True),
                "f32_functional_trig_p32": (torch.float32, True, True, True), "f32_functional_trig_rel": (torch.float32, True, False, True, True)}
    outs, res = {}, {"steps": steps, "tracks": list(tracks)}
    for k, v_ in variants.items():
        dt, fn, p32 = v_[:3]
        t = time.time()
        out, bs = replay2(list(tracks), recs, dt, fn, p32, len(v_) > 3 and v_[3], len(v_) > 4 and v_[4])
        outs[k] = out
        cmp_ = equiv.compare(list(tracks), recs, out, bs)
        res[k] = {"wall_s": time.time() - t, **{tr: {"pos_err_max_m": v["pos_err_max_m"], "max_abs": v["max_abs"], "final_abs": v["final_abs"],
                                                      "gear_mismatch_steps": v["gear_mismatch_steps"], "torch_code": v["torch_code"]} for tr, v in cmp_.items()}}
        log(f"   {k}: " + ", ".join(f"{tr} pos_err_max={v['pos_err_max_m']:.2e} m" for tr, v in cmp_.items()))
    d = outs["f32_eager"] - outs["f64_eager"]
    d[:, :, 2] = (d[:, :, 2] + np.pi) % (2 * np.pi) - np.pi
    res["f32_minus_f64"] = {"max_abs_pos_m": float(np.max(np.hypot(d[:, :, 0], d[:, :, 1]))), "max_abs_vx": float(np.max(np.abs(d[:, :, 3]))),
                            "max_abs_psi": float(np.max(np.abs(d[:, :, 2]))), "max_abs_s": float(np.max(np.abs(d[:, :, 7])))}
    for k in ("f32_functional", "f32_functional_p32", "f32_functional_trig", "f32_functional_trig_p32", "f32_functional_trig_rel", "f64_functional_trig"):
        e = outs[k] - outs["f32_eager"]
        e[:, :, 2] = (e[:, :, 2] + np.pi) % (2 * np.pi) - np.pi
        res[f"{k}_minus_f32_eager"] = {"max_abs_pos_m": float(np.max(np.hypot(e[:, :, 0], e[:, :, 1]))), "max_abs_vx": float(np.max(np.abs(e[:, :, 3]))),
                                       "max_abs_s": float(np.max(np.abs(e[:, :, 7])))}
    res["known_reference"] = "full lap2 time difference float32 vs ruler = 4.5e-5 s (report/rg_smoke_v2.md); not re-measured here (two laps eager are too slow)"
    return res


def env_equiv(N, steps):
    """Agreement of the speed options with the eager float32 env (same seed): observations of the cars that have not finished /
    crashed in either run (a reset draws different random numbers in the masked path, so cars are compared until their first done)."""
    variants = [("f32_eager", "eager", torch.float32), ("f64_eager", "eager", torch.float64), ("sync_eager", "sync_eager", torch.float32),
                ("envgraph", "envgraph", torch.float32), ("envgraph_p32", "envgraph_p32", torch.float32),
                ("compile_envgraph", "compile_envgraph", torch.float32),
                ("compile_envgraph_trig", "compile_envgraph_trig", torch.float32), ("compile_envgraph_trig_p32", "compile_envgraph_trig_p32", torch.float32),
                ("compile_envgraph_trig_rel", "compile_envgraph_trig_rel", torch.float32)]
    traj = {}
    for name, cfg, dt in variants:
        if left() < 120:
            break
        try:
            env = build_env(N, cfg, dt, seed=3)
            g = torch.Generator(device=DEV).manual_seed(11)
            obs_l, done_l = [], []
            t = time.time()
            for k in range(steps):
                a = (torch.rand(N, 2, device=DEV, generator=g) * 2 - 1) * 0.15
                a[:, 1] = 0.3
                o, r, te, tr, last, info = env.step(a)
                obs_l.append(o.clone())
                done_l.append(info["done"].clone())
            sync()
            traj[name] = (torch.stack(obs_l), torch.stack(done_l))
            log(f"   {name}: {steps} steps in {time.time() - t:.1f}s")
            del env
        except Exception as e:                               # noqa: BLE001
            traj[name] = None
            R.setdefault("env_equiv_errors", {})[name] = traceback.format_exc()[-1500:]
            log(f"   {name} FAILED {e!r}")
        cleanup()
    res = {"N": N, "steps": steps}
    ref = traj.get("f32_eager")
    for name, tj in traj.items():
        if name == "f32_eager" or tj is None or ref is None:
            continue
        ever = (ref[1] | tj[1]).float().cumsum(0) > 0                       # [steps, N] done at or before step k in either run
        diff = (tj[0] - ref[0]).abs().max(-1).values                       # [steps, N]
        diff = torch.where(ever, torch.zeros_like(diff), diff)
        res[name] = {"max_abs_obs_diff": float(diff.max()), "mean_abs_obs_diff": float(diff.sum() / (~ever).sum().clamp(min=1)),
                     "cars_compared_last_step": int((~ever[-1]).sum()), "done_flag_mismatches": int((ref[1] != tj[1]).sum())}
    return res


def make_batch(B, device, ac):
    from obs_lib import OBS_DIM
    from ppo import gauss_logp
    obs = torch.randn(B, OBS_DIM, device=device).clamp(-3, 3)
    with torch.no_grad():
        mean = ac.actor(obs)
        u = mean + ac.log_std.exp() * torch.randn_like(mean)
        lp = gauss_logp(u, mean, ac.log_std)
    adv, ret = torch.randn(B, device=device), torch.randn(B, device=device)
    return {"obs": obs.view(1, B, -1), "u": u.view(1, B, 2), "logp": lp.view(1, B), "adv": adv.view(1, B), "ret": ret.view(1, B)}


def new_ac(cfg):
    from ppo import ActorCritic
    from obs_lib import OBS_DIM
    torch.manual_seed(0)
    ac = ActorCritic(OBS_DIM, 2, cfg).to(DEV)
    ac.amp, ac.fast = cfg.amp, cfg.fast
    return ac


def update_bench(B, reps=2):
    from ppo import PPOCfg, update
    out = {"B": B}
    rows = [("orig_fp32", dict()), ("fast_fp32", dict(fast=True)), ("fast_fp16", dict(fast=True, amp=True)),
            ("fast_fp32_compile", dict(fast=True, compile_net=True)), ("fast_fp16_compile", dict(fast=True, amp=True, compile_net=True)),
            ("fast_fp16_mb4", dict(fast=True, amp=True, n_minibatch=4)), ("fast_fp16_mb16", dict(fast=True, amp=True, n_minibatch=16)),
            ("fast_fp16_mb32", dict(fast=True, amp=True, n_minibatch=32))]
    for name, kw in rows:
        if left() < 90:
            out[name] = {"skipped": "budget"}
            continue
        try:
            cfg = PPOCfg(**kw)
            ac = new_ac(cfg)
            opt = torch.optim.Adam(ac.parameters(), lr=1e-4, eps=1e-5)
            gen = torch.Generator().manual_seed(0)
            batch = make_batch(B, DEV, ac)
            torch.cuda.reset_peak_memory_stats()
            t = time.time()
            update(ac, opt, batch, cfg, torch.device(DEV), gen)       # warm-up (+ compile)
            sync()
            first = time.time() - t
            ts = []
            for _ in range(reps):
                t = time.time()
                st = update(ac, opt, batch, cfg, torch.device(DEV), gen)
                sync()
                ts.append(time.time() - t)
            out[name] = {"first_call_s": first, "update_s": float(np.mean(ts)), "samples_per_s": B * cfg.epochs / float(np.mean(ts)), "stats": st, **vram()}
            log(f"   {name}: {np.mean(ts):.3f}s per update (first {first:.1f}s)  {st}")
            del ac, opt, batch
        except Exception as e:                               # noqa: BLE001
            out[name] = {"error": repr(e), "traceback": traceback.format_exc()[-2000:]}
            log(f"   {name} FAILED {e!r}")
        cleanup()
    # fp16 vs fp32 agreement after one identical update (same init, batch, permutation seed)
    try:
        res = {}
        for name, kw in (("fp32", dict(fast=True, epochs=1)), ("fp16", dict(fast=True, amp=True, epochs=1))):
            cfg = PPOCfg(**kw)
            ac = new_ac(cfg)
            opt = torch.optim.Adam(ac.parameters(), lr=1e-3, eps=1e-5)
            torch.manual_seed(5)
            batch = make_batch(262144, DEV, ac)
            import ppo
            ppo._DEVGEN.clear()
            ppo._SCALER.clear()
            update(ac, opt, batch, cfg, torch.device(DEV), torch.Generator().manual_seed(0))
            with torch.no_grad():
                probe = batch["obs"][0, :20000]
                res[name] = (ac.actor(probe).float().cpu(), ac.critic(probe).float().cpu(), torch.cat([p.detach().flatten() for p in ac.parameters()]).cpu())
        out["fp16_vs_fp32_after_one_update"] = {
            "max_abs_actor_mean_diff": float((res["fp32"][0] - res["fp16"][0]).abs().max()),
            "max_abs_value_diff": float((res["fp32"][1] - res["fp16"][1]).abs().max()),
            "param_rel_l2_diff": float((res["fp32"][2] - res["fp16"][2]).norm() / res["fp32"][2].norm())}
    except Exception as e:                                   # noqa: BLE001
        out["fp16_vs_fp32_after_one_update"] = {"error": repr(e), "traceback": traceback.format_exc()[-1500:]}
    return out


def prof_compiled(N=16384, trig=False):
    """Where does the GPU time of the compiled step go?  Profiles 1 policy step of the compiled sync-free env (no graph)."""
    from torch.profiler import profile, ProfilerActivity
    env = build_env(N, "compile_envgraph_trig" if trig else "compile")  # (compile only: no graph, so the profiler sees the kernels)
    a = torch.zeros(N, 2, device=DEV)
    a[:, 1] = 0.3
    for _ in range(3):
        env.step(a)
    sync()
    t = time.time()
    env.step(a)
    sync()
    res = {"N": N, "wall_s_per_policy_step": time.time() - t}
    with profile(activities=[ProfilerActivity.CUDA]) as pr:
        env.step(a)
        sync()
    ev = [e for e in pr.key_averages()]
    tot = lambda e: float(getattr(e, "device_time_total", getattr(e, "cuda_time_total", 0.0)))
    res["n_kernel_launches"] = int(sum(e.count for e in ev))
    res["gpu_time_ms"] = sum(tot(e) for e in ev) / 1e3
    res["top"] = [(e.key[:110], int(e.count), tot(e) / 1e3) for e in sorted(ev, key=lambda e: -tot(e))[:25]]
    return res


def best_cfg(N):
    r = R["items"].get(f"env_N{N}", {}).get("result", {})
    ok = {k: v for k, v in r.items() if isinstance(v, dict) and "car_ctrl_steps_per_s" in v}
    return max(ok, key=lambda k: ok[k]["car_ctrl_steps_per_s"]) if ok else None


def collect_bench(N, T):
    from ppo import PPOCfg, collect_t, RolloutBufs
    cfg_name = best_cfg(N)
    if cfg_name is None:
        raise RuntimeError(f"no working env configuration for N={N}")
    env = build_env(N, cfg_name)
    out = {"N": N, "T": T, "env_config": cfg_name}
    for name, kw, buf in (("orig_dist_fp32", dict(), False), ("fast_fp32_prealloc", dict(fast=True), True), ("fast_fp16_prealloc", dict(fast=True, amp=True), True)):
        cfg = PPOCfg(**kw)
        ac = new_ac(cfg)
        bufs = RolloutBufs(torch.device(DEV)) if buf else None
        obs = env.obs()
        torch.cuda.reset_peak_memory_stats()
        _, obs = collect_t(env, ac, 2, cfg, obs, bufs)
        sync()
        t = time.time()
        batch, obs = collect_t(env, ac, T, cfg, obs, bufs)
        sync()
        dt = time.time() - t
        out[name] = {"collect_s": dt, "car_ctrl_steps_per_s": N * T * env.cfg.action_repeat / dt, **vram(),
                     "finite": bool(torch.isfinite(batch["rew"]).all() and torch.isfinite(batch["logp"]).all())}
        log(f"   {name}: {dt:.2f}s  {out[name]['car_ctrl_steps_per_s']:.3e} car-ctrl-steps/s")
        del ac, batch
    return out


def e2e(N, T):
    from ppo import PPOCfg, collect_t, update, RolloutBufs
    cfg_name = best_cfg(N)
    env = build_env(N, cfg_name)
    cfg = PPOCfg(fast=True, amp=True)
    ac = new_ac(cfg)
    opt = torch.optim.Adam(ac.parameters(), lr=1e-4, eps=1e-5)
    gen = torch.Generator().manual_seed(0)
    bufs = RolloutBufs(torch.device(DEV))
    obs = env.obs()
    torch.cuda.reset_peak_memory_stats()
    batch, obs = collect_t(env, ac, 2, cfg, obs, bufs)
    its = []
    for _ in range(2):
        t0 = time.time()
        batch, obs = collect_t(env, ac, T, cfg, obs, bufs)
        sync()
        t1 = time.time()
        st = update(ac, opt, batch, cfg, torch.device(DEV), gen)
        sync()
        t2 = time.time()
        its.append((t1 - t0, t2 - t1))
    tc, tu = np.mean([i[0] for i in its]), np.mean([i[1] for i in its])
    rep = env.cfg.action_repeat
    return {"N": N, "T": T, "env_config": cfg_name, "collect_s": tc, "update_s": tu, "iter_ctrl_steps": N * T * rep,
            "iter_ctrl_steps_per_s": N * T * rep / (tc + tu), "stats": st, **vram(), "smi": smi()}


def main(argv=None):
    global OUT, BUDGET_S
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="t4bench.json")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--budget-min", type=float, default=60.0)
    ap.add_argument("--equiv-steps", type=int, default=200)
    ap.add_argument("--equiv-n", type=int, default=4096)
    ap.add_argument("--plan2", action="store_true", help="only the compile + projection variants (second round)")
    ap.add_argument("--only", default=None, help="comma list of item names to run (debugging)")
    ap.add_argument("--warmup-s", type=float, default=120.0)
    a = ap.parse_args(argv)
    global ONLY
    if a.plan2:
        PLAN.update(PLAN2)
    OUT, BUDGET_S = a.out, a.budget_min * 60
    ONLY = set(a.only.split(",")) if a.only else None
    q = a.quick
    R["args"] = vars(a)
    R["info"] = {"python": platform.python_version(), "torch": torch.__version__, "cuda_available": torch.cuda.is_available(),
                 "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
                 "total_MiB": torch.cuda.get_device_properties(0).total_memory / 2 ** 20 if torch.cuda.is_available() else None,
                 "smi0": smi()}
    if not torch.cuda.is_available():
        raise SystemExit("no CUDA device")
    torch._dynamo.config.cache_size_limit = 64
    log("info", R["info"])
    save()
    item("warmup", lambda: warmup(10 if q else a.warmup_s))
    item("breakdown", lambda: breakdown(1024 if q else 4096))
    item("ruler_equiv", lambda: ruler_equiv(60 if q else a.equiv_steps), 240)
    item("env_equiv", lambda: env_equiv(1024 if q else a.equiv_n, 10 if q else 25), 300)
    secs = 3 if q else 12
    sizes = (1024,) if q else (4096, 16384)
    if q:
        PLAN[1024] = list(PLAN[4096])
    for N in sizes:
        item(f"env_N{N}", lambda N=N: env_matrix(N, secs), 300)
    if not q:
        item("env_N4096_fp64", lambda: _fp64_row(4096, secs), 120)
    item("prof", lambda: prof_compiled(4096 if q else 16384), 120)
    item("prof_trig", lambda: prof_compiled(4096 if q else 16384, True), 120)
    item("update", lambda: update_bench(262144 if q else 65536 * 64), 240)
    if not q:
        item("env_N65536", lambda: env_matrix(65536, secs), 600)
    n_big = 1024 if q else 65536
    item("collect", lambda: collect_bench(n_big, 8 if q else 16), 240)
    item("e2e", lambda: e2e(n_big, 8 if q else 16), 240)
    R["total_wall_s"] = time.time() - T0
    R["smi_end"] = smi()
    save()
    log("DONE", json.dumps({k: (v.get("ok"), v.get("error")) for k, v in R["items"].items()}))


def _fp64_row(N, secs):
    out = {}
    for name, cfg in (("float64_envgraph", "envgraph"), ("float64_eager", "eager")):
        torch.cuda.reset_peak_memory_stats()
        try:
            env = build_env(N, cfg, torch.float64)
            out[name] = time_env(env, N, secs)
            out[name].update(vram())
            log(f"   {name}: {out[name]['car_ctrl_steps_per_s']:.3e}")
            del env
        except Exception as e:                               # noqa: BLE001
            out[name] = {"error": repr(e), "traceback": traceback.format_exc()[-1500:]}
        cleanup()
    return out


if __name__ == "__main__":
    main()
