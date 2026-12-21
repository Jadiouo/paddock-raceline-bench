"""Code tests of studies/prev_command/ (run before the chain; no track is evaluated, no result is produced; a few seconds).

    .venv/bin/python -B studies/prev_command/selftest.py

1. The inputs 7 and 8 of the observation are the previous steering and throttle/brake commands, and the observation has 33 values.
2. `fit_masked` (mode OFF) gives the same weights and losses, bit for bit, as `methods/G/dagger.py: fit`, and has the same signature and defaults.
3. P1: after the fit the first-layer weights of inputs 7 and 8 are exactly 0, the network output does not change when the two inputs change, and the result
   equals that of an independent implementation (zero the weights, zero the two columns of the data, call the original fit).
4. P2: the masked share is close to p, both inputs are masked together, and the same call gives the same result twice; the order of the batches is that of the original.
"""
import copy
import inspect
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "methods" / "G"), str(ROOT)]
import dagger as DG
import obs_lib as OL
import ppo
import fit_masked as FM
from ruler_v2 import params as prm

torch.set_num_threads(1)
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("ok   " if cond else "FAIL ") + name)


def same_state(a, b):
    sa, sb = a.state_dict(), b.state_dict()
    return all(torch.equal(sa[k], sb[k]) for k in sa)


# ---- 1. layout
c = OL.consts_from_params(prm.load_params())
feat = OL.TrackFeat(np.zeros(200), np.full(200, 10.0), np.full(200, 10.0), 2000.0)
o = {"vx": 30.0, "vy": 0.1, "r": 0.05, "s": 100.0, "n": 0.5, "dpsi": 0.01, "delta_prev": 0.1, "Fx_prev": 5000.0, "gear": 3, "gear_target": 3,
     "shift_left_ms": 0, "t": 1.0, "lap": 1}
v = OL.build_obs(o, feat, c)
check("observation has 33 values", OL.OBS_DIM == 33 and len(v) == 33)
check("input 7 = delta_prev / delta_max, input 8 = Fx_prev / 20000",
      abs(v[7] - 0.1 / c["delta_max"]) < 1e-6 and abs(v[8] - 5000.0 / 20000.0) < 1e-6 and FM.PREV_COLS == (7, 8))
o2 = dict(o, delta_prev=-0.2, Fx_prev=-9000.0)
v2 = OL.build_obs(o2, feat, c)
check("changing only the previous commands changes only inputs 7 and 8", [i for i in range(33) if v[i] != v2[i]] == [7, 8])

# ---- 2. OFF == original
a0, b0 = inspect.signature(DG.fit), inspect.signature(FM.make_fit("OFF"))
check("same signature and defaults as dagger.fit", str(a0) == str(b0))
rng = np.random.default_rng(0)
X = rng.normal(size=(3000, 33)).astype(np.float32)
X[:, 7:9] = rng.uniform(0.2, 1.0, size=(3000, 2)).astype(np.float32)      # nonzero, so that masking is visible
Y = np.tanh(X[:, :2] + 0.5 * X[:, 7:9]).astype(np.float32)
pcfg = ppo.PPOCfg(hidden=32, n_layers=2)
torch.manual_seed(3)
base = ppo.ActorCritic(33, 2, pcfg).actor


def fresh():
    return copy.deepcopy(base)


A, B = fresh(), fresh()
h1 = DG.fit(A, X, Y, 3, 1e-3, batch=256, seed=5)
h2 = FM.make_fit("OFF")(B, X, Y, 3, 1e-3, batch=256, seed=5)
check("mode OFF: weights bit-identical to dagger.fit", same_state(A, B))
check("mode OFF: epoch losses identical to dagger.fit", h1 == h2)

# ---- 3. P1
P = fresh()
logf = HERE.parent.parent / ".scratch" / "prev_command_selftest_mask.jsonl"
logf.parent.mkdir(parents=True, exist_ok=True)
logf.unlink(missing_ok=True)
FM.make_fit("P1", None, logf)(P, X, Y, 3, 1e-3, batch=256, seed=5)
W0 = P[0].weight.detach().numpy()
check("P1: first-layer weights of inputs 7 and 8 exactly 0 after the fit", np.all(W0[:, 7:9] == 0.0))
check("P1: other first-layer weights moved", np.any(W0[:, [i for i in range(33) if i not in (7, 8)]] != base[0].weight.detach().numpy()[:, [i for i in range(33) if i not in (7, 8)]]))
x = X[:50].copy()
x2 = x.copy()
x2[:, 7:9] = rng.uniform(-1, 1, size=(50, 2))
with torch.no_grad():
    check("P1: output unchanged when the two inputs change (bit-identical)", torch.equal(P(torch.as_tensor(x)), P(torch.as_tensor(x2))))
