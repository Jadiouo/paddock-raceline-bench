"""Validity checks of studies/train_coverage/PLAN.md ("Validity checks").  The coverage numbers count only if these pass.

    python -B studies/train_coverage/validity_check.py                    every check that can be made with the files present (summarize.py runs the same functions)
    python -B studies/train_coverage/validity_check.py --selftest         the comparison functions on invented rows (no run file is read)
    python -B studies/train_coverage/validity_check.py --smoke DIR --seed S --only a,b     test of the code path: compares the rows of a replay made with --only-tracks (no coverage number is printed)

V1  The replay of every seed equals the stored training run, round by round and track by track: `episodes`, `terminated`, `ctrl_steps`, `progress_m` of all 484 names (with the
    mirrored twins) in the 9 rows of `train_log.jsonl`, equal as stored (float equality of the values in the files), against `studies/rg2_eval/run/v_w8*` (the paper's runs) and
    against `studies/consistent_rate/run/armA_s*` (which saved the networks); also the arguments, track lists, shares and plan hashes of `config.json`.
V2  The number of samples of every round (`samples`, and `new` from round 1) equals the stored one.  And for every auxiliary track and stage the number of recorded positions is
    consistent with the stored `ctrl_steps`: one sample per policy step of 5 control steps, so ctrl_steps / 5 <= samples <= (ctrl_steps + 4 * episodes) / 5.
V3  `studies/aux_eval/run/eval_aux_alone.json`: 103, 108 and 75 of the 234 tracks completed by runs 0, 1, 2, no error row, the 234 names of the replay; and the network of that file is
    the version of the plan (dagger5, dagger8, dagger2): its weights equal the stored `ckpt_<tag>.npz`.
V4  The plan, the code and what they import or read were committed and pushed, and unchanged, when the run was started (`run/preflight.json`, written by `run.sh`) and now.
R   The replay of every seed ended with exit 0, nine log rows, no FAILED.txt; the bin counts are complete (a count array of floor(L / 10 m) bins for every auxiliary name and every
    stage with episodes, summing to the recorded samples, L equal to `length_m` of the track's `meta.json`); and the timing of the record: for every job (checked in the worker, summed
    here per stage and track) the number of recorded positions equals the number of samples the job added to the data set, and the metres between the first and the last sample of
    each episode account for the job's `progress_m` to within 10 m per episode.  (In the worker every position is also compared, exactly, with the position of the observation
    that is appended to the data set in the same step.)
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import coverage_lib as CL

FIELDS = ("episodes", "terminated", "ctrl_steps", "progress_m")
EXPECT_COMPLETE = {0: 103, 1: 108, 2: 75}
SCOPE = ["studies/train_coverage", "methods/G", "ruler", "ruler_v2", "ruler_v3", "harness", "harness_v2", "harness_v3", "params_v2", "data_v2",
         "data_aux/tracks", "data_aux/teacher_plans", "data_aux/teacher/train_set.json",
         "studies/consistent_rate/run/armA_s0", "studies/consistent_rate/run/armA_s1", "studies/consistent_rate/run/armA_s2",
         "studies/rg2_eval/run/v_w8", "studies/rg2_eval/run/v_w8_s1", "studies/rg2_eval/run/v_w8_s2",
         "studies/aux_eval/run/eval_aux_alone.json", "studies/difficulty/tables/track_level.csv"]
EXCLUDE = ":!studies/train_coverage/run"


def jl(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


# ---------------------------------------------------------------------------------------------- comparisons (pure functions, tested in --selftest)
def compare_rows(rep, ref, names=None):
    """rep, ref: lists of log rows (dicts with stage, round, teacher_stats).  Returns (n_rows, n_cells, mismatches).  Every name of either row is compared (or `names` only);
    a name missing on one side is a mismatch."""
    bad, cells = [], 0
    if len(rep) != len(ref):
        bad.append(f"{len(rep)} rows against {len(ref)}")
    for i, (r, s) in enumerate(zip(rep, ref)):
        if (r.get("stage"), r.get("round")) != (s.get("stage"), s.get("round")):
            bad.append(f"row {i}: stage/round {r.get('stage'), r.get('round')} against {s.get('stage'), s.get('round')}")
        a, b = r["teacher_stats"], s["teacher_stats"]
        keys = set(a) | set(b) if names is None else set(names)
        for k in sorted(keys):
            if k not in a or k not in b:
                bad.append(f"row {i}: {k} only in the {'replay' if k in a else 'stored log'}")
                continue
            for f in FIELDS:
                cells += 1
                if a[k][f] != b[k][f]:
                    bad.append(f"row {i} {k} {f}: {a[k][f]!r} against {b[k][f]!r}")
    return len(rep), cells, bad


def compare_samples(rep, ref):
    """`samples` of every row and `new` of the rows that have it, equal.  Returns the list of mismatches."""
    bad = []
    for i, (r, s) in enumerate(zip(rep, ref)):
        if r["samples"] != s["samples"]:
            bad.append(f"row {i}: samples {r['samples']} against {s['samples']}")
        if r.get("new") != s.get("new"):
            bad.append(f"row {i}: new {r.get('new')} against {s.get('new')}")
    if len(rep) != len(ref):
        bad.append(f"{len(rep)} rows against {len(ref)}")
    return bad


def sample_bounds(n_samples, rows, aux_names):
    """For every auxiliary name and stage group: ctrl_steps / 5 <= recorded samples <= (ctrl_steps + 4 * episodes) / 5.  n_samples: {"stage|name": n}; rows: log rows
    (row 0 = behaviour cloning, both noise levels together; row k = round k).  Returns the list of violations."""
    bad = []
    for i, row in enumerate(rows):
        stages = ["bc0", "bc1"] if i == 0 else [f"dagger{i}"]
        for name in aux_names:
            st = row["teacher_stats"].get(name, {"episodes": 0, "ctrl_steps": 0})
            n = sum(n_samples.get(f"{s}|{name}", 0) for s in stages)
            lo, hi = st["ctrl_steps"] / 5.0, (st["ctrl_steps"] + 4 * st["episodes"]) / 5.0
            if not lo <= n <= hi:
                bad.append(f"row {i} {name}: {n} samples, ctrl_steps {st['ctrl_steps']}, episodes {st['episodes']}")
    return bad


def timing_violations(timing, gap_per_episode=CL.GAP_M_PER_EPISODE):
    """timing: {"stage|name": [recorded positions, samples added to the data set, progress gap in m, episodes]} summed over the jobs of the key.  A violation: the number of
    positions differs from the number of samples the jobs added, or |progress_m - sum of (last - first position of an episode)| exceeds gap_per_episode per episode."""
    bad = []
    for k, (n, n_x, gap, eps) in sorted(timing.items()):
        if n != n_x:
            bad.append(f"{k}: {n} positions, {n_x} samples")
        elif not abs(gap) <= gap_per_episode * eps:
            bad.append(f"{k}: progress gap {gap:.1f} m in {eps} episodes")
    return bad


def compare_config(rep, ref):
    """config.json of the replay against that of the stored run: everything except the output folder, the number of workers and the provenance."""
    a, b = json.loads(json.dumps(rep)), json.loads(json.dumps(ref))
    for d in (a, b):
        for k in ("out", "workers"):
            d["args"].pop(k, None)
        d.pop("provenance", None)
    return [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


# ---------------------------------------------------------------------------------------------- loading
def run_paths(run, s):
    return Path(run) / f"replay_s{s}"


def load_replay(run, s):
    d = run_paths(run, s)
    if not (d / "train_log.jsonl").exists():
        return None
    return {"dir": d, "rows": jl(d / "train_log.jsonl"), "cfg": json.loads((d / "config.json").read_text()),
            "meta": json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else None,
            "exit": (d / "exit.txt").read_text().strip() if (d / "exit.txt").exists() else "missing"}


AUX_NAME = re.compile(r"^(osm_[0-9]+|gen_[0-9]{3})(@m)?$")


def aux_names_of(rows):
    """Every auxiliary name (with the mirrored twins) that has an entry in some row of the log."""
    return sorted({k for r in rows for k in r["teacher_stats"] if AUX_NAME.match(k)})


# ---------------------------------------------------------------------------------------------- the checks
def check_V1(run):
    rows, ok, ran = [], True, False
    for s in CL.SEEDS:
        rp = load_replay(run, s)
        if rp is None:
            rows.append((f"seed {s}", "replay not found"))
            continue
        ran = True
        for label, path in (("the paper's run", CL.ORIGINAL_RUN[s]), ("the run that saved the networks", CL.CKPT_RUN[s])):
            ref = jl(ROOT / path / "train_log.jsonl")
            n_rows, cells, bad = compare_rows(rp["rows"], ref)
            rows.append((f"seed {s}: teacher_stats vs {label} ({path})", f"{'identical' if not bad else 'DIFFERENT'}: {n_rows} rows, {cells} values compared" + (f"; first: {bad[:3]}" if bad else "")))
            ok &= not bad
        cfg_bad = compare_config(rp["cfg"], json.loads((ROOT / CL.CKPT_RUN[s] / "config.json").read_text()))
        rows.append((f"seed {s}: config.json vs the run that saved the networks (arguments, track lists, shares, plan hashes)", "identical" if not cfg_bad else f"DIFFERENT in {cfg_bad}"))
        ok &= not cfg_bad
        m = json.loads((ROOT / CL.CKPT_RUN[s] / "driver_meta.json").read_text())["method_sha256"]
        rows.append((f"seed {s}: method_sha256 of methods/G (information only; the behaviour is what is compared)", "equal to the run that saved the networks" if rp["meta"] and rp["meta"]["method_sha256"] == m else "different"))
    return (rows, bool(ok)) if ran else (rows, None)


def check_V2(run):
    rows, ok, ran = [], True, False
    for s in CL.SEEDS:
        rp = load_replay(run, s)
        if rp is None:
            rows.append((f"seed {s}", "replay not found"))
            continue
        ran = True
        for label, path in (("the paper's run", CL.ORIGINAL_RUN[s]), ("the run that saved the networks", CL.CKPT_RUN[s])):
            bad = compare_samples(rp["rows"], jl(ROOT / path / "train_log.jsonl"))
            rows.append((f"seed {s}: samples and new samples per round vs {label}", f"{'identical' if not bad else 'DIFFERENT'} (after the last round {rp['rows'][-1]['samples']})" + (f"; {bad[:3]}" if bad else "")))
            ok &= not bad
        if rp["meta"] is None:
            rows.append((f"seed {s}: recorded positions vs ctrl_steps", "NO meta.json"))
            ok = False
            continue
        bad = sample_bounds(rp["meta"]["n_samples"], rp["rows"], aux_names_of(rp["rows"]))
        rows.append((f"seed {s}: recorded samples of every auxiliary track and stage within [ctrl_steps / 5, (ctrl_steps + 4 episodes) / 5]", "yes" if not bad else f"NO: {bad[:3]}"))
        ok &= not bad
    return (rows, bool(ok)) if ran else (rows, None)


def check_V3(run):
    rows, ok = [], True
    f = ROOT / "studies/aux_eval/run/eval_aux_alone.json"
    if not f.exists():
        return [("eval_aux_alone.json", "NOT FOUND")], False
    d = json.loads(f.read_text())
    usable = sorted(json.loads((ROOT / "data_aux/teacher/train_set.json").read_text())["usable"])
    for s in CL.SEEDS:
        r = [x for x in d["students"] if x["kind"] == f"s{s}" and x["group"] == "AUX-TRAINED"]
        n_ok = sum(int(x["valid"]) for x in r)
        n_err = sum(1 for x in d["students"] if x.get("error"))              # every row of the file, not only the group used
        names_ok = sorted(x["track"] for x in r) == usable
        good = n_ok == EXPECT_COMPLETE[s] and len(r) == CL.N_AUX and n_err == 0 and names_ok
        rows.append((f"seed {s}: aux_eval, AUX-TRAINED completed (plan: {EXPECT_COMPLETE[s]} of {CL.N_AUX}), error rows, names = train_set.json", f"{n_ok} of {len(r)}, {n_err} error rows, names {'equal' if names_ok else 'DIFFERENT'}"))
        ok &= good
        w = d["weights"].get(f"s{s}")
        pa = np.load(ROOT / CL.ORIGINAL_RUN[s] / "policy_alone.npz")
        ck = np.load(ROOT / CL.CKPT_RUN[s] / f"ckpt_{CL.CHOSEN[s]}.npz")
        same = all(np.array_equal(pa[k], ck[k]) for k in ("W0", "b0", "W1", "b1", "W2", "b2"))
        tag_ok = w == f"{CL.ORIGINAL_RUN[s]}/policy_alone.npz"
        rows.append((f"seed {s}: the network of aux_eval is policy_alone.npz of the paper's run, and equals {CL.CHOSEN[s]} of the run that saved the networks", "yes" if same and tag_ok else f"NO (weights equal {same}, path {w})"))
        ok &= bool(same and tag_ok)
    for s in CL.SEEDS:
        rp = load_replay(run, s)
        if rp and rp["meta"]:
            base = sorted({CL.base_name(n) for n in aux_names_of(rp["rows"])})
            eq = base == usable
            rows.append((f"seed {s}: the {len(base)} auxiliary tracks of the replay equal the 234 of train_set.json", "yes" if eq else "NO"))
            ok &= eq
    return rows, bool(ok)


def check_V4(run):
    f = Path(run) / "preflight.json"
    if not f.exists():
        return [("run/preflight.json", "NOT FOUND (the run was not started by run.sh)")], False
    p = json.loads(f.read_text())
    rows = [("preflight at the start", f"passed={p.get('passed')}, HEAD {str(p.get('head'))[:12]}, PLAN.md last changed in {str(p.get('plan_commit'))[:12]}")]
    ok = bool(p.get("passed"))
    st = subprocess.run(["git", "status", "--porcelain", "--"] + SCOPE + [EXCLUDE], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    df = subprocess.run(["git", "diff", "--quiet", str(p.get("head")), "--"] + SCOPE + [EXCLUDE], cwd=ROOT).returncode
    rows.append(("no uncommitted change in the plan, the code, the data and the stored results read, now", "yes" if not st else f"NO: {st.splitlines()[:3]}"))
    rows.append(("those files are unchanged since the commit that was on the remote at the start", "yes" if df == 0 else "NO"))
    ok &= not st and df == 0
    return rows, bool(ok)


def check_R(run):
    rows, ok, ran = [], True, False
    for s in CL.SEEDS:
        rp = load_replay(run, s)
        if rp is None:
            rows.append((f"seed {s}", "replay not found"))
            continue
        ran = True
        d = rp["dir"]
        fin = rp["exit"] == "exit 0" and len(rp["rows"]) == 9 and not (d / "FAILED.txt").exists() and (d / "bin_counts.npz").exists() and rp["meta"] is not None
        rows.append((f"seed {s}: exit 0, 9 log rows, no FAILED.txt, bin counts and meta.json", "yes" if fin else f"NO ({rp['exit']}, {len(rp['rows'])} rows)"))
        ok &= fin
        if not fin:
            continue
        z = np.load(d / "bin_counts.npz")
        meta = rp["meta"]
        bad = []
        for key in z.files:
            name = key.split("|")[1]
            L = meta["lengths"].get(name)
            tm = json.loads((ROOT / "data_aux/tracks" / CL.base_name(name) / "meta.json").read_text())["length_m"]
            if L is None or abs(L - float(tm)) > 1e-6 or len(z[key]) != CL.n_bins(L) or int(z[key].sum()) != meta["n_samples"][key]:
                bad.append(key)
        tbad = timing_violations(meta.get("timing", {}))
        rows.append((f"seed {s}: recorded positions = samples added to the data set, job by job (all {len(meta.get('timing', {}))} stage-track keys), and the metres between first and last sample of an episode account for progress_m (at most {CL.GAP_M_PER_EPISODE:.0f} m per episode)",
                     "yes" if not tbad and set(meta.get("timing", {})) == set(z.files) else f"NO ({tbad[:3]})"))
        ok &= not tbad and set(meta.get("timing", {})) == set(z.files)
        stages = {k.split("|")[0] for k in z.files}
        names = {k.split("|")[1] for k in z.files}
        full = stages == set(CL.STAGES) and len(names) == 2 * CL.N_AUX
        rows.append((f"seed {s}: count arrays ({len(z.files)}): n_bins = floor(L / 10 m), L = length_m of meta.json, sum = recorded samples; all 10 stages, {2 * CL.N_AUX} names", "yes" if not bad and full else f"NO ({bad[:3]}, stages {len(stages)}, names {len(names)})"))
        ok &= not bad and full
    return (rows, bool(ok)) if ran else (rows, None)


def all_checks(run):
    return {"V1": check_V1(run), "V2": check_V2(run), "V3": check_V3(run), "V4": check_V4(run), "R": check_R(run)}


# ---------------------------------------------------------------------------------------------- smoke test of the code path
def smoke(dirname, seed, only):
    d = Path(dirname)
    rep = jl(d / "train_log.jsonl")
    ref = jl(ROOT / CL.ORIGINAL_RUN[seed] / "train_log.jsonl")[:len(rep)]
    arm = jl(ROOT / CL.CKPT_RUN[seed] / "train_log.jsonl")[:len(rep)]
    names = [n for t in only for n in (t, t + "@m")]
    ok = True
    for label, r in (("the paper's run", ref), ("the run that saved the networks", arm)):
        n_rows, cells, bad = compare_rows(rep, r, names)
        print(f"V1 on {names} in {n_rows} row(s) vs {label}: {'identical' if not bad else 'DIFFERENT'} ({cells} values compared)" + (f" {bad[:3]}" if bad else ""))
        ok &= not bad
    z = np.load(d / "bin_counts.npz")
    meta = json.loads((d / "meta.json").read_text())
    stages = sorted({k.split("|")[0] for k in z.files})
    got = sorted({k.split("|")[1] for k in z.files})
    print(f"count arrays written for stages {stages} and names {got}: {'as expected' if got == sorted(names) else 'NOT as expected'}")
    ok &= got == sorted(names)
    tbad = timing_violations(meta.get("timing", {}))
    print(f"timing of the record (positions = samples added; progress gap within 10 m per episode): {'yes' if not tbad and meta.get('timing') else 'NO ' + str(tbad[:3])}")
    ok &= not tbad and bool(meta.get("timing"))
    bad = sample_bounds(meta["n_samples"], rep, names)
    print(f"recorded samples within [ctrl_steps / 5, (ctrl_steps + 4 episodes) / 5] for these names: {'yes' if not bad else 'NO ' + str(bad[:3])}")
    ok &= not bad
    shape_ok = all(len(z[k]) == CL.n_bins(meta["lengths"][k.split("|")[1]]) and int(z[k].sum()) == meta["n_samples"][k] for k in z.files)
    print("count arrays: length floor(L / 10 m) and sum = recorded samples:", "yes" if shape_ok else "NO")
    ok &= shape_ok
    return 0 if ok else 1


# ---------------------------------------------------------------------------------------------- selftest
def selftest():
    ok = True

    def chk(name, got, want):
        nonlocal ok
        ok &= got == want
        print(f"{'ok  ' if got == want else 'FAIL'} {name}: expected {want}, got {got}")

    def row(stage, rnd, **tr):
        return {"stage": stage, "round": rnd, "samples": 100, "new": 10, "teacher_stats": {k: dict(zip(FIELDS, v)) for k, v in tr.items()}}
    a = [row("bc", None, x=(4, 1, 1000, 123.456), **{"x@m": (5, 0, 900, 99.5)}), row("dagger", 1, x=(4, 0, 800, 50.0), **{"x@m": (5, 0, 700, 60.0)})]
    b = json.loads(json.dumps(a))
    chk("identical rows", compare_rows(a, b)[2], [])
    chk("number of values compared: 2 rows x 2 names x 4 fields", compare_rows(a, b)[1], 16)
    b[1]["teacher_stats"]["x"]["progress_m"] = 50.00000000000001
    chk("a float that differs in the last digit is a mismatch", len(compare_rows(a, b)[2]), 1)
    b = json.loads(json.dumps(a))
    del b[0]["teacher_stats"]["x@m"]
    chk("a name missing in one log is a mismatch", len(compare_rows(a, b)[2]), 1)
    chk("the `names` argument restricts the comparison", compare_rows(a, b, ["x"])[2], [])
    chk("a missing row is a mismatch", len(compare_rows(a, a[:1])[2]) >= 1, True)
    c = json.loads(json.dumps(a))
    c[1]["samples"] += 1
    chk("samples differ", len(compare_samples(a, c)), 1)
    c = json.loads(json.dumps(a))
    c[1]["new"] += 1
    chk("new samples differ", len(compare_samples(a, c)), 1)
    chk("samples and new equal", compare_samples(a, json.loads(json.dumps(a))), [])
    # sample bounds: x, episodes 4, ctrl_steps 1000 in the first row -> samples between 200 and 203.2 (bc0 + bc1 together)
    chk("bounds: inside", sample_bounds({"bc0|x": 100, "bc1|x": 101, "dagger1|x": 160}, a[:1] + [a[1]], ["x"]), [])
    chk("bounds: one sample too few in row 0", len(sample_bounds({"bc0|x": 100, "bc1|x": 99, "dagger1|x": 160}, a, ["x"])), 1)
    chk("bounds: four samples too many in row 1 (4 episodes, 800 steps: 160 to 163.2)", len(sample_bounds({"bc0|x": 100, "bc1|x": 100, "dagger1|x": 164}, a, ["x"])), 1)
    chk("bounds: a name with no entry in a row has to have no samples", sample_bounds({"bc0|y": 0}, a, ["y"]), [])
    chk("timing: positions equal samples, gap within 10 m per episode", timing_violations({"bc0|x": [100, 100, 8.0, 2]}), [])
    chk("timing: one position too few", len(timing_violations({"bc0|x": [99, 100, 8.0, 2]})), 1)
    chk("timing: a gap of 21 m in 2 episodes", len(timing_violations({"bc0|x": [100, 100, 21.0, 2]})), 1)
    chk("timing: a negative gap of -21 m in 2 episodes", len(timing_violations({"bc0|x": [100, 100, -21.0, 2]})), 1)
    chk("timing: nan gap", len(timing_violations({"bc0|x": [100, 100, float("nan"), 2]})), 1)
    cfg = {"args": {"out": "a", "workers": 3, "seed": 0}, "provenance": {"commit": "x"}, "teacher_tracks": ["t"], "n_aux": 234}
    chk("config: out, workers and provenance may differ", compare_config(cfg, {**cfg, "args": {"out": "b", "workers": 4, "seed": 0}, "provenance": {"commit": "y"}}), [])
    chk("config: another seed or track list is found", compare_config(cfg, {**cfg, "args": {"out": "a", "workers": 3, "seed": 1}, "teacher_tracks": ["u"]}), ["args", "teacher_tracks"])
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--smoke", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.smoke:
        return smoke(a.smoke, a.seed, a.only.split(","))
    res = all_checks(Path(a.run_dir))
    bad = False
    for k, (rows, ok) in res.items():
        print(f"[{k}] {'passed' if ok else 'not run' if ok is None else 'NOT passed'}")
        for r in rows:
            print("   ", " | ".join(str(x) for x in r))
        bad |= ok is not True
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
