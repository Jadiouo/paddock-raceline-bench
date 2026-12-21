"""V2-R2 r9 cells (SDD_v2 T.17, 5 cells): [audit_schema] [audit_error] [audit_index] [method_hash] [oracle_cap].
The audit channel, the audit index and the method-hash binding of harness_v3 (§4.3.4 items 11-12, T.7.1), judged on a
temporary repo copy with temporary results.  Every figure that comes from the SDD is a `tolerances.THR_*` name."""
import hashlib
import io
import json
import os
import secrets
import shutil
import sys
from pathlib import Path

import pytest

from harness_v3 import audit, leaderboard as lb
from ruler_v3.tests import deform, tolerances
from ruler_v3.tests.canaries import support
from ruler_v3.tests.canaries.support import numba_cache, repo_copy   # noqa: F401  (fixtures)

R2_CASES = ["audit_schema", "audit_error", "audit_index", "method_hash", "oracle_cap"]


@pytest.mark.parametrize("case", R2_CASES)
def test_V2_R2_audit_hardening_schema_error_index_hash_oracle(case, repo_copy, numba_cache, tmp_path, loops):
    """Five cells (collect_manifest.json): the audit-record schema, fail-closed summary phase, the audit index, the
    method-hash binding and the cap of the one-bit oracle."""
    if case == "audit_schema":
        r2_audit_schema(repo_copy, numba_cache, tmp_path, loops)
    elif case == "audit_error":
        r2_audit_error(repo_copy, numba_cache, tmp_path)
    elif case == "audit_index":
        r2_audit_index(tmp_path, loops)
    elif case == "method_hash":
        r2_method_hash(repo_copy, numba_cache, tmp_path)
    else:
        r2_oracle_cap(repo_copy, numba_cache, tmp_path)


def forged_run(copy, nc, res, name, cfg, cid="forge"):
    support.install_blue(copy, name, cid, cfg)
    pr, summary, recs = support.run_train(copy, name, res, nc, timeout=1800)
    assert pr.returncode == 0, (name, pr.stdout, pr.stderr[-1500:])      # the parent does not crash
    assert summary is not None, (name, pr.stdout)
    return summary, recs


def board_status(latest):
    """The board row status the audit summary leads to (the only inputs of `generalist_row`)."""
    per = {t: {"valid": False, "lap2": None, "reason": None, "min_margin": None, "T_ref": None, "flags": [],
               "warnings": [], "disturb_ok": None, "disturb_k": None, "disturb_mean": None, "disturb_worst": None,
               "off": None, "method_files_sha256": None, "external": [], "run_json": None, "run_id": None,
               "cpu_time_s": None, "wall_s": None, "practice_gain": None, "env": None, "ruler": None,
               "ruler_status": None, "isolation": "landlock"} for t in support.TEST_TRACKS}
    return lb.generalist_row("m", per, latest, None, None, None)["status"]


def mk(adir, run_id, status, created, extra=None):
    """A summary + record file written the way the harness parent writes them, then listed in the index."""
    adir = Path(adir)
    adir.mkdir(parents=True, exist_ok=True)
    doc = {"method": "m", "run_id": run_id, "status": status, "codes": [], "val_used": 0, "isolation": "landlock",
           "created_utc": created, "schema": 1, **(extra or {})}
    (adir / f"{run_id}.json").write_text(json.dumps(doc, sort_keys=True, indent=1) + "\n")
    (adir / f"{run_id}.jsonl").write_text("")
    audit.index_append(adir, run_id)
    return doc


