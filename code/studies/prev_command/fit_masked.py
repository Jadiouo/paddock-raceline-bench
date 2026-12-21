"""The supervised fit of `methods/G/dagger.py: fit`, copied with one addition: the two inputs "previous steering command" and "previous
throttle/brake command" (inputs 7 and 8 of the 33-value observation, `methods/G/obs_lib.py: build_obs`) can be replaced by 0 in the training batches.

    mode "OFF"  nothing is masked.  The function does the same operations in the same order as the original; the validity check of
                PLAN.md compares the weights it produces with those of the stored arm C runs.
    mode "P1"   both inputs are 0 in every batch ("previous commands removed").  The first-layer weights of the two inputs are set to 0
                before the first fit and receive no gradient (their input is 0), so they stay exactly 0: the network does not use the two
                inputs at any later time, in the DAgger rollouts, in the evaluations and in the saved files, whatever values it is given.
                After every fit the function checks that the weights are still exactly 0 and stops the run if not.
    mode "P3"   as P1, but only input 7 (the previous steering command) is removed; input 8 is given as usual ("previous steering command removed").
    mode "P2"   in every batch, each sample has both inputs replaced by 0 with probability p ("previous commands masked at random in
                training"), drawn from a separate generator, so that the order of the batches is the one of the original.  Nothing is masked
                in the rollouts or the evaluations.

Only the paths used by the V-w8 recipe are supported (no mirror augmentation, no per-sample weights); anything else raises an error.
The number of masked samples is appended to `log_path` after every fit.
"""
import json
from pathlib import Path

import numpy as np
import torch

PREV_COLS = (7, 8)                 # delta_prev / delta_max, Fx_prev / 20000 in obs_lib.build_obs
REMOVED = {"P1": (7, 9), "P3": (7, 8)}      # input slices that are set to 0 for good (start, stop)
MASK_SEED_BASE = 10_000_019        # seed of the masking generator = this + the seed of the fit


def make_fit(mode, p=None, log_path=None):
    if mode not in ("OFF", "P1", "P2", "P3"):
        raise ValueError(mode)
    if (mode == "P2") != (p is not None):
        raise ValueError("a masking probability is required for P2 and not allowed otherwise")
    if p is not None and not (0.0 < p < 1.0):
        raise ValueError("masking probability must be in (0, 1)")
    c0, c1 = REMOVED.get(mode, (7, 9))          # P1: inputs 7 and 8; P3: input 7; P2 masks both; OFF none
    pc0, pc1 = 7, 9

    def fit(actor, X, Y, epochs, lr=1e-3, batch=2048, device="cpu", seed=0, wd=0.0, mirror=False, weights=None):
        if mirror or weights is not None:
            raise RuntimeError("fit_masked supports neither mirror augmentation nor per-sample weights")
        g = torch.Generator().manual_seed(seed)
        gm = torch.Generator().manual_seed(MASK_SEED_BASE + seed) if mode == "P2" else None
        first = [m for m in actor if isinstance(m, torch.nn.Linear)][0]
        if mode in ("P1", "P3"):
            with torch.no_grad():
                first.weight[:, c0:c1] = 0.0
        Xt = torch.as_tensor(X, device=device)
        Yt = torch.as_tensor(Y, device=device)
        opt = torch.optim.Adam(actor.parameters(), lr=lr, weight_decay=wd)
        n = Xt.shape[0]
        hist = []
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs))
        n_masked = 0
        for ep in range(epochs):
            perm = torch.randperm(n, generator=g).to(device)
            tot = 0.0
            for i in range(0, n, batch):
                idx = perm[i:i + batch]
                xb = Xt[idx]                                    # a copy: Xt itself is never changed
                if mode in ("P1", "P3"):
                    xb[:, c0:c1] = 0.0
                elif mode == "P2":
                    m = torch.rand(len(idx), generator=gm) < p
                    n_masked += int(m.sum())
                    xb[:, pc0:pc1].masked_fill_(m.to(device).unsqueeze(1), 0.0)
                loss = torch.nn.functional.mse_loss(actor(xb), Yt[idx])
                if not torch.isfinite(loss):
                    raise FloatingPointError("non-finite BC loss")
                opt.zero_grad(set_to_none=True)
                loss.backward()
                opt.step()
                tot += loss.item() * len(idx)
            sched.step()
            hist.append(tot / n)
        rec = {"mode": mode, "p": p, "fit_seed": seed, "samples": int(n), "epochs": int(epochs)}
        if mode == "P2":
            rec.update(samples_seen=int(n) * int(epochs), samples_masked=n_masked, masked_fraction=n_masked / max(1, int(n) * int(epochs)))
        if mode in ("P1", "P3"):
            w = first.weight[:, c0:c1].detach().cpu().numpy()
            rec["removed_inputs_first_layer_weights_all_zero"] = bool(np.all(w == 0.0))
            if mode == "P3":
                rec["input_8_first_layer_weights_not_all_zero"] = bool(np.any(first.weight[:, 8].detach().cpu().numpy() != 0.0))
        if log_path is not None:
            with open(log_path, "a") as f:
                f.write(json.dumps(rec) + "\n")
        if mode in ("P1", "P3") and not rec["removed_inputs_first_layer_weights_all_zero"]:
            raise RuntimeError(mode + ": the first-layer weights of the removed inputs are not 0 after the fit")
        return hist

    return fit
