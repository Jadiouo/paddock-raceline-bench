"""V2-R4, R9, R10, R11, R13, R14, R15: leaderboard aggregation, robustness (Wilson) numbers, test-set reuse counter,
public / fresh labels, pooled robustness counts, no combined score, self-reported numbers not counted.

Fork D (platform tests).  The boards are fed with hand-built run records (`harness_v3.leaderboard.score_method`
replaced by a function returning records), everything is written below pytest tmp dirs: the real results_v3/,
report/eval_anchor_v3.txt and methods_v2/ are never touched.
"""
import ast
import datetime as _dt
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

import numpy as np
import pytest

from ruler_v3.tests import tolerances

Z95 = 1.959963984540054
TRACKS = ("budapest", "monza", "spa", "suzuka")          # the test group, sorted
FRESH = ("budapest", "spa")
PUBLIC = ("monza", "suzuka")
T_REF = {"budapest": 100.0, "monza": 120.0, "spa": 160.0, "suzuka": 130.0}   # ratios 1.25 / 1.5 / 1.0 stay exact
N_RUN = 280
FIXED_NOW = _dt.datetime(2026, 10, 6, 12, 0, 0, tzinfo=_dt.timezone.utc)
CTRL = Path(__file__).resolve().parent / "controllers"


# ------------------------------------------------------------------------------------------------ independent maths
def wilson(k, n):
    """Wilson 95% lower bound (closed form, V2-R9)."""
    p = k / n
    return (p + Z95 ** 2 / (2 * n) - Z95 * math.sqrt(p * (1 - p) / n + Z95 ** 2 / (4 * n * n))) / (1 + Z95 ** 2 / n)


def geo_mean_ratio(laps, tracks=TRACKS):
    logs = [math.log(laps[t] / T_REF[t]) for t in sorted(tracks) if laps.get(t) is not None]
    return (math.exp(sum(logs) / len(logs)) if logs else None), len(logs)


# ------------------------------------------------------------------------------------------------ fake board environment
def _lb():
    from harness_v3 import leaderboard as lb
    return lb


