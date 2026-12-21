"""V2-M6 (reference controller valid on every track, perturbed on the test group) and V2-M7 (time limit rule and its
enforcement).  Official scoring through `ruler_v2.score.score_policy` (subprocess protocol), results written to a
pytest tmp directory; the integrity check of the scorer runs on a stable temporary copy of the hashed scope
(`integrity_root` test hook) so that concurrent edits of the working tree cannot make a run `ruler_modified`."""
import shutil
from pathlib import Path

import pytest

from ruler_v2 import score as sc
from ruler_v2 import track as trk
from ruler_v2.tests import pinned_tracks, tolerances

ROOT = Path(__file__).resolve().parents[2]
NAMES = list(pinned_tracks.NAMES)
PIN = pinned_tracks.BY_NAME
TEST_GROUP = ["suzuka", "monza", "budapest", "spa"]
SLOW = ROOT / "ruler_v2" / "tests" / "controllers" / "slow_policy.py"
_CACHE = {}


@pytest.fixture(scope="module")
def scoring_env(tmp_path_factory):
    base = tmp_path_factory.mktemp("m_score")
    stable = base / "tree"
    for d in ("ruler_v2", "params_v2", "data_v2", "harness_v2"):
        shutil.copytree(ROOT / d, stable / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return {"results": base / "results", "root": stable}


def _score(env, name, k, policy=None, method="reference"):
    key = (name, k, str(policy), method)
    if key not in _CACHE:
        _CACHE[key] = sc.score_policy(policy or sc.REFERENCE_POLICY, name, method, k=k, results_dir=env["results"],
                                      integrity_root=env["root"], workers=1)
    return _CACHE[key]


# ---------------------------------------------------------------------------------------------------------- V2-M6
@pytest.mark.parametrize("name", NAMES)
def test_V2_M6_reference_valid_on_every_track(name, scoring_env):
    out = _score(scoring_env, name, 0)
    std = out["record"]["standard"]
    ratio = std["lap2"] / (std["track_length"] / PIN[name]["vbar"]) if std["valid"] else float("nan")
    print(f"M6 {out['line']} | ratio={ratio:.4f}")
    assert std["valid"] is True
    assert out["record"]["integrity"]["tampered"] is False
    assert tolerances.THR_LAP_LO <= ratio <= tolerances.THR_LAP_HI
    assert std["min_margin"] > tolerances.THR_MARGIN


@pytest.mark.parametrize("name", TEST_GROUP)
def test_V2_M6_reference_perturbed_on_test_group(name, scoring_env):
    out = _score(scoring_env, name, 2)
    rec = out["record"]
    print(f"M6 {out['line']}")
    assert rec["standard"]["valid"] is True
    assert rec["disturbance"]["K"] == 2
    assert rec["disturbance"]["ok"] == 2
    assert [r["valid"] for r in rec["disturbance"]["runs"]] == [True, True]


# ---------------------------------------------------------------------------------------------------------- V2-M7
def test_V2_M7_time_limit_formula_for_all_tracks(loops):
    loops(len(NAMES))
    for name in NAMES:
        t = trk.load_track(name)
        assert trk.time_limit_s(t) == max(tolerances.THR_TLIM_MIN, t.length / 10)
        assert trk.time_limit_s(t) == pytest.approx(max(tolerances.THR_TLIM_MIN, PIN[name]["L"] / 10), abs=tolerances.TOL_M_L)


def test_V2_M7_slow_controller_hits_the_time_limit(scoring_env, loops):
    loops(2)
    for name in ("suzuka", "spa"):
        out = _score(scoring_env, name, 0, policy=SLOW, method="slowref")
        std = out["record"]["standard"]
        t_lim = max(tolerances.THR_TLIM_MIN, std["track_length"] / 10)
        print(f"M7 {name}: reason={std['reason']} t_violation={std['t_violation']} T_lim={t_lim}")
        assert std["valid"] is False
        assert std["reason"] == "time_limit"
        assert t_lim < std["t_violation"] < t_lim + tolerances.THR_TLIM_WIN        # (T_lim, T_lim + THR-TLIM-WIN)


def test_V2_M7_reference_survives_formerly_overlong_tracks(scoring_env, loops):
    loops(3)
    for name in ("sochi", "spa", "yasmarina"):
        std = _score(scoring_env, name, 0)["record"]["standard"]
        assert std["valid"] is True
        assert std["t_end"] > tolerances.THR_TLIM_MIN        # the v1 limit (400 s) would have rejected this lap
