"""Data-interface guards (review item 3): no silent flat fallback, elevation.npz length / finiteness validated at load."""
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pytest

import ruler_v3.params as p3
import ruler_v3.sim as s3
import ruler_v3.track as t3

ROOT = Path(__file__).resolve().parents[2]


def _copy_track(tmp, name="silverstone"):
    d = Path(tmp) / name
    shutil.copytree(ROOT / "data_v3" / "tracks" / name, d)
    return d


def test_V3_sim_raises_without_elevation_when_not_flat():
    tr = t3.load_track("silverstone")
    tr.elev = None
    # S0 addendum 3: no elevation => flat by the explicit tier rule (recorded in result()['road']), not a silent fallback
    sim = s3.Simulator(tr, p3.load_params({"flat": False}))
    assert sim.p["flat"] is True and sim.result()["road"]["flat_reason"] == "tier_flat" and sim.result()["road"]["flat_requested"] is False
    with pytest.raises(ValueError, match="no elevation"):
        s3.Simulator(tr, p3.load_params({"flat": True, "force_3d": True}))
    s3.Simulator(tr, p3.load_params({"flat": True}))                      # flat without elevation is legitimate


def test_V3_load_track_rejects_wrong_length_and_non_finite():
    with tempfile.TemporaryDirectory() as tmp:
        d = _copy_track(tmp)
        e = dict(np.load(d / "elevation.npz"))
        short = dict(e)
        short["mu"] = e["mu"][:-1]
        np.savez(d / "elevation.npz", **short)
        with pytest.raises(ValueError, match="shape"):
            t3.load_track("silverstone", Path(tmp))
        bad = dict(e)
        bad["kappa_v"] = e["kappa_v"].copy()
        bad["kappa_v"][100] = np.nan
        np.savez(d / "elevation.npz", **bad)
        with pytest.raises(ValueError, match="non-finite"):
            t3.load_track("silverstone", Path(tmp))
        inf = dict(e)
        inf["phi"] = e["phi"].copy()
        inf["phi"][5] = np.inf
        np.savez(d / "elevation.npz", **inf)
        with pytest.raises(ValueError, match="non-finite"):
            t3.load_track("silverstone", Path(tmp))
        missing = {k: v for k, v in e.items() if k != "phi"}
        np.savez(d / "elevation.npz", **missing)
        with pytest.raises(ValueError, match="missing"):
            t3.load_track("silverstone", Path(tmp))
        np.savez(d / "elevation.npz", **e)
        t3.load_track("silverstone", Path(tmp))                           # the unmodified file loads


def test_V3_elev_variant_common_uses_only_mu_common():
    """D3 auxiliary report: elev_variant=common => the road table is built from mu_common only (no banking, no kappa_v)."""
    tr = t3.load_track("silverstone")
    own = s3.Simulator._build_E(tr, p3.load_params({"flat": False}))
    com = s3.Simulator._build_E(tr, p3.load_params({"flat": False, "elev_variant": "common"}))
    mu_c = tr.elev["mu_common"]
    assert np.array_equal(com[0], np.sin(mu_c)) and np.array_equal(com[1], np.cos(mu_c))
    assert not com[2].any() and np.array_equal(com[3], np.ones(tr.N))                 # phi = 0
    assert np.array_equal(com[4], np.zeros(tr.N) + tr.kappa * (np.cos(mu_c) ** 2) * 0.0)    # kappa_n = kg sin(0) + 0 = 0
    assert not np.array_equal(own[2], com[2])                                         # silverstone has real banking
    with pytest.raises(ValueError):
        p3.load_params({"elev_variant": "other"})


def test_V3_result_road_audit_fields():
    def road(name, over):
        tr = t3.load_track(name)
        sim = s3.Simulator(tr, p3.load_params(over))
        return sim.result()["road"]
    r = road("silverstone", {"flat": False})
    assert r["source_tier"] == "A" and r["elevation_used"] is True and r["kv_known"] is True and r["bank_known"] is True and r["elev_variant"] == "own"
    assert road("silverstone", {"flat": True})["elevation_used"] is False
    z = road("sochi", {"flat": False})
    assert z["source_tier"] == "C" and z["elevation_used"] is False
    assert road("silverstone", {"flat": False, "elev_variant": "common"})["elev_variant"] == "common"
