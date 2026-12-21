import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import make_guess as MG


def test_best_match_recovers_shift_and_mirror():
    rng = np.random.default_rng(1)
    base = {f"t{i}": np.convolve(rng.normal(size=512), np.ones(9) / 9, mode="same") for i in range(5)}
    tgt = np.roll(base["t3"], 37)                    # tgt[i] = base[i-37]  => cc argmax k = 37
    name, k, mir, sc = C.best_match(tgt, base)
    assert (name, k, mir) == ("t3", 37, False) and sc > 0.99
    name, k, mir, sc = C.best_match(-np.roll(base["t2"], 100), base)
    assert (name, mir) == ("t2", True) and sc > 0.99 and k == 100


def test_mirror_targets_involution():
    Y = np.random.default_rng(0).normal(size=(10, 11))
    assert np.allclose(C.mirror_targets(C.mirror_targets(Y)), Y)
    assert np.allclose(C.mirror_targets(Y)[:, 2], Y[:, 2])          # vx unchanged
    assert np.allclose(C.mirror_targets(Y)[:, 0], -Y[:, 0])         # n flips


def test_targets_roundtrip():
    X = np.random.default_rng(0).normal(size=(7, 5)); U = np.random.default_rng(1).normal(size=(2, 5)); AL = np.random.default_rng(2).normal(size=(2, 5))
    X2, U2, AL2 = C.untargets(C.targets(X, U, AL))
    assert np.allclose(X, X2) and np.allclose(U, U2) and np.allclose(AL, AL2)


def test_pick_val_stratified_and_deterministic():
    names = [f"t{i}" for i in range(120)]
    L = np.arange(120.0)
    v = MG.pick_val(names, L, 30, 0)
    assert len(set(v)) == 30 and v == MG.pick_val(names, L, 30, 0)
    idx = sorted(int(x[1:]) for x in v)
    assert all(i // 4 == g for g, i in enumerate(idx))               # one per group of 4 consecutive lengths


def test_nn_guess_self_and_mirror():
    t = C.usable()[0]
    g = C.Geo(t); sol = C.load_solution(t)
    gg = C.nn_guess(g, sol, 0, False)
    assert gg["X"].shape == sol["X"].shape
    assert np.abs(gg["X"][2] - sol["X"][2]).max() < 1e-6
    wl, wr = g.bounds(sol["s"])
    inside = (sol["X"][0] < 0.9 * wl) & (sol["X"][0] > -0.9 * wr)
    assert np.abs(gg["X"][0] - sol["X"][0])[inside].max() < 1e-6     # untouched where the solution is inside 0.9 * corridor
    gm = C.nn_guess(g, sol, 0, True)
    assert np.allclose(gm["X"][2], sol["X"][2])
    assert np.abs(gm["U"][0] + sol["U"][0]).max() < 1e-6


def test_forbidden_names_refused():
    import pytest
    for n in ("suzuka", "monza", "spa", "budapest"):
        with pytest.raises(SystemExit):
            C.check_name(n)