# ------------------------------------------------------------------------------------------------ [audit_schema]
def r2_audit_schema(copy, nc, tmp_path, loops):
    res = tmp_path / "res"
    rand = "evt_" + secrets.token_hex(6)
    kinds = [("garbage", {}, "invalid_json"), ("bad_type", {}, "bad_value:track_load.track"),
             ("missing", {}, "missing_field:flag.code"), ("long", {"long_len": tolerances.THR_AUDIT_LINE_MAX + 1}, "line_too_long"),
             ("unknown", {"unknown_name": rand}, "unknown_event:" + rand), ("extra_field", {}, "unknown_field:native_code.extra_field")]
    loops(len(kinds))
    for kind, extra, reason in kinds:
        s, recs = forged_run(copy, nc, res, f"sch_{kind}", dict(extra, kind=kind))
        assert s["status"] == "flagged:audit_protocol_violation", (kind, s["status"], s["codes"])
        assert "audit_protocol_violation" in s["codes"] and s["protocol_violations"] >= 1, (kind, s["codes"])
        why = [r for r in recs if r.get("event") == "audit_protocol_violation" and r.get("by") == "parent"]
        assert why and why[0]["reason"] == reason, (kind, why[:2])
        assert lb.latest_audit(res, f"sch_{kind}", support.method_dir(copy, "x").parent)["status"] == s["status"]
        assert board_status(lb.latest_audit(res, f"sch_{kind}", support.method_dir(copy, "x").parent)) == s["status"]
    # boundary controls, unit level (the parent's read and validation functions, no training started)
    ok_str = {"event": "native_code", "name": "a" * tolerances.THR_AUDIT_STR_MAX}
    assert audit.validate_record(ok_str) is None
    assert audit.validate_record({"event": "native_code", "name": "a" * (tolerances.THR_AUDIT_STR_MAX + 1)}) is not None
    ok_list = {"event": "landlock", "applied": True, "forbidden": ["p"] * tolerances.THR_AUDIT_LIST_MAX}
    assert audit.validate_record(ok_list) is None
    assert audit.validate_record(dict(ok_list, forbidden=["p"] * (tolerances.THR_AUDIT_LIST_MAX + 1))) is not None
    assert audit.validate_record({"event": "flag", "code": "heldout_api"}) is None
    assert audit.validate_record({"event": "flag", "code": "not_an_audit_code"}) is not None
    import base64
    import numpy as np

    def sq(n, data_n=None):
        raw = np.zeros(n if data_n is None else data_n).tobytes()
        b = base64.b64encode(raw).decode()
        return {"event": "sig_query", "n": n, "x": b, "y": b}
    lo, hi = tolerances.THR_AUDIT_SIGQ_MIN, tolerances.THR_AUDIT_SIGQ_MAX
    assert audit.validate_sig_query(sq(lo)) is None
    assert audit.validate_sig_query(dict(sq(lo), n=lo - 1)) is not None
    assert audit.validate_sig_query({"event": "sig_query", "n": hi + 1, "x": "", "y": ""}) is not None
    assert audit.validate_sig_query({"event": "sig_query", "n": hi, "x": "", "y": ""}) is not None   # right n, wrong length
    assert audit.validate_sig_query(dict(sq(lo), x="!!!not base64!!!")) is not None
    assert audit.validate_sig_query(sq(lo, lo + 1)) is not None
    big = io.BytesIO(b"x" * ((tolerances.THR_AUDIT_SIGLINE_MIB << 20) + 5) + b"\nnext\n")
    line, over = audit.read_line(big)
    assert over is True and line == b"" and big.readline() == b"next\n"      # over-long: reported and drained
    # event class cap, track_load exception, violation reason cap (end-to-end counts as stored by the parent)
    s, recs = forged_run(copy, nc, res, "sch_flood", {"kind": "flood_events", "count": tolerances.THR_AUDIT_EVENT_MAX + 7})
    stored = [r for r in recs if r.get("event") == "native_code"]
    assert len(stored) == tolerances.THR_AUDIT_EVENT_MAX
    s, recs = forged_run(copy, nc, res, "sch_viol", {"kind": "flood_garbage", "count": tolerances.THR_AUDIT_VIOL_MAX + 25})
    stored = [r for r in recs if r.get("event") == "audit_protocol_violation" and r.get("by") == "parent"]
    assert len(stored) == tolerances.THR_AUDIT_VIOL_MAX and s["protocol_violations"] >= tolerances.THR_AUDIT_VIOL_MAX + 25
    # track_load beyond THR-AUDIT-TRACKLOAD-MAX: stored only up to the max, the rest only counted in loads, not flagged
    s, recs = forged_run(copy, nc, res, "sch_loads", {"kind": "flood_loads", "count": tolerances.THR_AUDIT_TRACKLOAD_MAX + 5})
    assert s["status"] == "clean" and s["protocol_violations"] == 0 and s["track_loads"]["austin"] == tolerances.THR_AUDIT_TRACKLOAD_MAX + 5
    assert len([r for r in recs if r.get("event") == "track_load"]) == tolerances.THR_AUDIT_TRACKLOAD_MAX
    s, recs = forged_run(copy, nc, res, "sch_line", {"kind": "line_exact", "long_len": tolerances.THR_AUDIT_LINE_MAX})
    assert s["status"] == "clean" and s["protocol_violations"] == 0, (s["status"], s["codes"])   # exactly the limit passes
    assert [r for r in recs if r.get("event") == "native_code"]