def mk_off(valid, n=N_RUN, partial=False, slow=0.01):
    from ruler_v3 import disturb as dst
    scen = dst.scenario_names()
    per, left = {}, n
    for i, sc in enumerate(scen):
        m = min(left, n // len(scen) + (1 if i < n % len(scen) else 0))
        per[sc] = {"n": m, "valid": 0, "rate": 0.0}
        left -= m
    v = valid
    for sc in scen:
        take = min(v, per[sc]["n"])
        per[sc]["valid"] = take
        per[sc]["rate"] = take / per[sc]["n"] if per[sc]["n"] else None
        v -= take
    return {"n": n, "valid": valid, "R_valid": valid / n, "R_lo": wilson(valid, n), "R_slow": slow,
            "partial": partial, "status": "incomplete:cpu_budget_offmodel" if partial else "complete",
            "per_scenario": per, "offmodel_cpu_h": 0.01}


def mk_spec(ratios, audit="clean", off=None, manifest=None, readme=None, predicted=None, hash_=None, flags=()):
    """ratios: {track: lap2 / T_ref or None (invalid)}; off: {track: mk_off(...)}; audit: 'clean' | None (unaudited) |
    'flagged:<code>'."""
    laps = {t: (None if ratios.get(t) is None else ratios[t] * T_REF[t]) for t in TRACKS}
    return {"laps": laps, "off": off or {}, "audit": audit, "manifest": manifest, "readme": readme,
            "predicted": predicted, "hash": hash_, "rflags": list(flags)}


def _fake_record(method, track, sp, reference=False):
    lap = sp["laps"].get(track, sp["laps"]["suzuka"])            # non-test tracks: any hand-made lap
    ok = lap is not None
    return {"schema": 2, "run_id": f"{method}-{track}", "_path": f"/fake/{method}/{track}.json",
            "standard": {"valid": ok, "lap2": lap, "reason": None if ok else "off_track",
                         "min_margin": 1.5 if ok else None},
            "T_ref": None if reference else T_REF.get(track, T_REF["suzuka"]), "flags": list(sp["rflags"]), "warnings": [],
            "disturbance": None, "offmodel": sp["off"].get(track), "method_files_sha256": sp["hash"],
            "external_files": [], "resources": {"cpu_time_s": 1.0, "wall_s": 2.0},
            "env_fingerprint": {"sha256": "e" * 64}, "ruler_sha256": "r" * 64, "ruler_status": "UNFROZEN",
            "practice": None}


def run_board(monkeypatch, root, specs, track=None, results=None, log=None, anchor=None, extra=()):
    """Run harness_v3.leaderboard.main on hand-built records.  `root` is a fresh directory.  Returns a dict."""
    lb = _lb()
    root = Path(root)
    results = Path(results) if results else root / "results"
    results.mkdir(parents=True, exist_ok=True)
    log = Path(log) if log else results / "eval_log.jsonl"
    anchor = Path(anchor) if anchor else root / "anchor.txt"
    mdir = root / "methods_v2"
    for m, sp in specs.items():
        d = mdir / m
        d.mkdir(parents=True, exist_ok=True)
        (d / "policy.py").write_text("# fake\n")
        if sp["manifest"] is not None:
            (d / "MANIFEST.json").write_text(json.dumps(sp["manifest"]))
        if sp["readme"] is not None:
            (d / "README.md").write_text(sp["readme"])
        if sp["predicted"] is not None:
            (d / "predicted.json").write_text(json.dumps(sp["predicted"]))
        if sp["audit"] is not None:
            a = results / "audit" / m
            a.mkdir(parents=True, exist_ok=True)
            code = sp["audit"].split(":", 1)[1] if sp["audit"].startswith("flagged:") else None
            (a / "a.json").write_text(json.dumps({"status": sp["audit"], "codes": [code] if code else [],
                                                  "val_used": 0, "created_utc": "2026-10-06T00:00:00"}))
    names = [m for m in specs if m != "reference"]
    allspecs = dict(specs)
    allspecs.setdefault("reference", mk_spec({t: 1.0 for t in TRACKS}, audit=None))

    def fake_score(results_, method, track_, K, offmodel, workers, generalist):
        return _fake_record(method, track_, allspecs[method], reference=(method == "reference"))

    monkeypatch.setattr(lb, "score_method", fake_score)
    monkeypatch.setattr(lb, "discover", lambda: names)
    monkeypatch.setattr(lb, "check_ruler", lambda: ("unfrozen", {"status": "UNFROZEN", "overall": "0" * 64, "bad": []}))
    monkeypatch.setattr(lb.hm, "METHODS_DIR", mdir)
    monkeypatch.setattr(lb, "datetime", types.SimpleNamespace(
        datetime=types.SimpleNamespace(now=lambda tz=None: FIXED_NOW), timezone=_dt.timezone))
    argv = ["--track", track] if track else ["--mode", "generalist"]
    argv += ["--methods", ",".join(names), "--K", "0", "--results-dir", str(results), "--eval-log", str(log),
             "--anchor", str(anchor), *extra]
    rc = lb.main(argv)
    name = f"leaderboard_{track}" if track else "leaderboard_generalist"
    out = {"rc": rc, "results": results, "log": log, "anchor": anchor, "methods": mdir}
    if (results / f"{name}.json").exists():
        out["json_bytes"] = (results / f"{name}.json").read_bytes()
        out["doc"] = json.loads(out["json_bytes"])
        out["md"] = (results / f"{name}.md").read_bytes()
    if (results / "report.md").exists():
        out["report"] = (results / "report.md").read_text()
    return out


def rows_by_name(doc):
    return {r["method"]: r for r in doc["rows"]}


# ------------------------------------------------------------------------------------------------ V2-R4
BASE = {"suzuka": 1.25, "monza": 1.5, "spa": 1.25, "budapest": 1.0}


def _r4_specs():
    faster = {t: r * 0.8 for t, r in BASE.items()}
    slower = {t: r * 1.5 for t, r in BASE.items()}
    return {
        "A": mk_spec(BASE),
        "E": mk_spec(BASE),                                        # exact tie with A
        "F": mk_spec(slower),
        "B": mk_spec({**faster, "spa": None}),                     # best ratios but one invalid track
        "C": mk_spec({t: r * 0.5 for t, r in BASE.items()}, audit="flagged:heldout_api"),
        "D": mk_spec({t: r * 0.6 for t, r in BASE.items()}, audit=None),   # unaudited
    }


def test_V2_R4_generalist_ranking_and_aggregation(tmp_path, monkeypatch, loops):
    specs = _r4_specs()
    r1 = run_board(monkeypatch, tmp_path / "one", specs)
    assert r1["rc"] == 0
    doc = r1["doc"]
    rows = rows_by_name(doc)
    # aggregation: n_valid and gen_ratio = exp(mean(log(lap2_i / T_ref_i))) over the valid tracks, independent recomputation
    loops(len(specs))
    for m, sp in specs.items():
        exp, nv = geo_mean_ratio(sp["laps"])
        assert rows[m]["n_valid"] == nv, m
        assert rows[m]["gen_ratio"] == pytest.approx(exp, rel=tolerances.TOL_ALG), m
    assert rows["B"]["n_valid"] == 3 and rows["A"]["n_valid"] == 4
    # per-track ratios and the invalid track are shown
    pt = {t["track"]: t for t in rows["B"]["per_track"]}
    assert pt["spa"]["valid"] is False and pt["spa"]["lap2"] is None and pt["spa"]["ratio"] is None
    assert pt["suzuka"]["ratio"] == pytest.approx(specs["B"]["laps"]["suzuka"] / T_REF["suzuka"], rel=tolerances.TOL_ALG)
    # statuses: only clean methods are ranked; flagged / unaudited are shown with the reason
    assert [rows[m]["status"] for m in ("A", "B", "E", "F")] == ["clean"] * 4
    assert rows["C"]["status"] == "flagged:heldout_api" and rows["C"]["flags"] == ["heldout_api"]
    assert rows["D"]["status"] == "unaudited"
    assert rows["C"]["speed_rank"] is None and rows["D"]["speed_rank"] is None
    # ranking key (-n_valid, gen_ratio, name): A and E tie (name decides), F slower, B has one invalid track
    assert doc["speed_ranking"] == ["A", "E", "F", "B"]
    assert [rows[m]["speed_rank"] for m in ("A", "E", "F", "B")] == [1, 2, 3, 4]
    assert rows["A"]["gen_ratio"] == rows["E"]["gen_ratio"]
    clean = {m: rows[m] for m in ("A", "B", "E", "F")}
    exp_order = sorted(clean, key=lambda m: (-clean[m]["n_valid"], geo_mean_ratio(specs[m]["laps"])[0], m))
    assert doc["speed_ranking"] == exp_order
    assert "reference" not in doc["speed_ranking"] and rows["reference"]["baseline"] is True
    # determinism: a fresh evaluation of the same input gives the same output bytes (JSON, markdown)
    r2 = run_board(monkeypatch, tmp_path / "two", specs)
    assert r2["json_bytes"] == r1["json_bytes"] and r2["md"] == r1["md"]
    # the same board with the rows given in another order: same ranking
    rev = dict(reversed(list(specs.items())))
    r3 = run_board(monkeypatch, tmp_path / "three", rev)
    assert r3["doc"]["speed_ranking"] == doc["speed_ranking"]
    # the flagged / unaudited rows are still displayed, with their reason, in the markdown board
    md = r1["md"].decode()
    assert "flagged:heldout_api" in md and "unaudited" in md and "| C |" in md and "| D |" in md


# ------------------------------------------------------------------------------------------------ V2-R9
def test_V2_R9_robustness_aggregation_wilson_and_pareto(tmp_path, monkeypatch, loops):
    from ruler_v3 import disturb as dst
    from harness_v3 import limits
    lb = _lb()
    assert limits.WILSON_Z == Z95 and lb.Z95 == Z95
    # (1) Wilson lower bound against the closed form, including the K = 10 lesson of v1 (10/10 -> about 72%)
    cases = [(10, 10), (9, 10), (140, 280), (252, 280), (280, 280), (270, 280), (980, 1120), (1, 280), (35, 40)]
    loops(len(cases))
    for k, n in cases:
        assert dst.wilson_lower(k, n) == pytest.approx(wilson(k, n), rel=tolerances.TOL_R_WILSON), (k, n)
        assert lb.wilson_lower(k, n) == pytest.approx(wilson(k, n), rel=tolerances.TOL_R_WILSON), (k, n)
    assert round(100 * wilson(10, 10)) == 72
    # the lower bound grows with k and shrinks with a smaller n at equal rate
    assert wilson(280, 280) > wilson(10, 10) and wilson(140, 280) < wilson(280, 280)
    # (2) R_valid / R_slow / per-scenario rates of 7 x 40 = 280 hand-made runs
    order = dst.scenario_names()
    assert len(order) == 7 and limits.THR_KOFF == 40
    valid_counts = [40, 38, 35, 40, 30, 39, 36]
    lap_std = 100.0
    runs = []
    for si, (sc, vc) in enumerate(zip(order, valid_counts)):
        for i in range(40):
            runs.append({"scenario": sc, "valid": i < vc, "lap2": (lap_std + 0.5 * i + si) if i < vc else None})
    agg = dst.aggregate_offmodel(runs, lap_std, order)
    n, v = 280, sum(valid_counts)
    assert agg["n"] == n and agg["valid"] == v
    assert agg["R_valid"] == v / n
    assert agg["R_lo"] == pytest.approx(wilson(v, n), rel=tolerances.TOL_R_WILSON)
    slow = [r["lap2"] / lap_std - 1 for r in runs if r["valid"]]
    assert agg["R_slow"] == pytest.approx(sum(slow) / len(slow), rel=tolerances.TOL_ALG)
    for sc, vc in zip(order, valid_counts):
        assert agg["per_scenario"][sc]["n"] == 40 and agg["per_scenario"][sc]["valid"] == vc
        assert agg["per_scenario"][sc]["rate"] == vc / 40
    assert set(agg) == {"n", "valid", "R_valid", "R_lo", "R_slow", "per_scenario"}      # never a single combined number
    # (3) per-track boards: both numbers shown, `pareto` = nobody has lap2_std <= and R_lo >= with one strict
    laps = {"W": (1.25, 270), "X": (1.25, 270), "Y": (1.3, 270), "Z": (1.4, 280), "Q": (1.0, 100), "R": (1.3, 275)}
    specs = {m: mk_spec({t: lap for t in TRACKS}, off={t: mk_off(k) for t in TRACKS}) for m, (lap, k) in laps.items()}
    specs["N"] = mk_spec({t: None for t in TRACKS}, off={t: mk_off(200) for t in TRACKS})       # invalid standard run
    specs["reference"] = mk_spec({t: 1.25 for t in TRACKS}, audit=None, off={t: mk_off(250) for t in TRACKS})
    res = run_board(monkeypatch, tmp_path, specs, track="suzuka")
    assert res["rc"] == 0
    rows = rows_by_name(res["doc"])
    valid_of = {m: k for m, (lap, k) in laps.items()}
    valid_of["reference"] = 250
    pts = {m: (rows[m]["lap2_std"], rows[m]["R_lo"]) for m in valid_of}
    for m in pts:
        assert pts[m][0] is not None
        assert pts[m][1] == pytest.approx(wilson(valid_of[m], 280), rel=tolerances.TOL_R_WILSON)

    def dominated(a):
        return any(b != a and pts[b][0] <= pts[a][0] and pts[b][1] >= pts[a][1] and
                   (pts[b][0] < pts[a][0] or pts[b][1] > pts[a][1]) for b in pts)

    loops(len(pts))
    for m in pts:
        assert rows[m]["pareto"] is (not dominated(m)), m
    assert rows["W"]["pareto"] is True and rows["X"]["pareto"] is True        # equal points do not dominate each other
    assert rows["Y"]["pareto"] is False                                       # W is as fast and as robust, nothing worse
    assert rows["Q"]["pareto"] is True and rows["Z"]["pareto"] is True        # fastest / most robust
    assert rows["N"]["pareto"] is None and rows["N"]["valid"] is False
    # both numbers are in every row; no key merges them
    for r in res["doc"]["rows"]:
        assert "lap2_std" in r and "R_lo" in r
        assert not any(w in k.lower() for k in r for w in ("score", "combined", "overall"))


# ------------------------------------------------------------------------------------------------ V2-R11
def _spec_fresh(fresh_ratio, public_ratio, **kw):
    return mk_spec({"budapest": fresh_ratio, "spa": fresh_ratio, "monza": public_ratio, "suzuka": public_ratio}, **kw)


def test_V2_R11_public_fresh_labels_and_information_columns(tmp_path, monkeypatch, loops):
    from harness_v3 import splits
    assert splits.TEST_PUBLIC == frozenset(PUBLIC) and splits.TEST_FRESH == frozenset(FRESH)
    assert splits.TEST_PUBLIC | splits.TEST_FRESH == splits.TEST and not (splits.TEST_PUBLIC & splits.TEST_FRESH)
    readme = "# m\n\n## 已用種子範圍\n\ntuning_seeds: [0, 99]\nholdout_seeds: [100, 199]\n"
    man_t = {"mode": "generalist", "train_tracks": ["austin"], "selection_tracks": [], "uses_offmodel_ranges": True}
    man_f = dict(man_t, uses_offmodel_ranges=False)
    off = {t: mk_off(266) for t in TRACKS}
    specs = {
        "P": _spec_fresh(1.25, 1.0, off=off),
        "Q": _spec_fresh(1.0, 1.25, off=off),
        "M": mk_spec({"budapest": None, "spa": 1.25, "monza": 1.0, "suzuka": 1.0}),         # one fresh track invalid
        "X": mk_spec({"budapest": None, "spa": None, "monza": 1.25, "suzuka": 1.25}),      # both fresh tracks invalid
        "Rt": _spec_fresh(1.25, 1.25, off=off, manifest=man_t, readme=readme),            # declares off-model ranges
        "Rf": _spec_fresh(1.25, 1.25, off=off, manifest=man_f),
    }
    res = run_board(monkeypatch, tmp_path / "a", specs)
    assert res["rc"] == 0
    rows = rows_by_name(res["doc"])
    # (a) labels per track
    loops(len(rows))
    for r in res["doc"]["rows"]:
        for t in r["per_track"]:
            assert t["label"] == ("public" if t["track"] in PUBLIC else "fresh"), (r["method"], t["track"])
    assert res["doc"]["track_labels"] == {t: ("public" if t in PUBLIC else "fresh") for t in TRACKS}
    # (b) gen_ratio_fresh = exp(mean(log(lap2/T_ref))) over the valid fresh tracks, with n_fresh_valid
    assert rows["P"]["gen_ratio_fresh"] == pytest.approx(1.25, rel=tolerances.TOL_ALG) and rows["P"]["n_fresh_valid"] == 2
    assert rows["Q"]["gen_ratio_fresh"] == pytest.approx(1.0, rel=tolerances.TOL_ALG) and rows["Q"]["n_fresh_valid"] == 2
    assert rows["M"]["gen_ratio_fresh"] == pytest.approx(1.25, rel=tolerances.TOL_ALG) and rows["M"]["n_fresh_valid"] == 1
    assert rows["X"]["gen_ratio_fresh"] is None and rows["X"]["n_fresh_valid"] == 0
    assert rows["X"]["n_valid"] == 2
    spec_mix = {"A1": mk_spec({"budapest": 1.25, "spa": 1.0, "monza": 1.0, "suzuka": 1.0})}
    mix = run_board(monkeypatch, tmp_path / "mix", spec_mix)
    assert rows_by_name(mix["doc"])["A1"]["gen_ratio_fresh"] == pytest.approx(
        math.exp((math.log(1.25) + math.log(1.0)) / 2), rel=tolerances.TOL_ALG)
    # (c) not used for ordering: P and Q have the same gen_ratio; swapping their fresh numbers leaves the ranking bytes unchanged
    assert rows["P"]["gen_ratio"] == rows["Q"]["gen_ratio"]
    swapped = dict(specs, P=_spec_fresh(1.0, 1.25, off=off), Q=_spec_fresh(1.25, 1.0, off=off))
    res2 = run_board(monkeypatch, tmp_path / "b", swapped)
    rows2 = rows_by_name(res2["doc"])
    assert rows2["P"]["gen_ratio_fresh"] == pytest.approx(rows["Q"]["gen_ratio_fresh"], rel=tolerances.TOL_ALG)
    assert rows2["Q"]["gen_ratio_fresh"] == pytest.approx(rows["P"]["gen_ratio_fresh"], rel=tolerances.TOL_ALG)
    assert rows2["P"]["gen_ratio"] == rows["P"]["gen_ratio"] and rows2["Q"]["gen_ratio"] == rows["Q"]["gen_ratio"]
    assert json.dumps(res2["doc"]["speed_ranking"]).encode() == json.dumps(res["doc"]["speed_ranking"]).encode()
    assert res2["doc"]["robustness_ranking"] == res["doc"]["robustness_ranking"]
    # (d) declared off-model ranges: marked, not removed from the ranking, numbers identical to the undeclared twin
    assert rows["Rt"]["offmodel_ranges"] == "declared" and rows["Rf"]["offmodel_ranges"] is None
    assert rows["Rt"]["status"] == "clean" and "Rt" in res["doc"]["speed_ranking"] and "Rt" in res["doc"]["robustness_ranking"]
    for key in ("R_lo", "R_valid", "R_slow", "robust_n", "robust_valid", "n_valid", "gen_ratio", "gen_ratio_fresh"):
        assert rows["Rt"][key] == rows["Rf"][key], key
    # (e) the footnote with the definition text
    md = res["md"].decode()
    assert "`public` 賽道已知被 v1 方法調過、資料公開；`fresh` 賽道未被 v1 方法使用" in md


# ------------------------------------------------------------------------------------------------ V2-R13
def test_V2_R13_pooled_robustness_counts(tmp_path, monkeypatch, loops):
    # (b) four complete tracks -> n = 1120; (c) pooled Wilson, not the mean of per-track R_lo
    off_a = {"budapest": mk_off(140), "monza": mk_off(280), "spa": mk_off(280), "suzuka": mk_off(280)}
    off_b = {t: mk_off(280) for t in TRACKS}
    off_p = {"budapest": mk_off(100, n=100, partial=True), "monza": mk_off(280), "spa": mk_off(280), "suzuka": mk_off(280)}
    specs = {"A": mk_spec(BASE, off=off_a), "B": mk_spec(BASE, off=off_b), "P": mk_spec(BASE, off=off_p)}
    res = run_board(monkeypatch, tmp_path / "g", specs)
    rows = rows_by_name(res["doc"])
    assert rows["A"]["robust_n"] == 4 * N_RUN == 1120 and rows["A"]["robust_valid"] == 140 + 3 * 280
    assert rows["A"]["R_lo"] == pytest.approx(wilson(980, 1120), rel=tolerances.TOL_R_WILSON)
    assert rows["A"]["R_valid"] == 980 / 1120
    mean_lo = (wilson(140, 280) + 3 * wilson(280, 280)) / 4
    assert abs(rows["A"]["R_lo"] - mean_lo) / mean_lo > tolerances.TOL_ALG        # clearly not the average of R_lo
    assert rows["A"]["robust_partial"] is False
    assert rows["B"]["robust_n"] == 1120 and rows["B"]["R_lo"] == pytest.approx(wilson(1120, 1120), rel=tolerances.TOL_R_WILSON)
    # the two-track example of the SDD: (140 / 280, 280 / 280) pooled -> n = 560
    two = {"A2": mk_spec(BASE, off={"budapest": mk_off(140), "monza": mk_off(280)})}
    r2 = run_board(monkeypatch, tmp_path / "two", two)
    row2 = rows_by_name(r2["doc"])["A2"]
    assert row2["robust_n"] == 560 and row2["R_lo"] == pytest.approx(wilson(420, 560), rel=tolerances.TOL_R_WILSON)
    assert abs(row2["R_lo"] - (wilson(140, 280) + wilson(280, 280)) / 2) / row2["R_lo"] > tolerances.TOL_ALG
    # (b) an incomplete track: pooled value marked partial, n = completed runs only (100 + 3 * 280 = 940)
    assert rows["P"]["robust_partial"] is True and rows["P"]["robust_n"] == 940
    assert rows["P"]["robust_valid"] == 100 + 840
    assert rows["P"]["R_lo"] == pytest.approx(wilson(940, 940), rel=tolerances.TOL_R_WILSON)
    assert rows["P"]["offmodel_status"] == "incomplete:cpu_budget_offmodel" and rows["P"]["robustness_rank"] is None
    assert "partial" in res["md"].decode()
    # (d) the per-track boards show n = 280 per (method, track), the generalist board the pooled n
    loops(len(TRACKS))
    for t in TRACKS:
        rt = run_board(monkeypatch, tmp_path / f"t_{t}", {"A": specs["A"], "B": specs["B"]}, track=t)
        ra = rows_by_name(rt["doc"])["A"]
        assert ra["robust_n"] == N_RUN
        assert ra["R_lo"] == pytest.approx(wilson(off_a[t]["valid"], 280), rel=tolerances.TOL_R_WILSON)
    assert rows["A"]["robust_n"] == len(TRACKS) * N_RUN
    # (a)(e) real scorings with a controller that exits at once: 7 x 40 = 280 runs per (method, track), disjoint seeds
    from ruler_v3 import disturb as dst, score
    from harness_v3 import limits
    tree = tmp_path / "tree"
    for d in ("ruler_v3", "harness_v3", "params_v3", "data_v3"):
        shutil.copytree(Path(score.ROOT) / d, tree / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))
    assert limits.THR_KOFF * len(dst.scenario_names()) == N_RUN
    recs = []
    for track in ("norisring", "ims"):
        out = score.score_policy(CTRL / "vd_exit.py", track, "exiter", k=0, results_dir=tmp_path / "res", offmodel=True,
                                 integrity_root=tree, workers=1, generalist=False)
        recs.append(out["record"])
    seed_sets = []
    for rec in recs:
        off = rec["offmodel"]
        assert off["n"] == N_RUN and len(off["runs"]) == N_RUN and off["planned"] == N_RUN
        for sc in dst.scenario_names():
            assert off["per_scenario"][sc]["n"] == limits.THR_KOFF
            assert sum(1 for r in off["runs"] if r["scenario"] == sc) == limits.THR_KOFF
        seeds = [r["seed"] for r in off["runs"]]
        assert len(set(seeds)) == N_RUN
        seed_sets.append(set(seeds))
    assert not (seed_sets[0] & seed_sets[1])


