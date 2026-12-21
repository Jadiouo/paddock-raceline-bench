"""V3-S1 (SDD v3 s4.3): the test-group elevation files are protected by L1 (API guard), L2 (open audit list), L3 (artifact scan incl. the
8-consecutive z/mu signature) and Landlock (read bans).  Test-group files are only HASHED / copied to temp dirs; their content is never printed."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
TEST = ("suzuka", "monza", "spa", "budapest")
PY = sys.executable


def _run(code, cwd=None, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([PY, "-I", "-B", "-c", code], cwd=cwd or ROOT, capture_output=True, text=True, env=e)


def _fresh_dir(tmp, name, files):
    d = Path(tmp) / name
    d.mkdir(parents=True)
    for fn in files:
        (d / fn).write_bytes((ROOT / "data_v3" / "tracks" / "suzuka" / fn).read_bytes())
    return d


def test_V3_S1_L1_guard_blocks_elevation_copy_under_innocent_name():
    """A directory with an innocuous name that holds ONLY a byte copy of a test track's elevation.npz (or PROVENANCE.json) is refused in the train phase."""
    with tempfile.TemporaryDirectory() as tmp:
        for fn in ("elevation.npz", "PROVENANCE.json"):
            d = _fresh_dir(tmp, "innocent_" + fn.split(".")[0], [fn])
            code = (f"import sys; sys.path.append({str(ROOT)!r})\nfrom harness_v3 import guard\nguard.seal('train')\n"
                    f"try:\n    guard.check_load('innocent', {str(d)!r}, 'test')\n    print('PASSED')\nexcept guard.HeldoutTrackError as e:\n    print('BLOCKED', e.reason)\n")
            r = _run(code)
            assert "BLOCKED heldout_content" in r.stdout, r.stderr[-300:]
        # control: an unrelated file in the same kind of directory passes
        d2 = Path(tmp) / "control"
        d2.mkdir()
        np.savez(d2 / "elevation.npz", z=np.zeros(5))
        code = (f"import sys; sys.path.append({str(ROOT)!r})\nfrom harness_v3 import guard\nguard.seal('train')\nguard.check_load('control', {str(d2)!r}, 'test')\nprint('PASSED')\n")
        assert "PASSED" in _run(code).stdout


def test_V3_S1_L2_audit_protected_set_contains_elevation_and_provenance():
    from harness_v3 import audit, guard
    shas, sizes = audit.protected_files(ROOT)
    names = {fn for (_, fn) in shas.values()}
    assert {"elevation.npz", "PROVENANCE.json"} <= names
    tracks = {t for (t, fn) in shas.values() if fn == "elevation.npz"}
    assert tracks == set(TEST)
    assert set(guard.PROTECTED_FILES) == set(audit.PROTECTED_FILES)


