"""P6: the v3 reference controller gives a VALID two-lap run on all 25 tracks in the default (3D, dyn_body on) ruler; its lap2 lies in the
sealed plausible range [0.85, 1.6] x T_QSS,v3 (T-11, user-confirmed 2026-10-20); the time limit leaves room.  Test-group tracks: only booleans
are asserted and shown (no lap time / ratio appears in any message)."""
import json
from pathlib import Path

import numpy as np
import pytest

import ruler_v3.params as p3
import ruler_v3.sim as s3
import ruler_v3.track as t3
from ruler_v3 import qss3d
from ruler_v3.controllers.reference import ReferenceController

ROOT = Path(__file__).resolve().parents[2]
PIN = json.load(open(Path(__file__).resolve().parent / "pinned_tracks3.json"))
T11 = json.load(open(ROOT / "docs" / "v3_thresholds.json"))["T-11"]["range_x_Tqss_v3"]
TEST = {"suzuka", "monza", "spa", "budapest"}
TRACKS = sorted(PIN)


def test_V3_P6_pinned_qss_matches_live():
    p = p3.load_params()
    for n in TRACKS:
        tr = t3.load_track(n)
        e = tr.elev
        z = np.zeros(tr.N)
        a = qss3d.lap_time(p, tr.s, tr.kappa, z, z, z)
        b = qss3d.lap_time(p, tr.s, tr.kappa, np.arctan(np.tan(e["mu"])), e["phi"], e["kappa_v"])
        ok = (a == PIN[n]["T_qss_flat"]) and (b == PIN[n]["T_qss_3d"]) and (float(tr.length) == PIN[n]["length"]) and (float(t3.time_limit_s(tr)) == PIN[n]["T_lim"])
        assert ok, f"pinned QSS / length / T_lim differ for {'a test-group track' if n in TEST else n}"


@pytest.mark.parametrize("name", TRACKS)
def test_V3_P6_reference_valid_lap_in_range(name):
    tr = t3.load_track(name)
    r = s3.run_policy(ReferenceController(name).act, tr, p3.load_params())          # default parameters: 3D, dyn_body on
    valid = bool(r["valid"])
    ratio = r["lap2"] / PIN[name]["T_qss_3d"] if valid else float("nan")
    in_range = bool(T11[0] <= ratio <= T11[1])
    margin_ok = valid and (r["t_end"] <= 0.9 * PIN[name]["T_lim"])
    if name in TEST:
        assert valid, "test-group reference run invalid (details hidden)"
        assert in_range, "test-group reference lap outside the sealed range (value hidden)"
        assert margin_ok, "test-group reference run uses > 90% of the time limit (value hidden)"
    else:
        assert valid, (name, r["reason"])
        assert in_range, (name, ratio)
        assert margin_ok, (name, r["t_end"], PIN[name]["T_lim"])
    assert r["airborne_steps"] >= 0