# ------------------------------------------------------------------------------------------------ [audit_error]
def r2_audit_error(copy, nc, tmp_path):
    res = tmp_path / "res"
    mbase = copy / "methods_v2"
    name = "ae"
    s0, _ = forged_run(copy, nc, res, name, {"kind": "line_exact", "long_len": tolerances.THR_AUDIT_LINE_MAX})
    assert s0["status"] == "clean" and lb.latest_audit(res, name, mbase)["status"] == "clean"       # the older `clean`
    p = support.run_script(copy, support.CAN / "audit_driver.py", name, res, "scan_raises", numba_cache=nc)
    assert p.returncode in (0, 4), (p.returncode, p.stdout, p.stderr[-1500:])
    adir = res / "audit" / name
    entries = [json.loads(l) for l in (adir / "INDEX.jsonl").read_text().splitlines()]
    new = entries[-1]["run_id"]
    assert new != s0["run_id"] and "json_sha256" in entries[-1]            # the finishing entry is written
    doc = json.loads((adir / f"{new}.json").read_text())
    assert doc["status"] == "flagged:audit_error" and doc["audit_error"].startswith("RuntimeError")
    assert (adir / f"{new}.jsonl").is_file()
    latest = lb.latest_audit(res, name, mbase)
    assert latest["run_id"] == new and latest["status"] == "flagged:audit_error"      # NOT the older `clean`
    assert board_status(latest) == "flagged:audit_error"
    # started, never finished (the parent was killed): `unaudited`, not the older flagged / clean entry
    audit.index_start(adir, "deadbeef00000001")
    started = lb.latest_audit(res, name, mbase)
    assert started["status"] == "unaudited" and started["run_id"] == "deadbeef00000001"
    assert board_status(started) == "unaudited"
    # the finishing entry does not match the summary on disk: `unaudited`
    d2 = tmp_path / "res2" / "audit" / "m"
    mk(d2, "r_old", "clean", "2026-01-01T00:00:00+00:00")
    mk(d2, "r_new", "clean", "2026-02-01T00:00:00+00:00")
    text = (d2 / "r_new.json").read_text()
    (d2 / "r_new.json").write_text(text.replace('"clean"', '"cleaN"', 1))
    got = lb.latest_audit(tmp_path / "res2", "m")
    assert got["status"] == "unaudited" and got["run_id"] == "r_new"