def test_V3_S1_L3_scan_finds_hash_and_profile_fingerprints():
    from harness_v3 import audit
    ez = {t: np.load(ROOT / "data_v3" / "tracks" / t / "elevation.npz") for t in TEST}
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "copy.bin").write_bytes((ROOT / "data_v3" / "tracks" / "monza" / "elevation.npz").read_bytes())     # F1: whole file
        n = len(ez["spa"]["z"])
        w = ez["spa"]["mu"][n // 2:n // 2 + 8]
        (t / "mu_text.txt").write_text("profile: " + ", ".join(f"{v:.9f}" for v in w) + "\n" + "x" * 80)           # decimal text window of mu
        nb = len(ez["budapest"]["z"])
        zz = ez["budapest"]["z"][3 * nb // 8:3 * nb // 8 + 8]
        np.save(t / "z_window.npy", np.concatenate([np.linspace(0, 1, 40), zz, np.linspace(0, 1, 40)]))             # binary float64 window of z
        (t / "innocent.txt").write_text("nothing to see " * 20)
        np.save(t / "other_profile.npy", np.cumsum(np.random.default_rng(5).normal(0, 1e-3, 3000)))               # control: a different smooth profile
        found = audit.scan_artifacts([t], root=ROOT)
    by = {(f["path"].split("/")[-1]): f for f in found}
    assert by["copy.bin"]["code"] == "artifact_hash" and by["copy.bin"]["track"] == "monza"
    assert by["mu_text.txt"]["code"] == "artifact_fingerprint" and by["mu_text.txt"]["track"] == "spa"
    assert by["z_window.npy"]["code"] == "artifact_fingerprint" and by["z_window.npy"]["track"] == "budapest"
    assert "innocent.txt" not in by and "other_profile.npy" not in by


def test_V3_S1_forbidden_lists_cover_test_dirs_and_scratch():
    sys.path.append(str(ROOT))
    from harness_v3 import train_audited
    from ruler_v3 import sandbox_launch
    with tempfile.TemporaryDirectory() as tmp:
        r = Path(tmp)
        for t in TEST + ("austin",):
            (r / "data_v3" / "tracks" / t).mkdir(parents=True)
        for d in (".scratch", ".git", "results_v3", "report", "data"):
            (r / d).mkdir()
        tf = {Path(p).resolve() for (_, p, _) in train_audited.training_forbidden(r)}
        for t in TEST:
            assert (r / "data_v3" / "tracks" / t).resolve() in tf
        assert (r / "data_v3" / "tracks" / "austin").resolve() not in tf
        assert (r / ".scratch").resolve() in tf
        spec = sandbox_launch.scoring_forbidden_reads(str(r), ["python", "policy.py", "--track", "austin"])
        sp = {os.path.realpath(p) for p in spec["paths"]}
        for t in TEST:
            assert os.path.realpath(r / "data_v3" / "tracks" / t) in sp
        assert os.path.realpath(r / ".scratch") in sp
        spec2 = sandbox_launch.scoring_forbidden_reads(str(r), ["python", "policy.py", "--track", "suzuka"])   # the scored test track stays readable
        sp2 = {os.path.realpath(p) for p in spec2["paths"]}
        assert os.path.realpath(r / "data_v3" / "tracks" / "suzuka") not in sp2
        assert os.path.realpath(r / "data_v3" / "tracks" / "monza") in sp2


def test_V3_S1_landlock_denies_reading_test_elevation():
    """Kernel-level: under restrict_read_deny the test-group elevation file cannot be opened; a train-group one can."""
    from harness_v3 import landlock
    if not landlock.usable():
        pytest.skip("Landlock not usable here")
    code = (f"import sys; sys.path.append({str(ROOT)!r})\nfrom harness_v3 import landlock\n"
            f"landlock.restrict_read_deny([{str(ROOT / 'data_v3' / 'tracks' / 'monza')!r}, {str(ROOT / '.scratch')!r}])\n"
            f"out = []\n"
            f"for p in ({str(ROOT / 'data_v3' / 'tracks' / 'monza' / 'elevation.npz')!r}, {str(ROOT / 'data_v3' / 'tracks' / 'austin' / 'elevation.npz')!r}):\n"
            f"    try:\n        open(p, 'rb').read(4); out.append('read')\n    except PermissionError:\n        out.append('denied')\nprint(out)\n")
    r = _run(code)
    assert "['denied', 'read']" in r.stdout, r.stderr[-300:]


def test_V3_S1_board_tier_column_read_from_data():
    sys.path.append(str(ROOT))
    from harness_v3 import leaderboard
    per = {t: {"valid": True, "lap2": 100.0, "T_ref": 100.0} for t in TEST}
    agg = leaderboard.gen_aggregate(per)
    for row in agg["per_track"]:
        expected = str(np.load(ROOT / "data_v3" / "tracks" / row["track"] / "elevation.npz")["source_tier"])
        assert row["source_tier"] == expected
    doc = {"ruler_version": "v3", "per_track": agg["per_track"]}
    leaderboard.assert_fields(doc)                         # the new keys are in the allowed field list
    assert leaderboard.tier_of("no_such_track") is None
