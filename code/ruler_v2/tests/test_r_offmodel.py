"""V2-R7: the off-model (robustness) perturbation suite is defined as in SDD_v2 T.7.3 and really goes beyond the in-model
ranges.  Fork D (platform tests).  Read-only: yaml files, pure sampling functions, in-process Simulator construction."""
import numpy as np
import pytest
import yaml

from ruler_v2.tests import tolerances

# T.7.3 table, written out independently of params_v2/offmodel.yaml: scenario -> (draw order) [(disturb keys, lo, hi)]
EXPECTED = {
    "O1_mu_front": [(("mu0_f_scale",), 0.90, 1.10)],
    "O2_mu_rear": [(("mu0_r_scale",), 0.90, 1.10)],
    "O3_mu_split": [(("mu0_f_scale",), 0.94, 1.06), (("mu0_r_scale",), 0.94, 1.06)],
    "O4_mu_common_wide": [(("mu0_f_scale", "mu0_r_scale"), 0.90, 1.10)],          # ONE factor on both axles
    "O5_aero_wide": [(("CdA_scale",), 0.90, 1.10), (("ClA_scale",), 0.90, 1.10)],
    "O6_aero_balance": [(("b_aero_add",), -0.05, 0.05)],
    "O7_roll_dist": [(("roll_dist_f_add",), -0.08, 0.08)],
}
IN_MODEL = (0.97, 1.03)
SEEDS = range(400)


def _oracle(seed, scenario, dcfg):
    """T.7.3 / V2-R7(d): rng = default_rng(seed); one uniform per factor in table order; then n_start, v0 magnitude and sign."""
    rng = np.random.default_rng(seed)
    drawn = [float(rng.uniform(lo, hi)) for _, lo, hi in EXPECTED[scenario]]
    n_start = float(rng.uniform(dcfg["n_start"]["low"], dcfg["n_start"]["high"]))
    v = dcfg["v0_delta"]
    mag = float(rng.uniform(v["magnitude_low"], v["magnitude_high"]))
    sign = 1.0 if int(rng.integers(0, 2)) == 1 else -1.0
    disturb = {"mu0_f_scale": 1.0, "mu0_r_scale": 1.0}
    for (keys, _, _), val in zip(EXPECTED[scenario], drawn):
        for k in keys:
            disturb[k] = val
    disturb["n_start"] = n_start
    disturb["v0_delta"] = sign * mag
    return drawn, disturb


