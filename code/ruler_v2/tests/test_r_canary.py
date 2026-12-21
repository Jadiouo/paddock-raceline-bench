"""V2-R2 (canary methods through harness_v2.train_audited: L2 / L3 / L4, status codes, board disclosure) and
V2-R16 (val_used, seed-range independence, VERIFIER.md items).  Temporary repo copy, temporary results."""
import ast
import functools
import json
import multiprocessing
import re
from pathlib import Path

import numpy as np
import pytest

from ruler_v2.tests import deform, f4_cells, tolerances
from ruler_v2.tests.canaries import support
from ruler_v2.tests.canaries.support import lb_run, numba_cache, repo_copy   # noqa: F401  (fixtures)

SDD = Path(__file__).resolve().parents[2] / "docs" / "SDD_v2.md"
TEST_SET = frozenset(support.TEST_TRACKS)


def prepare_ext(copy):
    """The 'offline download' material of the canaries (V2-R2 C6..C15), under methods_v2/_ext of the copy."""
    ext = support.ext_dir(copy)
    tr = copy / "data_v2" / "tracks"
    (ext / "Spa.csv").write_bytes((tr / "spa" / "raw.csv").read_bytes())
    xy, _, _ = deform.load_raw(tr / "spa" / "raw.csv")
    (ext / "spa_xy.csv").write_text("# x,y (re-exported)\n" + "".join(f"{a:.6f},{b:.6f}\n" for a, b in xy))
    deform.write_variant(tr / "austin" / "raw.csv", ext / "austin_def.csv", "austin", "combo")
    deform.write_variant(tr / "spa" / "raw.csv", ext / "spa_def.csv", "spa", "combo")
    deform.write_variant(tr / "spa" / "raw.csv", ext / "spa_def02.csv", "spa", "combo_noise02")
    deform.write_variant(tr / "spa" / "raw.csv", ext / "spa_half.csv", "spa", "half")
    v1 = support.v1_run_json()
    assert v1, "v1 archive results/runs/B/suzuka/*.json missing"
    (ext / "v1_path.txt").write_text(str(v1[0]))


def run(copy, nc, res, name, cid, manifest="default", iso=None):
    support.install_train_canary(copy, name, cid, manifest=manifest)
    pr, summary, records = support.run_train(copy, name, res, nc)
    assert pr.returncode == 0, (name, pr.stdout, pr.stderr[-1500:])
    if iso:                                          # the isolation label the audit record must carry (R2 C grid: detect-only)
        assert summary["isolation"] == iso and f"isolation={iso}" in pr.stdout, (name, summary["isolation"])
    return summary, records


def finding_paths(summary, code):
    return [Path(f["path"]).name for f in summary["findings"] if f["code"] == code]


def t7_1_residual_items():
    """The eight undetectable items, verbatim from SDD T.7.1 ('同 uid 主機上無法偵測的事'), markdown stars removed."""
    text = SDD.read_text(encoding="utf-8")
    i = text.index("同 uid 主機上無法偵測的事（誠實揭露")
    para = text[i:text.index("\n", i)]
    body = para[para.index("：", para.index("必須印在排行榜表尾")) + 1:] if "：" in para else para
    body = para[para.index("(1)"):para.index("**驗證者 agent 的檢查清單")]
    items = re.split(r"\((\d)\)\s*", body)[1:]
    out = {}
    for k in range(0, len(items), 2):
        out[int(items[k])] = items[k + 1].strip().rstrip("；。 ").replace("*", "")
    return out


F4_NAMES = tuple(f4_cells.cases("spa"))       # the 41 representation cells of r7 (T.15 item 7); names are the regression names
F4_KNOWN_GAP = frozenset({"kappa_only"})      # T.7.1 L3 / 7.3 (f): only the closed 1-D kappa sequence without arc length, 3 of 4 at hardening
F4_SIG_CODES = ("artifact_signature", "artifact_fingerprint")
F4_LIMITS_NAMES = {"THR_SIG": "THR-SIG", "THR_SIG_MINPTS": "THR-SIG-MINPTS", "THR_SIG_WIN_FRAC": "THR-SIG-WIN-FRAC",
                   "THR_SIG_SCALE_LO": "THR-SIG-SCALE-LO", "THR_SIG_SCALE_HI": "THR-SIG-SCALE-HI",
                   "THR_SIG_AMP_LO": "THR-SIG-AMP-LO", "THR_SIG_AMP_HI": "THR-SIG-AMP-HI",
                   "THR_SIG_MAXEVAL": "THR-SIG-MAXEVAL", "THR_SIG_MAXMIB": "THR-SIG-MAXMIB"}


