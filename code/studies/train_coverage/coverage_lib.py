"""Shared definitions of studies/train_coverage/PLAN.md: the bins, the stages and the paths of the stored runs.

The bin rule is written once, here, and used by the replay (`replay.py`, in the rollout workers) and by the tests in `summarize.py --selftest`:
a track of length L is cut into floor(L / 10 m) bins of 10 m; the last bin takes the remainder (up to 10 m, so it is shorter than 20 m).
A sample at unwrapped centre-line position s_unw falls in bin min(floor((s_unw mod L) / 10), n_bins - 1).
"""
import numpy as np

BIN_M = 10.0
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]                 # the nine saved networks: after behaviour cloning and after each round
STAGES = ["bc0", "bc1"] + [f"dagger{k}" for k in range(1, 9)]       # the ten collect() calls of a run: two behaviour-cloning noise levels, then 8 rounds
SEEDS = (0, 1, 2)
# the three training runs of the paper (the stored runs whose train_log.jsonl is the reference) and the runs that saved a network after every round
ORIGINAL_RUN = {0: "studies/rg2_eval/run/v_w8", 1: "studies/rg2_eval/run/v_w8_s1", 2: "studies/rg2_eval/run/v_w8_s2"}
CKPT_RUN = {s: f"studies/consistent_rate/run/armA_s{s}" for s in SEEDS}
CHOSEN = {0: "dagger5", 1: "dagger8", 2: "dagger2"}                 # the version saved as policy_alone.npz in each run (Table G7 of the appendix)
N_AUX = 234
GAP_M_PER_EPISODE = 10.0      # a policy step is 5 control steps of 20 ms at most 85 m/s: at most 8.5 m; the metres of the last policy step of an episode are not between two samples


def n_bins(length_m):
    return max(1, int(length_m // BIN_M))


def bin_index(s_unw, length_m):
    s = np.mod(np.asarray(s_unw, dtype=np.float64), float(length_m))
    return np.minimum((s // BIN_M).astype(np.int64), n_bins(length_m) - 1)


def bin_counts(s_unw, length_m):
    """Number of samples in each 10 m bin of the centre line (int64 array of length n_bins)."""
    return np.bincount(bin_index(s_unw, length_m), minlength=n_bins(length_m)).astype(np.int64)


def base_name(name):
    return name[:-2] if name.endswith("@m") else name