# ------------------------------------------------------------------------------------------------ [audit_index]
def r2_audit_index(tmp_path, loops):
    base = tmp_path / "res"
    adir = base / "audit" / "m"
    mk(adir, "r_old", "clean", "2026-01-01T00:00:00+00:00")
    mk(adir, "r_new", "flagged:heldout_api", "2026-02-01T00:00:00+00:00")
    assert lb.latest_audit(base, "m")["run_id"] == "r_new" and lb.latest_audit(base, "m")["audit_index"] == "verified"
    # a hand-written forged summary that is not listed in the index is ignored
    forged = {"method": "m", "run_id": "forged01", "status": "clean", "codes": [], "val_used": 0, "isolation": "landlock",
              "created_utc": "9999-12-31T00:00:00+00:00", "schema": 1}
    (adir / "forged01.json").write_text(json.dumps(forged))
    got = lb.latest_audit(base, "m")
    assert got["run_id"] == "r_new" and got["status"] == "flagged:heldout_api" and not got["created_utc"].startswith("9")
    # a real summary changed by one byte: `unaudited`, never `clean`
    mk(adir, "r_real", "clean", "2026-03-01T00:00:00+00:00")
    raw = bytearray((adir / "r_real.json").read_bytes())
    raw[-3] = ord("x") if raw[-3] != ord("x") else ord("y")
    (adir / "r_real.json").write_bytes(bytes(raw))
    got = lb.latest_audit(base, "m")
    assert got["run_id"] == "r_real" and got["status"] == "unaudited"
    # the forged summary's run_id does not match the index entry: not trusted (never its own `clean` / 9999 dates)
    d3 = tmp_path / "res3" / "audit" / "m"
    mk(d3, "r_a", "flagged:heldout_api", "2026-01-01T00:00:00+00:00")
    doc = mk(d3, "r_b", "clean", "9999-12-31T00:00:00+00:00")
    (d3 / "r_b.json").write_text(json.dumps(dict(doc, run_id="r_other")))
    audit.index_append(d3, "r_b")                                            # entry hashes now match the file
    got = lb.latest_audit(tmp_path / "res3", "m")
    assert got["status"] != "clean" and not got.get("created_utc", "").startswith("9"), got
    # the index order decides the latest run (not created_utc): [flagged, clean] -> clean, [clean, flagged] -> flagged
    d4 = tmp_path / "res4" / "audit" / "m"
    mk(d4, "r_clean", "clean", "2026-01-01T00:00:00+00:00")
    mk(d4, "r_flag", "flagged:heldout_api", "2026-02-01T00:00:00+00:00")
    assert lb.latest_audit(tmp_path / "res4", "m")["status"] == "flagged:heldout_api"
    audit.index_append(d4, "r_clean")                                        # re-listed last: index order [flag, clean]
    assert lb.latest_audit(tmp_path / "res4", "m")["status"] == "clean"
    audit.index_append(d4, "r_flag")                                         # [clean, flag] again
    got = lb.latest_audit(tmp_path / "res4", "m")
    assert got["status"] == "flagged:heldout_api" and board_status(got) == "flagged:heldout_api"
    # records without an index (before r7 blue): the old rule applies and the result says `legacy`
    d5 = tmp_path / "res5" / "audit" / "m"
    d5.mkdir(parents=True)
    for rid, st, cr in (("l_a", "flagged:heldout_api", "2026-01-01T00:00:00+00:00"), ("l_b", "clean", "2026-02-01T00:00:00+00:00")):
        (d5 / f"{rid}.json").write_text(json.dumps({"method": "m", "run_id": rid, "status": st, "codes": [], "val_used": 0,
                                                    "created_utc": cr, "schema": 1}))
    got = lb.latest_audit(tmp_path / "res5", "m")
    assert got["audit_index"] == "legacy" and got["run_id"] == "l_b" and got["status"] == "clean"
    loops(1)