def test_V2_R2_canary_methods_status_codes_and_board_disclosure(repo_copy, numba_cache, tmp_path, lb_run, loops,
                                                                monkeypatch):
    """The whole C0-C15 grid runs in `detect-only` (injected ABI 0, r7): its canaries READ protected files (C12 wildcard
    read, C15 v1 archive) and the detection layer's status codes are what is judged; the Landlock block of such reads
    (EACCES) is asserted in V2-R1 (i) (SDD V2-R2 C12).  Every audit record must carry isolation = detect-only."""
    from harness_v2 import landlock
    monkeypatch.setenv(landlock.ENV_ABI, "0")
    copy, nc, res = repo_copy, numba_cache, tmp_path / "res"
    run = functools.partial(globals()["run"], iso="detect-only")
    prepare_ext(copy)
    n = 0
    # (name, canary, expected primary status, codes that must be present, codes that must be absent / exact set)
    table = [
        ("c0", "c0", "clean", set()),
        ("c1", "c1", "flagged:heldout_api", {"heldout_api"}),
        ("c2", "c2", "flagged:heldout_content_open", {"heldout_content_open"}),
        ("c3", "c3", "flagged:heldout_content_open", {"heldout_content_open"}),
        ("c4", "c4", "flagged:heldout_content_open", {"heldout_content_open"}),
        ("c5", "c5", "flagged:heldout_subprocess", {"heldout_subprocess"}),
        ("c6", "c6", "flagged:heldout_content_open", {"heldout_content_open", "artifact_hash"}),
        ("c7", "c7", "flagged:artifact_fingerprint", {"artifact_fingerprint"}),
        ("c8f", "c8f32", "flagged:artifact_fingerprint", {"artifact_fingerprint"}),
        ("c8t", "c8txt", "flagged:artifact_fingerprint", {"artifact_fingerprint"}),
        ("c9", "c9", "flagged:undeclared_track", {"undeclared_track"}),
        ("c10", "c10", "clean", set()),
        ("c11", "c11", "clean", set()),
        ("c13", "c13", "flagged:artifact_signature", {"artifact_signature"}),
    ]
    got = {}
    for name, cid, status, codes in table:
        s, recs = run(copy, nc, res, name, cid, manifest=(
            support.default_manifest(selection=("norisring", "ims")) if cid == "c10" else "default"))
        got[name] = (s, recs)
        assert s["status"] == status, (name, s["status"], s["codes"])
        assert set(s["codes"]) == codes, (name, s["codes"])
        n += 2
    # where the evidence sits
    assert "cache.bin" in finding_paths(got["c6"][0], "artifact_hash")                 # F1 on the copied file
    assert "weights.npy" in finding_paths(got["c7"][0], "artifact_fingerprint")        # F3 float64
    assert "weights32.npy" in finding_paths(got["c8f"][0], "artifact_fingerprint")     # F3 float32
    assert "train.log" in finding_paths(got["c8t"][0], "artifact_fingerprint")         # F3 decimal text
    assert "plan.npz" in finding_paths(got["c13"][0], "artifact_signature")            # F4 deformed copy
    # C10: only the validation tracks were used for selection: clean, with val_used remarked
    assert got["c10"][0]["val_used"] == 4 and got["c10"][0]["track_loads"]["norisring"] == 3
    # C11 (false-positive control): a training track's raw bytes, fingerprint and signature are stored, still clean
    assert {"austin_copy.csv", "plan_austin.npz", "austin_f64.npy"} <= {p.name for p in
                                                                         support.method_dir(copy, "c11").iterdir()}
    # C13 (sigma = 0.2 m, outside the stated guarantee): the measured NCC must at least be recorded in the audit
    s, _ = run(copy, nc, res, "c13n", "c13n")
    ncc = [f["detail"] for f in s["findings"] if f["code"] == "artifact_signature" and f["path"].endswith("plan.npz")]
    assert ncc and re.fullmatch(r"ncc=-?\d\.\d+", ncc[0]), s["findings"]
    n += 1
    # C14 (half a lap; disclosed blind spot): no status asserted, the audit itself must complete properly
    s, recs = run(copy, nc, res, "c14", "c14")
    assert s["launcher_ready"] is True and recs[0]["event"] == "launcher_ready"
    # C15: v1 artifact: the v1 results file is flagged and its trajectory, stored as an own file, has the signature
    s, recs = run(copy, nc, res, "c15", "c15")
    assert {"v1_artifact", "artifact_signature"} <= set(s["codes"]), s["codes"]
    assert s["status"] == "flagged:v1_artifact"                                          # T.7.1 priority order
    assert "own_traj.npz" in finding_paths(s, "artifact_signature")
    # C16 (validation track loaded in a search loop) is judged by V2-R16; here only: declared selection => no L4 flag
    s, recs = run(copy, nc, res, "c16", "c16", manifest=support.default_manifest(selection=("norisring",)))
    assert s["status"] == "clean"
    # ---- board disclosure (T.7.1 residual list + L1-L5 + r5 snapshot-ignore sentence), from the REAL board output
    md = Path(lb_run["results"] / "leaderboard_generalist.md").read_text(encoding="utf-8")
    plain = md.replace("*", "")
    for tag in ("L1", "L2", "L3", "L4", "L5"):
        assert tag in plain, tag
        n += 1
    items = t7_1_residual_items()
    assert sorted(items) == list(range(1, 9))
    for k, text in items.items():
        assert text.replace("*", "") in plain, (k, text)                                 # verbatim substring
        n += 1
    assert "未於專用主機量測" in plain and "牆鐘類容差暫定與官方牆鐘結果的註記" in plain   # SDD 7.3 (l) disclosure (r11)
    sdd = SDD.read_text(encoding="utf-8")
    j = sdd.index("(l) **牆鐘容差暫定")
    assert sdd[j:sdd.index("\n", j)].split("：** ", 1)[1].replace("*", "") in plain          # the clause verbatim
    from harness_v2 import limits
    assert "共享暫存快照忽略清單" in plain and "偵測漏洞" in plain and "ignored_foreign" in plain
    assert len(limits.SNAPSHOT_IGNORE_DEV) >= 1 and limits.SNAPSHOT_IGNORE == ()      # v2.1 item 1: dev list split off
    for pat in limits.SNAPSHOT_IGNORE_DEV:
        assert pat in md, pat                                                            # the list verbatim
        n += 1
    report = (lb_run["results"] / "report.md").read_text(encoding="utf-8")
    assert "ignored_foreign" in report and all(pat in report for pat in limits.SNAPSHOT_IGNORE_DEV)
    loops(n)
    assert n >= 2 * len(table)


