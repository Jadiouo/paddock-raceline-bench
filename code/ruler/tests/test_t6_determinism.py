"""T6 (SDD §4.8): determinism."""
import json

from ruler import score, params as prm, track as trk, loop
from ruler.tests.helpers import REFERENCE

SEEDS = [11, 222, 3333, 44444]


def test_T6_standard_json_bitwise_identical(tmp_path):
    outs = []
    for i in range(2):
        out = score.score_policy(REFERENCE, "suzuka", "reference", k=0, results_dir=tmp_path / f"r{i}")
        outs.append(out["paths"]["standard"].read_bytes())
    assert outs[0] == outs[1]
    assert len(outs[0]) > 100_000                       # includes the 1 m resampled lap-2 data
    doc = json.loads(outs[0])
    assert doc["standard"]["valid"] is True
    rs = doc["standard"]["resampled"]
    for k in ("s", "v", "n", "a_x", "a_y", "use_f", "use_r", "X", "Y"):
        assert len(rs[k]) == len(rs["s"])


def test_T6_same_seeds_same_disturbed_results(tmp_path):
    a = score.score_policy(REFERENCE, "suzuka", "reference", k=len(SEEDS), results_dir=tmp_path / "a", seeds=SEEDS)
    b = score.score_policy(REFERENCE, "suzuka", "reference", k=len(SEEDS), results_dir=tmp_path / "b", seeds=SEEDS)
    ra, rb = a["record"]["disturbance"]["runs"], b["record"]["disturbance"]["runs"]
    assert json.dumps(ra, sort_keys=True) == json.dumps(rb, sort_keys=True)
    assert a["paths"]["standard"].read_bytes() == b["paths"]["standard"].read_bytes()
    # and different seeds give different disturbances / lap times
    c = score.score_policy(REFERENCE, "suzuka", "reference", k=2, results_dir=tmp_path / "c", seeds=[5, 6])
    assert c["record"]["disturbance"]["runs"][0]["lap2"] != ra[0]["lap2"]


def test_T6_seeds_fresh_and_results_append_only(tmp_path):
    a = score.score_policy(REFERENCE, "monza", "reference", k=2, results_dir=tmp_path)
    b = score.score_policy(REFERENCE, "monza", "reference", k=2, results_dir=tmp_path)
    sa = [r["seed"] for r in a["record"]["disturbance"]["runs"]]
    sb = [r["seed"] for r in b["record"]["disturbance"]["runs"]]
    assert not set(sa) & set(sb)                         # drawn with `secrets` per scoring
    assert a["paths"]["json"].exists() and b["paths"]["json"].exists()
    assert a["paths"]["json"] != b["paths"]["json"]      # a second scoring never overwrites
    assert a["paths"]["json"].read_text()                # still readable / unchanged
    assert a["standard_doc"] == b["standard_doc"]
