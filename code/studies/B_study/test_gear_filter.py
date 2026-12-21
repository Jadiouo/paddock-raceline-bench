"""R-B3: unit tests of the policy's gear state machine against the ruler's own legality check (ruler_v2.inputs.check,
SDD_v2 T.1.8 gear rows).  One case per reject code plus a randomised sweep.  Run:
    CUDA_VISIBLE_DEVICES= .venv/bin/python -B studies/B_study/test_gear_filter.py     (or pytest)
No test is skipped, no tolerance relaxed.  專精研究，不排名."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np  # noqa: E402

from ruler_v2 import inputs, params as prm  # noqa: E402
from studies.B_study.policy import Policy, load_params  # noqa: E402

P = prm.params_array(prm.load_params())
PR = load_params()


def obs(t, v, k, kt=None, tau=0):
    return {"t": t, "vx": v, "gear": k, "gear_target": k if kt is None else kt, "shift_left_ms": tau}


def legal(o, g):
    aux = (0.0, 0.0, o["gear"], o["gear_target"], o["shift_left_ms"])
    return inputs.check((0.0, 0.0, g), (0.0, 0.0), aux, P, vx=o["vx"])


def pol():
    return Policy("sakhir")


def test_in_shift_repeats_target():
    p = pol()
    o = obs(5.0, 40.0, 3, kt=4, tau=30)
    g = p.gear(o, 3.0)
    assert g == 4 and legal(o, g) is None
    # the violating alternative is indeed rejected by the ruler
    assert legal(o, 3) == "input_gear_in_shift"


def test_never_skips_a_gear():
    p = pol()
    # at 70 m/s in gear 1 the envelope wants a high gear: must still move one gear at a time
    o = obs(5.0, 70.0, 1)
    g = p.gear(o, 2.0)
    assert abs(g - 1) <= 1 and legal(o, g) is None
    assert legal(o, 3) == "input_gear_skip"


def test_no_downshift_into_overrev():
    p = pol()
    k = 4
    # speed at which gear 3 would exceed omega_max: the policy must stay in gear 4 even if the table wants lower
    v = PR["omega_max"] * PR["R_w"] / (PR["gears"][k - 2] * PR["i_f"]) * 1.001
    o = obs(5.0, v, k)
    g = p.gear(o, -5.0)
    assert g >= k and legal(o, g) is None
    assert legal(o, k - 1) == "input_gear_overrev"


def test_gear_range():
    p = pol()
    o = obs(5.0, 90.0, 6)
    g = p.gear(o, 5.0)
    assert g == 6 and legal(o, g) is None
    o = obs(5.0, 3.0, 1)
    g = p.gear(o, -5.0)
    assert g == 1 and legal(o, g) is None
    assert legal(o, 7) == "input_gear_range" and legal(o, 0) == "input_gear_range"


def test_randomised_sweep_is_always_legal():
    p = pol()
    rng = np.random.default_rng(12345)
    n_bad = 0
    for i in range(30000):
        k = int(rng.integers(1, 7))
        v = float(rng.uniform(5.0, 85.0))
        tau = int(rng.integers(0, 3)) * int(rng.integers(0, 50))
        kt = k if tau == 0 else int(np.clip(k + rng.integers(-1, 2), 1, 6))
        o = obs(float(rng.uniform(0, 300)), v, k, kt, tau)
        p.t_last_shift = float(o["t"] - rng.uniform(0, 1.0))
        g = p.gear(o, float(rng.uniform(-12, 8)))
        if legal(o, g) is not None:
            n_bad += 1
    assert n_bad == 0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