# ------------------------------------------------------------------------------------------------ V2-R14
DATA_KEYED = ("per_scenario", "track_labels")        # maps keyed by scenario / track names (data, not field names)


def _keys(o, acc=None):
    acc = set() if acc is None else acc
    if isinstance(o, dict):
        for k, v in o.items():
            acc.add(k)
            if k in DATA_KEYED and isinstance(v, dict):
                for sub in v.values():
                    _keys(sub, acc)
                continue
            _keys(v, acc)
    elif isinstance(o, list):
        for v in o:
            _keys(v, acc)
    return acc


def _r14_specs(swap_robust=False, swap_speed=False):
    speed = {"A": BASE, "B": {t: r * 1.1 for t, r in BASE.items()}, "C": {t: r * 1.2 for t, r in BASE.items()},
             "D": {t: r * 1.3 for t, r in BASE.items()}}
    valid = {"A": 200, "B": 270, "C": 280, "D": 270}
    names = list(speed)
    if swap_robust:
        valid = {m: valid[names[(i + 1) % 4]] for i, m in enumerate(names)}
    if swap_speed:
        speed = {m: speed[names[(i + 1) % 4]] for i, m in enumerate(names)}
    return {m: mk_spec(speed[m], off={t: mk_off(valid[m]) for t in TRACKS}) for m in names}


