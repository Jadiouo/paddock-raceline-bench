"""Pre-run diagnostic of the noise in network blocks (PLAN.md, "Action noise"): twin test.  The same start and the same network are run twice, once
without noise and once with a steering noise of 0.05 (action units) in the first block of 5 control steps only; the executed steering command
(`delta_prev`) of the two runs is compared over 45 control steps (mean absolute difference, radians, summed over the steps; 48 starts: 8 tracks x 6
seeds, flying starts).  Networks: the saved network of the original run 0 (trained on the original label) and a probe network, 256 x 256 tanh, fitted
for 40 epochs on about 190,000 teacher samples with the arm B label.  Ways of driving: "held5" (the original job: queried at the block start, output
and noise held for the block), "step" (queried at every control step, noise added at every step of the block) and "kick" (queried at every control
step, noise added at the first step only).

    python -B studies/consistent_rate/diag_twin_noise.py > studies/consistent_rate/run/twin_noise_diagnostic.txt
"""
import sys, time, copy
from pathlib import Path
import numpy as np, torch
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "methods" / "G"), str(ROOT / "studies" / "consistent_rate"), str(ROOT)]
import dagger as DG, rollout_stepwise as RS, obs_lib as OL
from env import GenEnv, EnvCfg
torch.set_num_threads(1)
TR = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
# ---- probe net on arm-B labels
RS.TEACHER_BLOCK = "held5"
Xs, Ys = [], []
for nz in (0.02, 0.05):
    for i, t in enumerate(TR):
        job = dict(track=t, n_episodes=30, seed=21000 + i + (50 if nz > 0.03 else 0), beta=1.0, noise=nz, student=None, ep_min_s=4.0, ep_max_s=30.0, repeat=5,
                   line_s=140.0, cfg={}, plan_dir="data_aux/teacher_plans", launch_ramp_m=150.0, slow_w=1.0)
        r = RS.rollout_job_B(job); Xs.append(r["X"]); Ys.append(r["Y"])
X, Y = np.concatenate(Xs), np.concatenate(Ys)
torch.manual_seed(0)
net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 256), torch.nn.Tanh(), torch.nn.Linear(256, 256), torch.nn.Tanh(), torch.nn.Linear(256, 2))
opt = torch.optim.Adam(net.parameters(), lr=1e-3); sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 40)
Xt, Yt = torch.as_tensor(X), torch.as_tensor(Y)
for ep in range(40):
    perm = torch.randperm(len(Xt))
    for i in range(0, len(Xt), 512):
        idx = perm[i:i + 512]; loss = torch.nn.functional.mse_loss(net(Xt[idx]), Yt[idx]); opt.zero_grad(); loss.backward(); opt.step()
    sch.step()
lin = [m for m in net if isinstance(m, torch.nn.Linear)]
arrs = [(m.weight.detach().numpy().astype(np.float64), m.bias.detach().numpy().astype(np.float64)) for m in lin]
PROBE = OL.NumpyMLP.from_arrays(arrs)
ORIG = OL.NumpyMLP(str(ROOT / "studies/rg2_eval/run/v_w8/policy_alone.npz"))
print("probe trained, samples", len(X), flush=True)

def traj(netf, track, seed, mode, nz, T=45):
    cfg = EnvCfg(ep_steps=10 ** 9, p_line=0.0, p_plan=0.6)
    plan, _ = DG._get(track, "data_aux/teacher_plans")
    env = GenEnv(track, seed=seed, cfg=cfg, plan=plan)
    obs = env.reset(); out = []; a_held = None
    for k in range(T):
        if mode == "held5":
            if k % 5 == 0: a_held = netf(obs)
            a = a_held.copy()
            if k < 5: a = np.clip(a + nz, -1, 1)
        else:
            a = netf(obs)
            if (mode == "step" and k < 5) or (mode == "kick" and k == 0): a = np.clip(a + nz, -1, 1)
        obs, r, term, trunc, info = env.step(a)
        if term or trunc: return None
        out.append(env.obs_raw["delta_prev"])
    return np.array(out)

nzv = np.array([0.05, 0.0])
def run(netf, mode, label):
    devs = []
    for i, t in enumerate(TR):
        for s in range(6):
            seed = 3000 + 10 * i + s
            c = traj(netf, t, seed, mode, np.zeros(2)); n = traj(netf, t, seed, mode, nzv)
            if c is None or n is None: continue
            devs.append(np.abs(n - c))
    D = np.array(devs)
    m = D.mean(0)
    print(f"{label:42s} n={len(D):2d} mean|d delta| rad at step 1,5,10,20,40: " + " ".join(f"{m[j-1]:.4f}" for j in (1, 5, 10, 20, 40)) + f" | sum over 45 steps {m.sum():.3f} | max {D.max():.3f}", flush=True)
run(ORIG, "held5", "original-label net, held5 (original job)")
run(ORIG, "step", "original-label net, every step, step")
run(ORIG, "kick", "original-label net, every step, kick")
run(PROBE, "step", "arm-B-label net, every step, step")
run(PROBE, "kick", "arm-B-label net, every step, kick")