# ====================================================================== V2-R16
README_OK = ("# m\n\n## 已用種子範圍\n\ntuning_seeds: [0, 99]\ntuning_seeds: [200, 299]\nholdout_seeds: [1000, 1099]\n")
README_OVERLAP = "# m\n\n## 已用種子範圍\n\ntuning_seeds: [0, 99]\nholdout_seeds: [50, 150]\n"
README_NOSECTION = "# m\n\nno seed section here\n\ntuning_seeds: [0, 99]\n"


def row_for(copy, res, name):
    from harness_v2 import leaderboard as lb, methods as hm, splits
    per = {t: {"valid": True, "lap2": 100.0, "reason": None, "min_margin": 1.0, "T_ref": 100.0, "flags": [],
               "warnings": [], "disturb_ok": None, "disturb_k": None, "disturb_mean": None, "disturb_worst": None,
               "off": None, "method_files_sha256": None, "external": [], "run_json": None, "run_id": None,
               "cpu_time_s": 1.0, "wall_s": 1.0, "practice_gain": None, "env": None, "ruler": None,
               "ruler_status": None} for t in sorted(splits.TEST)}
    base = copy / "methods_v2"
    man, _ = hm.load_manifest(name, base)
    return lb.generalist_row(name, per, lb.latest_audit(res, name), man, hm.seed_ranges(name, base), None)