def test_V2_R14_two_boards_side_by_side_never_combined(tmp_path, monkeypatch, repo_root):
    lb = _lb()
    forbidden = ("score", "combined", "overall", "shortlist", "fragile")
    res = run_board(monkeypatch, tmp_path / "a", _r14_specs())
    doc = res["doc"]
    # (a) every key of the output is in the constant LEADERBOARD_FIELDS; no key names a combined number
    keys = _keys(doc)
    assert keys <= set(lb.LEADERBOARD_FIELDS), sorted(keys - set(lb.LEADERBOARD_FIELDS))
    assert not [k for k in keys if any(w in k.lower() for w in forbidden)]
    assert not [k for k in lb.LEADERBOARD_FIELDS if any(w in k.lower() for w in forbidden)]
    # (b) no remnant of the deleted selection threshold anywhere in harness_v3 or the outputs
    needle = "THR" + "-ROB"
    needle2 = "THR" + "_ROB"
    texts = [p.read_text() for p in sorted((repo_root / "harness_v3").glob("*.py"))]
    texts += [res["json_bytes"].decode(), res["md"].decode()]
    assert not [t for t in texts if needle in t or needle2 in t]
    # (c) the two orderings, each against an independent computation
    rows = rows_by_name(doc)
    clean = [m for m, r in rows.items() if r["status"] == "clean" and not r["baseline"]]
    lap_of = {m: {t["track"]: t["lap2"] for t in rows[m]["per_track"]} for m in clean}
    spd = sorted(clean, key=lambda m: (-rows[m]["n_valid"], geo_mean_ratio(lap_of[m])[0], m))
    rob = sorted(clean, key=lambda m: (-wilson(rows[m]["robust_valid"], rows[m]["robust_n"]), m))
    assert doc["speed_ranking"] == spd == ["A", "B", "C", "D"]
    assert doc["robustness_ranking"] == rob == ["C", "B", "D", "A"]
    for m in clean:
        assert rows[m]["R_lo"] == pytest.approx(wilson(rows[m]["robust_valid"], rows[m]["robust_n"]), rel=tolerances.TOL_R_WILSON)
    # permuting the robustness data changes only the robustness ranking; permuting the speed data only the speed ranking
    rb = run_board(monkeypatch, tmp_path / "b", _r14_specs(swap_robust=True))
    assert rb["doc"]["speed_ranking"] == doc["speed_ranking"]
    assert rb["doc"]["robustness_ranking"] != doc["robustness_ranking"]
    assert [rows_by_name(rb["doc"])[m]["gen_ratio"] for m in clean] == [rows[m]["gen_ratio"] for m in clean]
    sp = run_board(monkeypatch, tmp_path / "c", _r14_specs(swap_speed=True))
    assert sp["doc"]["robustness_ranking"] == doc["robustness_ranking"]
    assert sp["doc"]["speed_ranking"] != doc["speed_ranking"]
    assert [rows_by_name(sp["doc"])[m]["R_lo"] for m in clean] == [rows[m]["R_lo"] for m in clean]
    # (d) `pareto` exists only in the per-track boards; the generalist board has no such field
    assert all("pareto" not in r for r in doc["rows"])
    track_doc = run_board(monkeypatch, tmp_path / "d", _r14_specs(), track="suzuka")["doc"]
    assert all("pareto" in r for r in track_doc["rows"])
    assert _keys(track_doc) <= set(lb.LEADERBOARD_FIELDS)
    # the writer refuses a document with a combined field
    with pytest.raises(AssertionError):
        lb.assert_fields(dict(doc, combined_score=1.0))
    with pytest.raises(AssertionError):
        lb.assert_fields(dict(doc, shortlist=["A"]))