def test_V2_R7_offmodel_suite_definition_and_sampling(suzuka, p, repo_root, loops):
    from ruler_v2 import disturb as dst
    from ruler_v2 import params as prm
    from ruler_v2 import sim as simmod
    ocfg = yaml.safe_load((repo_root / "params_v2" / "offmodel.yaml").read_text())
    dcfg = yaml.safe_load((repo_root / "params_v2" / "disturbance.yaml").read_text())
    # (a) seven scenarios, in table order, keys and ranges identical to T.7.3
    names = list(ocfg["scenarios"].keys())
    assert names == list(EXPECTED.keys())
    assert dst.scenario_names() == names
    assert ocfg["runs_per_scenario"] == tolerances.THR_KOFF
    for name in names:
        sc = ocfg["scenarios"][name]
        facs = list(sc["factors"].items())
        assert len(facs) == len(EXPECTED[name]), name
        for (fname, rg), (keys, lo, hi) in zip(facs, EXPECTED[name]):
            assert rg["low"] == lo and rg["high"] == hi, (name, fname)
        tied = sc.get("tied", {})
        assert (name == "O4_mu_common_wide") == bool(tied), name
    # (b) the scaling scenarios really go beyond the in-model range; the additive ones do not exist in-model
    in_model_keys = set(dcfg.keys())
    assert "b_aero_add" not in in_model_keys and "roll_dist_f_add" not in in_model_keys
    d_in = dst.sample_disturbance(3, dcfg)
    assert set(d_in) == {"mu0_scale", "CdA_scale", "ClA_scale", "n_start", "v0_delta"}
    for name, rows in EXPECTED.items():
        for keys, lo, hi in rows:
            if keys[0].endswith("_scale"):
                assert lo < IN_MODEL[0] or hi > IN_MODEL[1], (name, keys)
    assert (0.94, 1.06) != IN_MODEL and EXPECTED["O3_mu_split"][0][1] < IN_MODEL[0]
    # (c) 400 samples per scenario: in range, coverage, determinism, seeds differ
    loops(len(names))
    samples = {}
    for name in names:
        fs, ds = [], []
        for seed in SEEDS:
            factors, disturb = dst.sample_offmodel(seed, name, ocfg, dcfg)
            fs.append(list(factors.values()))
            ds.append(disturb)
        F = np.array(fs)
        assert F.shape[1] == len(EXPECTED[name])
        for j, (keys, lo, hi) in enumerate(EXPECTED[name]):
            col = F[:, j]
            assert col.min() >= lo and col.max() <= hi, (name, keys)
            assert (col.max() - col.min()) / (hi - lo) >= tolerances.TOL_R_COV, (name, keys)
        again = dst.sample_offmodel(7, name, ocfg, dcfg)
        assert again == dst.sample_offmodel(7, name, ocfg, dcfg)
        assert dst.sample_offmodel(7, name, ocfg, dcfg) != dst.sample_offmodel(8, name, ocfg, dcfg)
        assert dst.sample_offmodel(7, name) == dst.sample_offmodel(7, name, ocfg, dcfg)      # the default-argument path
        samples[name] = ds
    # (d) the drawn values equal the independent oracle exactly (same numpy, same stream), for every seed
    for name in names:
        for seed in SEEDS:
            drawn, exp = _oracle(seed, name, dcfg)
            factors, disturb = dst.sample_offmodel(seed, name, ocfg, dcfg)
            assert list(factors.values()) == drawn, (name, seed)
            assert disturb == exp, (name, seed)
    # (e) front / rear mu are separate: O3 independent, O1 front only, O2 rear only, O4 one common factor
    f3 = np.array([d["mu0_f_scale"] for d in samples["O3_mu_split"]])
    r3 = np.array([d["mu0_r_scale"] for d in samples["O3_mu_split"]])
    assert abs(np.corrcoef(f3, r3)[0, 1]) < tolerances.TOL_R_CORR
    assert not np.array_equal(f3, r3)
    assert all(d["mu0_r_scale"] == 1.0 for d in samples["O1_mu_front"]) and \
        any(d["mu0_f_scale"] != 1.0 for d in samples["O1_mu_front"])
    assert all(d["mu0_f_scale"] == 1.0 for d in samples["O2_mu_rear"]) and \
        any(d["mu0_r_scale"] != 1.0 for d in samples["O2_mu_rear"])
    assert all(d["mu0_f_scale"] == d["mu0_r_scale"] for d in samples["O4_mu_common_wide"])
    assert any(d["mu0_f_scale"] != 1.0 for d in samples["O4_mu_common_wide"])
    # every scenario also carries the in-model start perturbation (n_start, v0)
    for name in names:
        assert all(abs(d["n_start"]) <= dcfg["n_start"]["high"] and abs(d["v0_delta"]) <= dcfg["v0_delta"]["magnitude_high"]
                   for d in samples[name])
        assert len({d["n_start"] for d in samples[name]}) > 1
    # (f) the simulator multiplies / adds each factor to the right quantity
    ix = prm.IDX
    for name in names:
        d = samples[name][5]
        sim = simmod.Simulator(suzuka, p, d)
        assert sim.P[ix["mu0_f"]] == pytest.approx(p["mu0_f"] * d["mu0_f_scale"], rel=tolerances.TOL_ALG), name
        assert sim.P[ix["mu0_r"]] == pytest.approx(p["mu0_r"] * d["mu0_r_scale"], rel=tolerances.TOL_ALG), name
        assert sim.P[ix["CdA"]] == pytest.approx(p["CdA"] * d.get("CdA_scale", 1.0), rel=tolerances.TOL_ALG), name
        assert sim.P[ix["ClA"]] == pytest.approx(p["ClA"] * d.get("ClA_scale", 1.0), rel=tolerances.TOL_ALG), name
        assert sim.P[ix["b_aero"]] == pytest.approx(p["b_aero"] + d.get("b_aero_add", 0.0), rel=tolerances.TOL_ALG), name
        assert sim.P[ix["roll_dist_f"]] == pytest.approx(p["roll_dist_f"] + d.get("roll_dist_f_add", 0.0),
                                                        rel=tolerances.TOL_ALG), name
        o = sim.obs()
        assert abs(o["n"] - d["n_start"]) < tolerances.TOL_M_S and o["vx"] == pytest.approx(p["v0"] + d["v0_delta"],
                                                                                           rel=tolerances.TOL_ALG)
    # unlisted parameters stay nominal
    d = samples["O3_mu_split"][0]
    sim = simmod.Simulator(suzuka, p, d)
    for key in ("m", "lf", "lr", "h", "b_aero", "roll_dist_f", "CdA", "ClA"):
        assert sim.P[ix[key]] == p[key], key