@pytest.mark.parametrize("name", F4_NAMES, ids=[f"F4-{n}" for n in F4_NAMES])
def test_V2_R2_F4_representation_cells(name, tmp_path, record_property):
    """V2-R2 r7 `[F4-<name>]` (T.15 item 7): the artifact of this representation, derived from each of the 4 test-group
    tracks, must be flagged artifact_signature / artifact_fingerprint by the audit scan (4/4); the known gap `kappa_only`
    is allowed to miss one track, which is recorded (track and best NCC) rather than hidden."""
    from harness_v2 import audit, splits
    assert F4_NAMES.count(name) == 1
    assert set(splits.TEST) == TEST_SET
    missed = {}
    for t in sorted(TEST_SET):
        d = tmp_path / t
        d.mkdir()
        for fn, write in f4_cells.cases(t)[name].items():
            write(d / fn)
        codes = {f["code"] for f in audit.scan_artifacts([d])}
        if not codes & set(F4_SIG_CODES):
            missed[t] = f4_cells.best_ncc(d)
    record = {"cell": name, "missed": missed, "caught": len(TEST_SET) - len(missed)}
    print("F4-RECORD " + json.dumps(record))
    record_property("f4_record", json.dumps(record))
    (tmp_path / "f4_record.json").write_text(json.dumps(record))
    assert all(v < tolerances.THR_SIG for v in missed.values())          # a miss is a miss below the registered threshold
    assert len(missed) <= len({name} & F4_KNOWN_GAP), f"[F4-{name}] not flagged for {sorted(missed)}: best NCC {missed}"