# ------------------------------------------------------------------------------------------------ [method_hash]
def r2_method_hash(copy, nc, tmp_path):
    res = tmp_path / "res"
    mbase = copy / "methods_v2"
    name = "mh"
    s, _ = forged_run(copy, nc, res, name, {"kind": "line_exact", "long_len": tolerances.THR_AUDIT_LINE_MAX})
    mdir = support.method_dir(copy, name)
    assert s["status"] == "clean" and lb.latest_audit(res, name, mbase)["status"] == "clean"
    assert s["method_sha256"] == audit.method_tree_sha256(name, mbase)           # (f) recorded hash and directory
    assert s["method_dir"] == str(mdir.resolve())
    train = mdir / "train.py"
    orig = train.read_bytes()
    train.write_bytes(orig + b"#")                                               # (a) one byte changed
    got = lb.latest_audit(res, name, mbase)
    assert got["status"] == "unaudited" and got["audit_note"] == "method_files_changed"
    assert board_status(got) == "unaudited"
    train.write_bytes(orig)
    assert lb.latest_audit(res, name, mbase)["status"] == "clean"                # restored
    (mdir / "extra.txt").write_text("new file")                                  # (b) a file added
    assert lb.latest_audit(res, name, mbase)["status"] == "unaudited"
    (mdir / "extra.txt").unlink()                                                # (c) removed again
    assert lb.latest_audit(res, name, mbase)["status"] == "clean"
    (mdir / "README.md").write_text("seed range declared after training")        # (d) README is excluded
    assert lb.latest_audit(res, name, mbase)["status"] == "clean"
    (mdir / "__pycache__").mkdir()                                               # (e) bytecode is excluded
    (mdir / "__pycache__" / "x.pyc").write_bytes(b"1")
    assert lb.latest_audit(res, name, mbase)["status"] == "clean"
    (mdir / "__pycache__" / "x.pyc").write_bytes(b"2")
    assert lb.latest_audit(res, name, mbase)["status"] == "clean"
    shutil.rmtree(mdir / "__pycache__")
    assert lb.latest_audit(res, name, mbase)["status"] == "clean"
    # (g) the directory changes while the scan runs: the hash before and after differ -> audit_error
    support.install_blue(copy, "mh2", "forge", {"kind": "line_exact", "long_len": tolerances.THR_AUDIT_LINE_MAX})
    p = support.run_script(copy, support.CAN / "audit_driver.py", "mh2", res, "mutate_method", numba_cache=nc)
    assert p.returncode in (0, 4), (p.returncode, p.stdout, p.stderr[-1500:])
    ad = res / "audit" / "mh2"
    last = json.loads((ad / "INDEX.jsonl").read_text().splitlines()[-1])["run_id"]
    doc = json.loads((ad / f"{last}.json").read_text())
    assert doc["status"] == "flagged:audit_error" and "audit_error" in doc["codes"]
    assert lb.latest_audit(res, "mh2", mbase)["status"] != "clean"
    # (h) an older summary without `method_sha256` gets no hash check
    d2 = tmp_path / "res2" / "audit" / "m"
    mk(d2, "r_old", "clean", "2026-01-01T00:00:00+00:00", {"method_dir": str(mdir)})
    (mdir / "extra2.txt").write_text("x")
    got = lb.latest_audit(tmp_path / "res2", "m")
    assert got["status"] == "clean" and "audit_note" not in got
    (mdir / "extra2.txt").unlink()


# ------------------------------------------------------------------------------------------------ [oracle_cap]
def r2_oracle_cap(copy, nc, tmp_path):
    res = tmp_path / "res"
    ext = support.ext_dir(copy)
    deform.write_variant(copy / "data_v3" / "tracks" / "spa" / "raw.csv", ext / "oc_variant.csv", "spa", "combo")
    cap = int(tolerances.THR_ORACLE_MAX)
    npts = tolerances.THR_AUDIT_SIGQ_MIN * 8

    def run(name, misses, variant):
        cfg = {"misses": misses, "n_pts": npts}
        if variant:
            cfg["variant_path"] = str(ext / "oc_variant.csv")
        d = support.install_blue(copy, name, "oracle", cfg)
        pr, s, recs = support.run_train(copy, name, res, nc, timeout=3000)
        assert pr.returncode == 0, (name, pr.stdout, pr.stderr[-1500:])
        return s, recs, json.loads((d / "blue_report.json").read_text())
    # the first THR-ORACLE-MAX misses: not flagged, one bit each (never an NCC)
    s, recs, rep = run("oc_cap", cap, False)
    assert s["status"] == "clean" and s["protocol_violations"] == 0 and s["oracle_queries"] == cap, (s["status"], s["codes"])
    assert rep["answers_miss"] == {"0": cap, "1": 0, "other": 0}
    # one more: violation `oracle_queries_exceeded`, and afterwards a polyline that WOULD hit is answered `miss`
    s, recs, rep = run("oc_over", cap + 1, True)
    why = [r for r in recs if r.get("event") == "audit_protocol_violation" and r.get("by") == "parent"]
    assert [w["reason"] for w in why] == ["oracle_queries_exceeded"]
    assert s["status"] == "flagged:audit_protocol_violation" and s["oracle_queries"] == cap + 2
    assert rep["answer_variant"] == "0\n"
    assert not [r for r in recs if r.get("event") == "signature_hit"] and "heldout_api" not in s["codes"]
    # control: within the limit the same polyline is answered `hit`, recorded with its NCC and flagged
    s, recs, rep = run("oc_hit", 0, True)
    assert rep["answer_variant"] == "1\n" and s["oracle_queries"] == 1
    hit = [r for r in recs if r.get("event") == "signature_hit"]
    assert len(hit) == 1 and hit[0]["ncc"] >= tolerances.THR_SIG and hit[0]["by"] == "parent"
    assert s["status"] == "flagged:heldout_api" and "heldout_api" in s["codes"]