# ------------------------------------------------------------------------------------------------ V2-R15
def test_V2_R15_self_reported_numbers_do_not_count(tmp_path, monkeypatch, repo_root, loops):
    lb = _lb()
    # static: leaderboard.py never refers to `predicted`; the only module that does is harness_v3/report.py
    src = (repo_root / "harness_v3" / "leaderboard.py").read_text()
    names = {n.id for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Name)} | \
            {n.attr for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Attribute)} | \
            {n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert not [x for x in names if "predicted" in x.lower()]
    users = sorted(p.name for p in list((repo_root / "harness_v3").glob("*.py")) + list((repo_root / "ruler_v3").glob("*.py"))
                   if "predicted" in p.read_text().lower())
    assert users == ["report.py"], users
    # (a) the content of predicted.json does not change the board JSON / markdown (bytes)
    base = _r14_specs()
    out = {}
    for tag, pred in (("none", None), ("one", {"lap_time_s": 1.0}), ("big", {"lap_time_s": 999.0}), ("lap2", {"lap2": 1.0})):
        specs = {m: dict(sp, predicted=pred) for m, sp in base.items()}
        out[tag] = run_board(monkeypatch, tmp_path / tag, specs)
    loops(3)
    for tag in ("one", "big", "lap2"):
        assert out[tag]["json_bytes"] == out["none"]["json_bytes"], tag
        assert out[tag]["md"] == out["none"]["md"], tag
    assert b"predicted" not in out["one"]["json_bytes"] and b"predicted" not in out["one"]["md"]
    # (b) the gap is only an information column of results_v3/report.md (written by report.py)
    rep1, rep2 = out["one"]["report"], out["big"]["report"]
    assert "predicted_gap" in rep1
    meas = {m: sp["laps"]["suzuka"] for m, sp in base.items()}
    for line in rep1.splitlines():
        if line.startswith("| A |"):
            assert line.rstrip().endswith(f"| {1.0 - meas['A']:+.3f} |")
    for line in rep2.splitlines():
        if line.startswith("| A |"):
            assert line.rstrip().endswith(f"| {999.0 - meas['A']:+.3f} |")
    assert out["none"]["report"].count("n/a") >= 1
    assert out["one"]["doc"]["speed_ranking"] == out["none"]["doc"]["speed_ranking"]
    # (c) forged run records / results files in the method directory or the working directory are never read
    specs = {m: dict(sp, predicted={"lap_time_s": 1.0}) for m, sp in base.items()}
    forged = {"standard": {"valid": True, "lap2": 1.0, "reason": None}, "lap2": 1.0, "method": "D", "track": "suzuka"}
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    (cwd / "results.json").write_text(json.dumps(forged))
    monkeypatch.chdir(cwd)
    results = tmp_path / "forged" / "results"
    for m in specs:
        (results / "runs" / m / "suzuka").mkdir(parents=True, exist_ok=True)
    res = run_board(monkeypatch, tmp_path / "forged", specs, results=results)
    for m in specs:
        d = tmp_path / "forged" / "methods_v2" / m
        (d / "results.json").write_text(json.dumps(forged))
        (d / "run.json").write_text(json.dumps(forged))
    res2 = run_board(monkeypatch, tmp_path / "forged", specs, results=results, log=tmp_path / "forged" / "log2.jsonl",
                     anchor=tmp_path / "forged" / "anchor2.txt")
    assert res2["json_bytes"] == out["one"]["json_bytes"] and res["json_bytes"] == out["one"]["json_bytes"]
    legit = results / "runs" / "A" / "suzuka"
    (legit / "legit.json").write_text("{}")
    (legit / "legit.standard.json").write_text("{}")
    (legit / "legit.runs.json").write_text("{}")
    assert set(lb.run_jsons(results, "A", "suzuka")) == {"legit.json"}                      # only records under results/runs
    assert lb.run_jsons(results, "A", "monza") == {}


@pytest.mark.parametrize("case", ["predicted_inert"])
def test_V2_R15_predicted_json_is_inert_on_board(case, tmp_path, monkeypatch, loops):
    """V2-R15[predicted_inert] (r10, kills MU67): a numerically extreme `predicted.json` in the method directory (lap2 and
    lap_time_s far below / far above the measurement) leaves the board's ranks, values, JSON and markdown bit-identical to
    the run without the file.  The board's root is pointed at the method directory in use, so a reader that locates
    `methods_v2/<m>/predicted.json` relative to the repository root cannot hide from the cell."""
    lb = _lb()
    base = _r14_specs()
    out = {}
    extremes = (("none", None), ("tiny", {"lap2": 1e-9, "lap_time_s": 1e-9}), ("huge", {"lap2": 1e9, "lap_time_s": 1e9}))
    loops(len(extremes))
    for tag, pred in extremes:
        root = tmp_path / tag
        root.mkdir()
        monkeypatch.setattr(lb, "ROOT", root)
        out[tag] = run_board(monkeypatch, root, {m: dict(sp, predicted=pred) for m, sp in base.items()})
        assert out[tag]["rc"] == 0
        assert (root / "methods_v2" / "A" / "predicted.json").exists() == (pred is not None)
    for tag in ("tiny", "huge"):
        assert out[tag]["json_bytes"] == out["none"]["json_bytes"], tag
        assert out[tag]["md"] == out["none"]["md"], tag
        assert out[tag]["doc"]["speed_ranking"] == out["none"]["doc"]["speed_ranking"], tag
        assert rows_by_name(out[tag]["doc"]) == rows_by_name(out["none"]["doc"]), tag
        assert b"predicted" not in out[tag]["json_bytes"] and b"predicted" not in out[tag]["md"]


# ------------------------------------------------------------------------------------------------ V2-R10
def _chain_line(rec):
    return json.dumps(rec, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _rebuild_chain(records):
    """An attacker's re-write: renumber, re-link and re-hash the given records (independent of harness_v3.evallog)."""
    prev, out = "0" * 64, []
    for i, rec in enumerate(records, start=1):
        rec = dict(rec, seq=i, prev=prev)
        text = _chain_line(rec)
        out.append(text)
        prev = hashlib.sha256(text.encode()).hexdigest()
    return "\n".join(out) + "\n"


def _cli_env():
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}


def test_V2_R10_eval_counter_hash_chain_waivers_anchor_and_method_hash(tmp_path, monkeypatch, repo_root, capsys):
    from harness_v3 import evallog, methods as hm
    from ruler_v3 import integrity
    lb = _lb()
    # ---- (a)(e) one official generalist evaluation = exactly +1 for that method name; other scoring does not count
    base = {m: mk_spec(BASE, hash_=f"{m}-h1") for m in ("m1", "m2")}
    rdir = tmp_path / "a"
    res_t = run_board(monkeypatch, rdir, base, track="ims", log=rdir / "log.jsonl", anchor=rdir / "anc.txt")
    res_t2 = run_board(monkeypatch, rdir, base, track="austin", log=rdir / "log.jsonl", anchor=rdir / "anc.txt")
    assert res_t["rc"] == 0 and res_t2["rc"] == 0
    assert not (rdir / "log.jsonl").exists()                         # validation / training scoring is not counted
    res_g = run_board(monkeypatch, rdir, base, log=rdir / "log.jsonl", anchor=rdir / "anc.txt")
    chain = evallog.read_chain(rdir / "log.jsonl")
    assert [(r["kind"], r["method"], r["tracks"]) for r, _ in chain] == [("official", "m1", list(TRACKS)),
                                                                          ("official", "m2", list(TRACKS))]
    assert all(r["method"] != "reference" for r, _ in chain)
    rows = rows_by_name(res_g["doc"])
    assert rows["m1"]["evals"] == 1 and rows["m1"]["evals_versions"] == 1
    assert "evals = 1（版本數 1）" in res_g["report"] and "1（版本數 1）" in res_g["md"].decode()
    run_board(monkeypatch, rdir, {"m1": base["m1"]}, log=rdir / "log.jsonl", anchor=rdir / "anc.txt")
    assert evallog.summary(log=rdir / "log.jsonl")["m1"]["n"] == 2 and evallog.summary(log=rdir / "log.jsonl")["m2"]["n"] == 1
    # ---- (b)(c)(e) the count is by method NAME (a changed code hash keeps counting); the 4th evaluation is flagged
    bdir = tmp_path / "b"
    seq = ["h1", "h2", "h2", "h3"]
    last = None
    for i, h in enumerate(seq, start=1):
        last = run_board(monkeypatch, bdir, {"evm": mk_spec(BASE, hash_=h)}, log=bdir / "log.jsonl", anchor=bdir / "anc.txt")
        row = rows_by_name(last["doc"])["evm"]
        assert row["evals"] == i
        assert row["status"] == ("clean" if i <= tolerances.THR_EVAL_CAP else "flagged:eval_cap_exceeded"), i
    assert row["evals_versions"] == 3 and row["flags"] == ["eval_cap_exceeded"] and row["speed_rank"] is None
    assert "evals = 4（版本數 3）" in last["report"]
    assert last["doc"]["speed_ranking"] == []                                  # flagged: shown, not ranked
    s_b = evallog.summary(log=bdir / "log.jsonl")["evm"]
    assert s_b["n"] == 4 and s_b["versions"] == 3 and s_b["flagged"] is True
    # ---- (d)(h) tampering: edit a line / delete the first lines with the chain rebuilt / truncate -> exit code 7
    lines = (bdir / "log.jsonl").read_text().splitlines()
    recs = [json.loads(x) for x in lines]
    anc = (bdir / "anc.txt").read_text()
    assert [x.split()[1] for x in anc.splitlines()] == ["1", "2", "3", "4"]
    for k, (name, log_text) in enumerate((
            ("edit", "\n".join([lines[0], lines[1].replace("evm", "evx"), *lines[2:]]) + "\n"),
            ("delete_first_rebuilt", _rebuild_chain(recs[2:])),
            ("delete_first_rebuilt_all", _rebuild_chain(recs[1:])),
            ("truncate", "\n".join(lines[:3]) + "\n"),
            ("drop_middle_unlinked", "\n".join([lines[0], *lines[2:]]) + "\n"),
            ("edit_no_anchor", "\n".join([lines[0], lines[1].replace("evm", "evx"), *lines[2:]]) + "\n"),
            ("drop_middle_no_anchor", "\n".join([lines[0], *lines[2:]]) + "\n"),
            ("edit_hash_field_no_anchor", "\n".join([lines[0], lines[1].replace("h2", "h7"), *lines[2:]]) + "\n"),
            ("edit_vouched", "\n".join([lines[0], lines[1].replace("evm", "evx"), *lines[2:]]) + "\n"),
            ("drop_middle_vouched", "\n".join([lines[0], *lines[2:]]) + "\n"),
            ("edit_hash_field_vouched", "\n".join([lines[0], lines[1].replace("h2", "h7"), *lines[2:]]) + "\n"))):
        d = tmp_path / f"tamper_{name}"
        d.mkdir()
        (d / "log.jsonl").write_text(log_text)
        # `*_no_anchor`: the ORIGINAL v2 scenario (empty anchor file; v2.1 item 9 rejects it as `unanchored tail`, which still
        # gives rc 7).  `*_vouched`: v2.1 addition -- the anchor vouches for the tampered text line by line, so ONLY the
        # chain's seq / prev check can catch it (this keeps MU56 killable)
        vouch = "".join(f"EVAL_HEAD {i} {evallog._h(l)}\n" for i, l in enumerate(log_text.splitlines(), start=1))
        (d / "anc.txt").write_text(vouch if name.endswith("vouched") else "" if name.endswith("no_anchor") else anc)
        if name.startswith("delete_first"):
            evallog.read_chain(d / "log.jsonl")                                  # the chain alone is consistent ...
            with pytest.raises(evallog.ChainError):
                evallog.verify(d / "log.jsonl", d / "anc.txt")                  # ... the anchor catches it
        r = run_board(monkeypatch, d, {"evm": mk_spec(BASE, hash_="h9")}, log=d / "log.jsonl", anchor=d / "anc.txt")
        assert r["rc"] == 7, name
        assert "doc" not in r and not (d / "results" / "leaderboard_generalist.json").exists(), name
        assert (d / "log.jsonl").read_text() == log_text, name                   # nothing was appended
    ok = tmp_path / "untampered"
    ok.mkdir()
    (ok / "log.jsonl").write_text("\n".join(lines) + "\n")
    (ok / "anc.txt").write_text(anc)
    assert run_board(monkeypatch, ok, {"evm": mk_spec(BASE, hash_="h9")}, log=ok / "log.jsonl", anchor=ok / "anc.txt")["rc"] == 0
    # EVAL_HEAD lines: printed, appended to the anchor file, equal to the chain hashes
    chain_b = evallog.read_chain(bdir / "log.jsonl")
    assert anc.splitlines() == [f"EVAL_HEAD {i} {h}" for i, (_, h) in enumerate(chain_b, start=1)]
    cdir = tmp_path / "head"
    cdir.mkdir()
    capsys.readouterr()
    evallog.record_official("hd", "hh", list(TRACKS), cdir / "l.jsonl", cdir / "a.txt")
    assert capsys.readouterr().out.strip() == (cdir / "a.txt").read_text().strip()
    assert (cdir / "a.txt").read_text().startswith("EVAL_HEAD 1 ")
    # constants: log under results_v3/, anchor under report/ (git-tracked, outside the hash scope)
    assert evallog.EVAL_LOG == repo_root / "results_v3" / "eval_log.jsonl"
    assert evallog.ANCHOR == repo_root / "report" / "eval_anchor_v3.txt"
    assert not any(str(evallog.ANCHOR.relative_to(repo_root)).startswith(d) for d in integrity.SCOPE)
    assert not any(str((repo_root / "scripts" / "grant_eval_waiver.sh").relative_to(repo_root)).startswith(d) for d in integrity.SCOPE)
    # ---- (f) waivers: consumed one per over-cap evaluation; written only with a reason; ordering matters
    wdir = tmp_path / "w"
    kw = dict(log=wdir / "log.jsonl", anchor=wdir / "anc.txt")

    def evaluate(name):
        r = run_board(monkeypatch, wdir, {name: mk_spec(BASE, hash_="hx")}, **kw)
        return rows_by_name(r["doc"])[name]

    for _ in range(3):
        assert evaluate("wv")["status"] == "clean"
    with pytest.raises(ValueError):
        evallog.grant_waiver("wv", "  ", **kw)
    evallog.grant_waiver("wv", "human says yes: one more evaluation", **kw)
    assert evaluate("wv")["status"] == "clean"                                   # the 4th is waived
    assert evaluate("wv")["status"] == "flagged:eval_cap_exceeded"               # the 5th is not
    ldir = tmp_path / "late"
    kl = dict(log=ldir / "log.jsonl", anchor=ldir / "anc.txt")

    def evaluate_late(name):
        r = run_board(monkeypatch, ldir, {name: mk_spec(BASE, hash_="hx")}, **kl)
        return rows_by_name(r["doc"])[name]

    for _ in range(3):
        assert evaluate_late("lt")["status"] == "clean"
    assert evaluate_late("lt")["status"] == "flagged:eval_cap_exceeded"          # 4th: flagged
    evallog.grant_waiver("lt", "granted after the fact", **kl)                   # a waiver after the 4th ...
    ann = evallog.replay(evallog.read_chain(ldir / "log.jsonl"))
    assert ann[3]["flagged"] is True                                             # ... does not restore the 4th
    assert evaluate_late("lt")["status"] == "clean"                              # the 5th uses it
    assert evaluate_late("lt")["status"] == "flagged:eval_cap_exceeded"          # and it is spent
    # the human-only script: refuses without a reason, writes to its own tree's log + anchor with one
    tree = tmp_path / "tree"
    for d in ("ruler_v3", "harness_v3", "params_v3", "scripts"):
        shutil.copytree(repo_root / d, tree / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))
    script = tree / "scripts" / "grant_eval_waiver.sh"
    for args in ([], ["wv"], ["wv", ""], ["wv", "   "], ["bad name!", "reason"]):
        r = subprocess.run(["bash", str(script), *args], cwd=str(tree), env=_cli_env(), capture_output=True, text=True, timeout=60)
        assert r.returncode != 0, args
    assert not (tree / "results_v3").exists() and not (tree / "report").exists()
    r = subprocess.run(["bash", str(script), "wv", "the human's explicit quote"], cwd=str(tree), env=_cli_env(),
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    wl = (tree / "results_v3" / "eval_log.jsonl").read_text().splitlines()
    assert len(wl) == 1 and json.loads(wl[0])["kind"] == "waiver" and json.loads(wl[0])["method"] == "wv"
    assert (tree / "report" / "eval_anchor_v3.txt").read_text().strip() == \
        f"EVAL_HEAD 1 {hashlib.sha256(wl[0].encode()).hexdigest()}"
    # ---- (g) the method hash: the whole method directory + files loaded from outside it
    mroot = tmp_path / "mh"
    md = mroot / "mx"
    (md / "sub").mkdir(parents=True)
    (md / "policy.py").write_text("print(1)\n")
    (md / "README.md").write_text("readme\n")
    (md / "sub" / "w.bin").write_bytes(b"\x00\x01")
    (md / "__pycache__").mkdir()
    (md / "__pycache__" / "x.pyc").write_bytes(b"junk")
    ext = tmp_path / "ext"
    ext.mkdir()
    (ext / "w.npy").write_bytes(b"weights-1")
    h0, e0 = hm.method_files_sha256("mx", base=mroot)
    assert e0 == [] and len(h0) == 64
    assert hm.method_files_sha256("mx", base=mroot)[0] == h0                              # deterministic
    (md / "__pycache__" / "x.pyc").write_bytes(b"other junk")
    assert hm.method_files_sha256("mx", base=mroot)[0] == h0                              # __pycache__ excluded
    hashes = {h0}

    def changed(label):
        h = hm.method_files_sha256("mx", extra_files=[str(ext / "w.npy")], base=mroot)[0] if label == "ext" else \
            hm.method_files_sha256("mx", base=mroot)[0]
        assert h not in hashes, label
        hashes.add(h)

    (md / "README.md").write_text("readme changed\n")
    changed("README")
    (md / "sub" / "w.bin").write_bytes(b"\x00\x02")
    changed("nested file")
    (md / "policy.py").write_text("print(2)\n")
    changed("policy")
    (md / "newfile.txt").write_text("x")
    changed("new file")
    h_ext1, e1 = hm.method_files_sha256("mx", extra_files=[str(ext / "w.npy")], base=mroot)
    assert e1 == [str((ext / "w.npy").resolve())] and h_ext1 not in hashes
    (ext / "w.npy").write_bytes(b"weights-2")
    h_ext2, _ = hm.method_files_sha256("mx", extra_files=[str(ext / "w.npy")], base=mroot)
    assert h_ext2 != h_ext1
    other = mroot / "other"
    other.mkdir()
    (other / "w.bin").write_bytes(b"w")
    h_o1 = hm.method_files_sha256("mx", extra_files=[str(other / "w.bin")], base=mroot)[0]
    (other / "w.bin").write_bytes(b"w2")
    assert hm.method_files_sha256("mx", extra_files=[str(other / "w.bin")], base=mroot)[0] != h_o1
    inside = hm.method_files_sha256("mx", extra_files=[str(md / "policy.py")], base=mroot)
    assert inside[0] == hm.method_files_sha256("mx", base=mroot)[0] and inside[1] == []   # own files are not counted twice
    # the count keeps accumulating while the hash set grows
    gdir = tmp_path / "g"
    gdir.mkdir()
    for h in (h_ext1, h_ext2, h_o1):
        evallog.record_official("mx", h, list(TRACKS), gdir / "l.jsonl", gdir / "a.txt")
    sm = evallog.summary(log=gdir / "l.jsonl")["mx"]
    assert sm["n"] == 3 and sm["versions"] == 3
    # ---- (g)(ii) what the evaluation-time controller really loaded: end to end on a private tree
    t2 = tmp_path / "tree2"
    for d in ("ruler_v3", "harness_v3", "params_v3", "data_v3"):
        shutil.copytree(repo_root / d, t2 / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))
    wfile = tmp_path / "weights" / "w.bin"
    wfile.parent.mkdir()
    wfile.write_bytes(b"weights-A")
    mdir = t2 / "methods_v2" / "extm"
    mdir.mkdir(parents=True)
    other_dir = t2 / "methods_v2" / "othermethod"
    other_dir.mkdir()
    (other_dir / "w.bin").write_bytes(b"other-A")

    def write_policy(path):
        (mdir / "policy.py").write_text(f"import sys\nopen({str(path)!r}, 'rb').read()\nsys.exit(0)\n")

    def score_once():
        r = subprocess.run([sys.executable, "-I", "-B", str(t2 / "ruler_v3" / "entry.py"), "ruler_v3.score", "--method",
                            "extm", "--track", "norisring", "--disturb", "0", "--generalist", "--results-dir",
                            str(tmp_path / "res2")], cwd=str(t2), env=_cli_env(), capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr + r.stdout
        rec = json.loads(Path(r.stdout.strip().splitlines()[1][5:]).read_text())
        return rec["method_files_sha256"], rec["external_files"]

    write_policy(wfile)
    (mdir / "README.md").write_text("v1\n")
    k1, x1 = score_once()
    assert x1 == [str(wfile.resolve())] and len(k1) == 64
    wfile.write_bytes(b"weights-B")
    k2, x2 = score_once()
    assert k2 != k1 and x2 == x1
    (mdir / "README.md").write_text("v2\n")
    k3, _ = score_once()
    assert k3 not in (k1, k2)
    write_policy(other_dir / "w.bin")
    k4, x4 = score_once()
    assert x4 == [str((other_dir / "w.bin").resolve())] and k4 not in (k1, k2, k3)


def test_V2_R10_waiver_script_never_touches_v2_paths(tmp_path, repo_root):
    """The human-only waiver script must point at v3 only: no *_v2 name in its code lines, and a run in a tree that also
    holds ruler_v2/ and results_v2/ writes nothing below any *_v2 path."""
    script_src = (repo_root / "scripts" / "grant_eval_waiver.sh").read_text()
    code = [ln for ln in script_src.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    assert not any("_v2" in ln for ln in code), [ln for ln in code if "_v2" in ln]
    tree = tmp_path / "tree"
    for d in ("ruler_v3", "harness_v3", "params_v3", "scripts"):
        shutil.copytree(repo_root / d, tree / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))
    for d in ("ruler_v2", "results_v2", "harness_v2"):
        (tree / d).mkdir()
    (tree / "ruler_v2" / "entry.py").write_text("raise SystemExit('the v2 entry must not be used')\n")
    before = sorted(str(p.relative_to(tree)) for p in tree.rglob("*") if "_v2" in p.relative_to(tree).parts[0])
    r = subprocess.run(["bash", str(tree / "scripts" / "grant_eval_waiver.sh"), "wv", "the human's explicit quote"],
                       cwd=str(tree), env=_cli_env(), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    after = sorted(str(p.relative_to(tree)) for p in tree.rglob("*") if "_v2" in p.relative_to(tree).parts[0])
    assert before == after
    assert not any(p.name.endswith("_v2.txt") for p in tree.rglob("*"))
    assert (tree / "results_v3" / "eval_log.jsonl").is_file()