arr = [(m.weight.detach().numpy().astype(np.float64), m.bias.detach().numpy().astype(np.float64)) for m in P if isinstance(m, torch.nn.Linear)]
net = OL.NumpyMLP.from_arrays(arr)
check("P1: numpy network (as used in rollouts and evaluations) ignores the two inputs", all(np.array_equal(net(x[i]), net(x2[i])) for i in range(50)))
R = fresh()
with torch.no_grad():
    R[0].weight[:, 7:9] = 0.0
Xm = X.copy()
Xm[:, 7:9] = 0.0
DG.fit(R, Xm, Y, 3, 1e-3, batch=256, seed=5)
check("P1: equals an independent implementation (zero weights, zero data columns, original fit)", same_state(P, R))
rec = [__import__("json").loads(l) for l in logf.read_text().splitlines()]
check("P1: the log records the zero weights", len(rec) == 1 and rec[0]["removed_inputs_first_layer_weights_all_zero"])


# ---- 3b. P3 (only input 7 removed)
P3 = fresh()
logf.unlink(missing_ok=True)
FM.make_fit("P3", None, logf)(P3, X, Y, 3, 1e-3, batch=256, seed=5)
W3 = P3[0].weight.detach().numpy()
check("P3: first-layer weights of input 7 exactly 0, of input 8 not all 0", np.all(W3[:, 7] == 0.0) and np.any(W3[:, 8] != 0.0))
x3 = X[:50].copy()
x4 = x3.copy()
x4[:, 7] = rng.uniform(-1, 1, size=50)
with torch.no_grad():
    check("P3: output unchanged when input 7 changes (bit-identical)", torch.equal(P3(torch.as_tensor(x3)), P3(torch.as_tensor(x4))))
    x5 = x3.copy()
    x5[:, 8] = rng.uniform(-1, 1, size=50)
    check("P3: output does change when input 8 changes", not torch.equal(P3(torch.as_tensor(x3)), P3(torch.as_tensor(x5))))
R3 = fresh()
with torch.no_grad():
    R3[0].weight[:, 7] = 0.0
Xm3 = X.copy()
Xm3[:, 7] = 0.0
DG.fit(R3, Xm3, Y, 3, 1e-3, batch=256, seed=5)
check("P3: equals an independent implementation (zero weight, zero data column, original fit)", same_state(P3, R3))
rec = [__import__("json").loads(l) for l in logf.read_text().splitlines()]
check("P3: the log records the zero weights and the live input 8", len(rec) == 1 and rec[0]["removed_inputs_first_layer_weights_all_zero"] and rec[0]["input_8_first_layer_weights_not_all_zero"])
logf.unlink(missing_ok=True)


# ---- 4. P2
class Rec(torch.nn.Sequential):
    seen = []

    def forward(self, xx):
        Rec.seen.append(xx.detach().clone())
        return super().forward(xx)


def rec_net():
    r = Rec(*[copy.deepcopy(m) for m in base])
    Rec.seen = []
    return r


r1 = rec_net()
logf.unlink(missing_ok=True)
FM.make_fit("P2", 0.5, logf)(r1, X, Y, 2, 1e-3, batch=256, seed=5)
S = torch.cat(Rec.seen)
zeros = (S[:, 7:9] == 0.0)
check("P2: both inputs masked together (never only one of them)", torch.equal(zeros[:, 0], zeros[:, 1]))
check("P2: masked share close to 0.5", abs(float(zeros[:, 0].float().mean()) - 0.5) < 0.03)
check("P2: unmasked rows keep their values (all values of inputs 7 and 8 that are not 0 lie in the data's range)", float(S[~zeros[:, 0], 7:9].min()) >= 0.2 and float(S[~zeros[:, 0], 7:9].max()) <= 1.0)
r2 = rec_net()
FM.make_fit("P2", 0.5, None)(r2, X, Y, 2, 1e-3, batch=256, seed=5)
check("P2: the same call gives the same result twice", same_state(r1, r2))
rec = [__import__("json").loads(l) for l in logf.read_text().splitlines()]
check("P2: the log records the masked share", len(rec) == 1 and abs(rec[0]["masked_fraction"] - 0.5) < 0.03)
r3 = rec_net()
Rec.seen = []
FM.make_fit("P2", 0.5, None)(r3, X, Y, 1, 1e-3, batch=256, seed=5)
g = torch.Generator().manual_seed(5)
perm = torch.randperm(len(X), generator=g)
idx0 = perm[:256]
first = Rec.seen[0]
mask_rows = (first[:, 7] == 0.0)
check("P2: the first batch holds the rows of the original order, with the other 31 inputs unchanged",
      torch.equal(first[:, [i for i in range(33) if i not in (7, 8)]], torch.as_tensor(X)[idx0][:, [i for i in range(33) if i not in (7, 8)]])
      and torch.equal(first[~mask_rows, 7:9], torch.as_tensor(X)[idx0][~mask_rows, 7:9]))
print("ALL PASSED" if ok else "SOME TESTS FAILED")
logf.unlink(missing_ok=True)
sys.exit(0 if ok else 1)