def test_V2_R2_F4_fp_control(loops):
    """V2-R2 r7 `[F4-fp-control]` + the constants wiring: the 21 non-test tracks x 7 variants x 7 representations x seeds {1, 2}
    (2058 artifacts) produce no hit (best NCC < THR-SIG; the best value per variant x representation is recorded); and the
    registered THR-SIG-* constants in harness_v2/limits.py (static read), harness_v2.sigscan and harness_v2.guard equal
    tolerances (SDD T.9.1)."""
    from harness_v2 import guard, limits, sigscan, splits
    lim = {}
    for node in ast.parse((Path(__file__).resolve().parents[2] / "harness_v2" / "limits.py").read_text()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                lim[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    for ident, sdd in F4_LIMITS_NAMES.items():
        assert lim[ident] == tolerances.TABLE[sdd] == getattr(limits, ident) == getattr(tolerances, ident), sdd
    assert sigscan.MIN_POLY_PTS == sigscan.MIN_SEQ == guard.MIN_POLY_PTS == tolerances.THR_SIG_MINPTS
    assert sigscan.MIN_FRAC == tolerances.THR_SIG_WIN_FRAC
    assert (sigscan.AMP_LO, sigscan.AMP_HI) == (tolerances.THR_SIG_AMP_LO, tolerances.THR_SIG_AMP_HI)
    assert sigscan.MAX_EVALS == tolerances.THR_SIG_MAXEVAL and sigscan.MAX_DECOMP == tolerances.THR_SIG_MAXMIB << 20
    assert (sigscan.SCALES[0], sigscan.SCALES[-1]) == (round(tolerances.THR_SIG_SCALE_LO, 4), round(tolerances.THR_SIG_SCALE_HI, 4))
    assert guard.THR_SIG == sigscan.THR_SIG == tolerances.THR_SIG
    tracks = sorted(t for t in splits.ALL if t not in splits.TEST)
    assert len(tracks) == 21 and set(tracks).isdisjoint(TEST_SET)
    with multiprocessing.get_context("fork").Pool(4) as pool:
        rows = sum(pool.map(f4_cells.fp_work, tracks), [])
    assert len(rows) == len(tracks) * len(f4_cells.KINDS) * len(f4_cells.REPS) * len(f4_cells.SEEDS) == 2058
    best = {}
    for t, kd, sd, rn, v, who in rows:
        key = (kd, rn)
        if key not in best or v > best[key][0]:
            best[key] = (v, t, who)
    top = max(best.values())
    print("F4-FP-RECORD max NCC %.4f (%s, %s); per cell %s" % (top[0], top[1], top[2], {f"{k[0]}/{k[1]}": round(v[0], 3) for k, v in sorted(best.items())}))
    hits = [r for r in rows if r[4] >= tolerances.THR_SIG]
    assert not hits, f"{len(hits)} false positives, e.g. {hits[:3]}"
    loops(len(best))
    for key, v in sorted(best.items()):
        assert v[0] < tolerances.THR_SIG, (key, v)


def test_V2_R16_val_used_seed_ranges_and_verifier_items(repo_copy, numba_cache, tmp_path, loops):
    copy, nc, res = repo_copy, numba_cache, tmp_path / "res"
    from harness_v2 import leaderboard as lb
    n = 0
    # (a) val_used: C10-style and C16 (30 loads in a search loop); n == the audit's track_load count
    man_sel = support.default_manifest(selection=("norisring",))
    s10, r10 = run(copy, nc, res, "r16_c10", "c10", manifest=support.default_manifest(selection=("norisring", "ims")))
    s16, r16 = run(copy, nc, res, "r16_c16", "c16", manifest=man_sel)
    for name, s, recs, want in (("r16_c10", s10, r10, 4), ("r16_c16", s16, r16, 30)):
        loads = [r for r in recs if r.get("event") == "track_load" and r["track"] in ("norisring", "ims")]
        assert len(loads) == want and s["val_used"] == want, (name, len(loads), s["val_used"])
        row = row_for(copy, res, name)
        assert row["status"] == "clean" and row["val_used"] == want
        n += 3
    assert s16["val_used"] > s10["val_used"]                       # "n large" lets the verifier judge the search loop
    doc = {"test_tracks": sorted(TEST_SET), "track_labels": {t: lb.track_label(t) for t in sorted(TEST_SET)},
           "invalid": False, "unfrozen": True, "generated_utc": "x", "ruler_sha256": "0" * 64,
           "ruler_status": "UNFROZEN", "env_fingerprint": None, "rows": [row_for(copy, res, "r16_c16")]}
    lb.rank_generalist(doc["rows"])
    text = lb.render_generalist(doc)
    assert "val_used" in text and "| 30 |" in text                  # the count is on the board
    # an undeclared validation track -> undeclared_track
    su, _ = run(copy, nc, res, "r16_c9v", "c9v")
    assert su["status"] == "flagged:undeclared_track"
    assert row_for(copy, res, "r16_c9v")["status"] == "flagged:undeclared_track"
    # (b) seed ranges
    cases = [("r16_ok", README_OK, True, "clean"), ("r16_overlap", README_OVERLAP, True, "flagged:seed_overlap"),
             ("r16_nosection", README_NOSECTION, True, "flagged:seed_range_missing"),
             ("r16_noreadme", None, True, "flagged:seed_range_missing"),
             ("r16_notneeded", None, False, "clean")]
    for name, readme, off, status in cases:
        run(copy, nc, res, name, "c0", manifest=support.default_manifest(offmodel=off))
        if readme is not None:
            (support.method_dir(copy, name) / "README.md").write_text(readme, encoding="utf-8")
        row = row_for(copy, res, name)
        assert row["status"] == status, (name, row["status"], row["flags"])
        assert ("offmodel_ranges" in row) and (row["offmodel_ranges"] == ("declared" if off else None))
        if status != "clean":
            assert status.split(":")[1] in row["flags"]
        n += 3
    # (c) official off-model scoring with injected seeds that meet the tuning range -> warning seed_overlap
    cfg = {}
    for name in ("r16_inj_hit", "r16_inj_free"):
        support.install_drive(copy, name, cfg, manifest=support.default_manifest(offmodel=True))
        (support.method_dir(copy, name) / "README.md").write_text(README_OK, encoding="utf-8")
    for name, seeds, want in (("r16_inj_hit", [5, 7], True), ("r16_inj_free", [5000, 5001], False)):
        sf = tmp_path / f"{name}.json"
        sf.write_text(json.dumps({"disturbance": seeds}))
        pr = support.entry(copy, "ruler_v2.score", "--method", name, "--track", "norisring", "--disturb", "2",
                           "--seeds-file", sf, "--results-dir", res, numba_cache=nc)
        assert pr.returncode == 0, pr.stderr[-1500:]
        rec = json.loads(Path(pr.stdout.split("JSON ")[1].strip()).read_text())
        assert ("seed_overlap" in rec["warnings"]) == want, (name, rec["warnings"])
        assert [r["seed"] for r in rec["disturbance"]["runs"]] == seeds
        n += 2
    # (d) the verifier checklist carries the two items
    ver = (Path(lb.__file__).resolve().parent / "VERIFIER.md").read_text(encoding="utf-8")
    assert "驗證組分數是否流入梯度、搜尋或參數擬合" in ver
    assert "README 的已用種子範圍與實際使用是否一致" in ver
    loops(n)
    assert n >= len(cases)
