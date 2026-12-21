"""T7 (SDD §4.8): reference controller is valid on Suzuka and Monza."""
import re

import pytest

from ruler import score
from ruler.tests.helpers import REFERENCE

LAP_RANGE = (90.0, 260.0)     # real GT3 ~ 120 s (Suzuka) / 105 s (Monza); reference is conservative


@pytest.mark.parametrize("track", ["suzuka", "monza"])
def test_T7_reference_valid(track, tmp_path):
    out = score.score_policy(REFERENCE, track, "reference", k=2, results_dir=tmp_path)
    std = out["record"]["standard"]
    print(out["line"])
    assert std["valid"] is True, std["reason"]
    assert LAP_RANGE[0] < std["lap2"] < LAP_RANGE[1]
    assert std["min_margin"] > 0.5
    d = out["record"]["disturbance"]
    assert d["success"] == d["k"] == 2
    assert re.fullmatch(
        r"RULER sha256=([0-9a-f]{12}|UNFROZEN) \| track=%s \| method=reference \| valid=True \| lap2=\d+\.\d{3} s \| "
        r"disturb 2/2 mean=\d+\.\d{2} worst=\d+\.\d{2} \| min_margin=-?\d+\.\d{2} m" % track, out["line"])
