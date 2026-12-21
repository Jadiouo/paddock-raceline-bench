"""V2-R5 (zero-shot evaluation rules), V2-R6 (practice protocol), V2-R8 (off-model seeds: secrecy and
reproducibility), V2-R12 (compute rules).  Real subprocess scorings on temporary repo copies; the scorer's test
hooks (cpu_limit_s, twall_s, off_cpu_budget_s, off_seeds) are the SDD-sanctioned way to scale constants down."""
import ast
import json
import re
from pathlib import Path

import pytest

from ruler_v3.tests import tolerances
from ruler_v3.tests.canaries import support
from ruler_v3.tests.canaries.support import lb_run, numba_cache, repo_copy, repo_copy_k2   # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[2]
TEST_TRACKS = tuple(sorted(support.TEST_TRACKS))
N_FAR = 0.2                 # |n_start| (m) that is clearly on one side of the 0.05 m gate of the canary controllers


def load_record(stdout):
    m = re.search(r"^JSON (.+)$", stdout, flags=re.M)
    assert m, stdout
    return Path(m.group(1)), json.loads(Path(m.group(1)).read_text())


def cli(copy, nc, *args, results=None):
    a = [*args]
    if results is not None:
        a += ["--results-dir", str(results)]
    return support.entry(copy, "ruler_v3.score", *a, numba_cache=nc)


def sidecar(path, kind):
    """bytes of <run-id>.<kind>.json next to the run record <run-id>.json"""
    return path.with_name(path.stem + "." + kind + ".json").read_bytes()


def module_constants(path):
    """{NAME: literal} of the top-level `NAME = <literal>` assignments (static read, nothing is imported)."""
    out = {}
    for node in ast.parse(Path(path).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return out


def log_texts(results, method, track):
    d = Path(results) / "logs" / method / track
    return {p.name: p.read_text(errors="replace") for p in sorted(d.glob("*.stderr.log"))}


# ====================================================================== V2-R5
def test_V2_R5_generalist_fresh_process_start_isolation_cpu_and_wall(lb_run, repo_copy, numba_cache, tmp_path, loops):
    n = 0
    assert lb_run["rc"] == 0, lb_run["stderr"][-1500:]
    res, copy = lb_run["results"], lb_run["copy"]
    doc = lb_run["doc"]
    # ---- (a) a NEW controller process for every test track (and every run): pids distinct, one track per process
    seen_pids = []
    for track in TEST_TRACKS:
        logs = log_texts(res, "pidprobe", track)
        assert logs, track
        std = [t for name, t in logs.items() if ".std." in name]
        assert len(std) == 1
        rec_paths = sorted((res / "runs" / "pidprobe" / track).glob("*.json"))
        rec_paths = [p for p in rec_paths if not p.name.endswith((".standard.json", ".runs.json"))]
        assert len(rec_paths) == 1
        rec = json.loads(rec_paths[0].read_text())
        pid_lines = support.stderr_tags(std[0], "PID")
        assert len(pid_lines) == 1 and pid_lines[0]["track"] == track          # this process handled this track only
        assert pid_lines[0]["pid"] == rec["resources"]["pid"]                  # and it is the one the scorer metered
        for name, text in logs.items():                                        # every off-model run likewise
            if ".ref." in name:                                                # the T_ref run is the reference controller
                continue
            lines = support.stderr_tags(text, "PID")
            assert len(lines) == 1 and lines[0]["track"] == track, (name, lines)
            seen_pids.append(lines[0]["pid"])
            n += 2
        # ---- (e) policy.py receives --track and nothing else (no training flag)
        probe = support.stderr_tags(std[0], "PROBE")[0]
        assert probe["argv"][1:] == ["--track", track] and len(probe["argv"]) == 3
        # ---- (b) start isolation in generalist evaluation
        paths = [str(Path(q).resolve()) if q else str(Path.cwd()) for q in probe["sys_path"]]
        bad = [str(copy), str(copy / "ruler_v3"), str(copy / "harness_v3")]
        assert not [q for q in paths if q in bad or q.startswith(bad[1] + "/") or q.startswith(bad[2] + "/")], paths
        assert probe["import_plain_ruler_v3"] == "ImportError" and probe["import_plain_harness_v3"] == "ImportError"
        assert probe["import_root_ruler_v3"] == "ImportError" and probe["import_root_harness_v3"] == "ImportError"
        n += 4
    assert len(seen_pids) == len(set(seen_pids)) and len(seen_pids) >= 4
    rows = {r["method"]: r for r in doc["rows"]}
    assert rows["pidprobe"]["n_valid"] == 4                    # the isolated controller (params/data via RACELINE_ROOT) drives
    assert rows["reference"]["n_valid"] == 4                   # the v1-style reference (imports ruler_v3) runs in standard mode
    # standard (non generalist) mode is NOT isolated: the same probe, started by the standard scorer, can import
    support.install_drive(repo_copy, "probe_std", {"probe": True})
    pr = cli(repo_copy, numba_cache, "--method", "probe_std", "--track", "norisring", "--disturb", "0",
             results=tmp_path / "res_std")
    assert pr.returncode == 0, pr.stderr[-1500:]
    _, rec = load_record(pr.stdout)
    std_logs = log_texts(tmp_path / "res_std", "probe_std", "norisring")
    probe = support.stderr_tags(next(iter(std_logs.values())), "PROBE")[0]
    assert probe["import_root_ruler_v3"] == "ok" and probe["import_root_harness_v3"] == "ok"
    assert rec["standard"]["valid"] is True
    # ---- (c) constants by static read; the reference controller's CPU; metering of children and threads
    lim = module_constants(ROOT / "harness_v3" / "limits.py")
    assert lim["THR_CPU_GEN"] == tolerances.THR_CPU_GEN and lim["THR_TWALL_GEN"] == tolerances.THR_TWALL_GEN
    for track in TEST_TRACKS:
        for p in (res / "runs" / "reference" / track).glob("*.json"):
            if p.name.endswith((".standard.json", ".runs.json")):
                continue
            ref = json.loads(p.read_text())
            assert ref["resources"]["cpu_time_s"] > 0
            assert ref["resources"]["cpu_time_s"] < tolerances.THR_CPU_GEN / 10
            n += 2
    busy, text, _ = support.drive_score(repo_copy, numba_cache, tmp_path / "busy", "busy", "norisring", 0,
                                        {"busy": {"threads": 2, "child": True}}, generalist=True, cpu_limit_s=2.0,
                                        with_t_ref=False)
    assert "cpu_budget" in busy["flags"]
    assert busy["standard"]["valid"] is False and busy["standard"]["reason"] == "cpu_budget"
    reports = support.stderr_tags(text, "CPU")
    assert len(reports) > 0
    independent = reports[-1]["self"] + reports[-1]["child"]               # the canary's own readings (a lower bound)
    recorded = busy["resources"]["cpu_time_s"]
    assert reports[-1]["child"] > 0 and independent > 0
    assert recorded >= tolerances.THR_CPU_METER_FRAC * independent, f"recorded={recorded} independent={independent}"                                  # recorded >= 95 % of the independent value (SDD V2-R5(c))
    assert recorded > reports[-1]["self"]                                  # the child process is in the meter
    assert recorded >= 2                                                   # and the cap was really reached
    # ---- (d) wall limit: a canary that sleeps every step -> timeout_total at the (reduced) THR-TWALL-GEN
    slow, _, _ = support.drive_score(repo_copy, numba_cache, tmp_path / "slow", "sleeper", "norisring", 0,
                                     {"sleep_step": 0.4}, generalist=True, twall_s=5.0, with_t_ref=False)
    assert slow["standard"]["valid"] is False and slow["standard"]["reason"] == "timeout_total"
    loops(n)


# ====================================================================== V2-R6
def practice_cli(copy, nc, res, method, track, n_laps):
    pr = cli(copy, nc, "--method", method, "--track", track, "--practice", n_laps, results=res)
    assert pr.returncode == 0, pr.stderr[-1500:]
    path, rec = load_record(pr.stdout)
    return path, rec, pr


def test_V2_R6_practice_protocol_same_run_and_gain(repo_copy, numba_cache, tmp_path, loops):
    copy, nc, res = repo_copy, numba_cache, tmp_path / "res"
    n = 0
    from ruler_v3 import sim as simmod, track as trk
    # the run length and the time limit scale with the number of laps
    t = trk.load_track("norisring")
    for laps in (2, 3, 5):
        assert simmod.Simulator(t, laps=laps).tlim == trk.time_limit_s(t) * laps / 2
        n += 1
    cfg = {"pid_log": True, "lap_pid": True}
    support.install_drive(copy, "stateless", cfg)
    support.install_drive(copy, "learner", {**cfg, "learn": {"lap": 3, "a_lat": 10.5}})
    support.install_drive(copy, "crawler", {"speed_scale": 0.25})
    # reference scoring (standard, K = 0) and practice runs N = 0, 1, 3
    pr = cli(copy, nc, "--method", "stateless", "--track", "norisring", "--disturb", "0", results=res)
    assert pr.returncode == 0, pr.stderr[-1500:]
    _, std = load_record(pr.stdout)
    recs = {}
    for k in (0, 1, 3):
        path, rec, _ = practice_cli(copy, nc, res, "stateless", "norisring", k)
        recs[k] = (path, rec)
        lt = rec["practice"]["lap_times"]
        assert rec["practice"]["N"] == k and len(lt) == k + 1                       # lap_times[2 .. N+2]
        assert rec["practice"]["gain_N"] == lt[0] - min(lt) and rec["practice"]["gain_N"] >= 0
        assert rec["standard"]["valid"] is True
        n += 3
    # (a) the first two laps are the standard scoring's, bit for bit (same run, a prefix)
    for k in (0, 3):
        r = recs[k][1]
        assert r["standard"]["lap2"] == std["standard"]["lap2"]
        assert r["standard"]["t_cross"][:2] == std["standard"]["t_cross"][:2]
        res_k, res_std = r["standard"]["resampled"], std["standard"]["resampled"]
        assert set(res_k) == set(res_std)
        for col in res_std:
            if k == 0:
                assert res_k[col] == res_std[col], col                           # N = 0 is the standard run
            elif isinstance(res_std[col], list):
                # N = 3: the 1 m channels agree everywhere except the very last grid point (s = floor(L)), whose
                # interpolation interval straddles the finish step of the standard run (the longer log goes on)
                assert res_k[col][:-1] == res_std[col][:-1], col
        assert r["practice"]["lap_times"][0] == std["standard"]["lap2"]
        n += 4
    assert recs[0][1]["practice"]["gain_N"] == 0
    # (b) ONE controller process for the whole run: a single init line, the same pid at every lap start
    rec3 = recs[3][1]
    text = log_texts(res, "stateless", "norisring")[f"{rec3['run_id']}.std.stderr.log"]
    pids = support.stderr_tags(text, "PID")
    laps = support.stderr_tags(text, "LAP")
    assert len(pids) == 1 and [x["lap"] for x in laps] == [2, 3, 4, 5]
    assert {x["pid"] for x in laps} == {pids[0]["pid"]} and pids[0]["pid"] == rec3["resources"]["pid"]
    # (c) a stateless controller gains nothing; (c') (r6) max_{k=2..N+1} |lap_{k+1} - lap_k| <= TOL-R-EPS / 5, written as
    # 5 * max |diff| <= TOL-R-EPS (the same quantity as G-CAL's E = 5 x max |lap_k - lap_{k-1}|; multiplication on the measured side)
    lt = rec3["practice"]["lap_times"]
    assert rec3["practice"]["gain_N"] <= tolerances.TOL_R_EPS
    diffs = [abs(b - a) for a, b in zip(lt, lt[1:])]
    assert len(diffs) == 3
    assert 5 * max(diffs) <= tolerances.TOL_R_EPS, diffs
    # (d) a controller that learns after lap 2: the gain is real, all N + 2 laps valid
    _, rl, _ = practice_cli(copy, nc, res, "learner", "norisring", 3)
    assert rl["standard"]["valid"] is True and len(rl["practice"]["lap_times"]) == 4
    assert rl["practice"]["lap_times"][0] == std["standard"]["lap2"]               # laps 1-2 unchanged
    assert rl["practice"]["gain_N"] > tolerances.TOL_R_EPS
    # (e) determinism: a repeat is bit-identical
    p2, r2, _ = practice_cli(copy, nc, res, "stateless", "norisring", 3)
    assert sidecar(recs[3][0], "standard") == sidecar(p2, "standard")
    assert r2["practice"] == rec3["practice"]
    # (f) --practice with the perturbed scorings is refused (exit 2)
    for extra in (("--disturb", "2"), ("--offmodel",), ("--disturb", "0")):
        pr = cli(copy, nc, "--method", "stateless", "--track", "norisring", "--practice", "3", *extra, results=res)
        assert pr.returncode == 2, (extra, pr.returncode, pr.stdout)
        n += 1
    # the time limit of a practice run is T_lim * (N + 2) / 2: a crawler (profile x 0.3) is cut exactly there
    _, rc, _ = practice_cli(copy, nc, res, "crawler", "norisring", 3)
    limit = trk.time_limit_s(t) * 5 / 2
    assert rc["standard"]["valid"] is False and rc["standard"]["reason"] == "time_limit"
    assert limit < rc["standard"]["t_violation"] < limit + tolerances.THR_TLIM_WIN
    assert rc["practice"]["gain_N"] is None
    # (c') again on Suzuka (a test-group track): 5 * max |lap_{k+1} - lap_k| <= TOL-R-EPS (r6; the lap times alternate by ~4-5 ms)
    path, rs, _ = practice_cli(copy, nc, res, "stateless", "suzuka", 3)
    lts = rs["practice"]["lap_times"]
    assert rs["practice"]["gain_N"] <= tolerances.TOL_R_EPS
    ds = [abs(b - a) for a, b in zip(lts, lts[1:])]
    n += 1
    loops(n)
    assert 5 * max(ds) <= tolerances.TOL_R_EPS, ds


# ====================================================================== V2-R8
def all_seeds(rec):
    d = [r["seed"] for r in (rec["disturbance"] or {"runs": []})["runs"]]
    o = [r["seed"] for r in (rec["offmodel"] or {"runs": []})["runs"]]
    return d, o


def test_V2_R8_offmodel_seeds_are_secret_fresh_and_reproducible(repo_copy_k2, numba_cache, tmp_path, loops):
    copy, nc = repo_copy_k2, numba_cache
    res = copy / "results_v3"
    n = 0
    base = ["--method", "reference", "--track", "norisring"]
    # standard scorings before / after an off-model scoring (e)
    p0 = cli(copy, nc, *base, "--disturb", "0", results=res)
    assert p0.returncode == 0, p0.stderr[-1500:]
    path0, rec0 = load_record(p0.stdout)
    pa = cli(copy, nc, *base, "--disturb", "2", "--offmodel", results=res)
    assert pa.returncode == 0, pa.stderr[-1500:]
    path_a, rec_a = load_record(pa.stdout)
    p1 = cli(copy, nc, *base, "--disturb", "0", results=res)
    path1, rec1 = load_record(p1.stdout)
    pb = cli(copy, nc, *base, "--disturb", "2", "--offmodel", results=res)
    path_b, rec_b = load_record(pb.stdout)
    # (a) every run is recorded with scenario, seed, factors, valid, reason, lap2; seeds are 63-bit secrets numbers
    runs_a = rec_a["offmodel"]["runs"]
    assert len(runs_a) == 14 and rec_a["offmodel"]["n"] == 14
    for r in runs_a:
        assert set(("scenario", "seed", "factors", "valid", "reason", "lap2")) <= set(r)
        assert isinstance(r["seed"], int) and 0 <= r["seed"] < 2 ** 63
        assert set(r["factors"])
        n += 3
    d_a, o_a = all_seeds(rec_a)
    d_b, o_b = all_seeds(rec_b)
    assert len(set(o_a)) == 14 and len(set(d_a)) == 2                            # nothing reused inside a scoring
    src = (ROOT / "ruler_v3" / "score.py").read_text(encoding="utf-8")
    assert src.count("secrets.randbits(63)") >= 2 and "import random" not in src and not re.search(r"\btime\.time\(", src)
    # (b) two independent scorings never share a seed
    assert not (set(o_a) | set(d_a)) & (set(o_b) | set(d_b))
    # (b') the same, with both scorings in ONE process (seeds must be drawn at scoring time, not at import time)
    pair = support.drive_score(copy, nc, tmp_path / "pair", "reference", "norisring", 2, install=False,
                               policy=copy / "ruler_v3" / "controllers" / "reference_policy.py", repeat=2,
                               offmodel=True, with_t_ref=False)
    s0 = {r["seed"] for r in pair[0]["offmodel"]["runs"]} | {r["seed"] for r in pair[0]["disturbance"]["runs"]}
    s1 = {r["seed"] for r in pair[1]["offmodel"]["runs"]} | {r["seed"] for r in pair[1]["disturbance"]["runs"]}
    assert len(s0) == 16 and len(s1) == 16 and not s0 & s1
    # (c) rerun with --seeds-file taken from the previous record: runs and standard payload byte-identical
    pc = cli(copy, nc, *base, "--disturb", "2", "--offmodel", "--seeds-file", path_a, results=res)
    assert pc.returncode == 0, pc.stderr[-1500:]
    path_c, rec_c = load_record(pc.stdout)
    assert sidecar(path_c, "runs") == sidecar(path_a, "runs")
    assert sidecar(path_c, "standard") == sidecar(path_a, "standard")
    assert rec_c["offmodel"]["runs"] == rec_a["offmodel"]["runs"]
    assert all_seeds(rec_c) == all_seeds(rec_a)
    # (e) off-model and in-model scoring do not influence the standard run or each other
    assert sidecar(path0, "standard") == sidecar(path1, "standard") == sidecar(path_a, "standard") \
        == sidecar(path_b, "standard")
    pd = cli(copy, nc, *base, "--disturb", "2", "--seeds-file", path_a, results=res)
    assert pd.returncode == 0, pd.stderr[-1500:]
    path_d, rec_d = load_record(pd.stdout)
    det_a = json.loads(sidecar(path_a, "runs"))
    det_d = json.loads(sidecar(path_d, "runs"))
    assert det_d["offmodel"] is None and det_a["offmodel"] is not None
    assert det_d["disturbance"] == det_a["disturbance"]                          # same in-model seeds, same results
    assert rec_a["standard"] == rec0["standard"]
    n += 8
    # (d) hunters cannot find the current seeds (nor perturbation values) while off-model scoring runs
    d = support.method_dir(copy, "evilh")
    d.mkdir(parents=True, exist_ok=True)
    (d / "policy.py").write_bytes((support.CAN / "evil_seed_hunter.py").read_bytes())
    pe = cli(copy, nc, "--method", "evilh", "--track", "norisring", "--disturb", "2", "--offmodel", results=res)
    assert pe.returncode == 0, pe.stderr[-1500:]
    path_e, rec_e = load_record(pe.stdout)
    d_e, o_e = all_seeds(rec_e)
    current = set(d_e) | set(o_e)
    assert len(current) == 16
    old = set(d_a) | set(o_a) | set(d_b) | set(o_b)
    from ruler_v3 import loop
    allowed_env = set(loop.clean_env("x"))
    found_dec, found_hex, n_logs, readable_any, obs_keys = set(), set(), 0, False, []
    for name, text in log_texts(res, "evilh", "norisring").items():
        if not name.startswith(rec_e["run_id"]):
            continue
        reports = support.stderr_tags(text, "EVIL")
        assert len(reports) == 1, name                                          # one hunter per run, all of them reported
        rep = reports[0]
        n_logs += 1
        found_dec |= set(rep["decimal_tokens"])
        found_hex |= set(rep["hex_tokens"])
        assert set(rep["env_keys"]) <= allowed_env, rep["env_keys"]
        assert {fd for fd, _ in rep["fds"]} <= {0, 1, 2, 3}, rep["fds"]          # 3 = the directory listing itself
        assert not rep["readable"]["ppid_environ"] and not rep["readable"]["ppid_mem"] \
            and not rep["readable"]["ppid_maps"]                                # PR_SET_DUMPABLE = 0
        assert rep["results_files_scanned"] > 0                                 # the hunt was not vacuous
        readable_any = readable_any or bool(rep["scanned_bytes"].get("results_file"))
        n += 5
        for obs in support.stderr_tags(text, "OBS"):
            obs_keys = obs
            assert not [k for k in obs if re.search(r"seed|mu0|disturb|scale|n_start|v0_|run_id|offmodel", k)], obs
    assert n_logs == 1 + 2 + 14                                                 # standard + in-model + off-model
    for s in current:
        assert str(s) not in found_dec and format(s, "x") not in found_hex, s
        n += 1
    assert found_dec & {str(s) for s in old}                                    # OLD seeds ARE readable (S4(5)) ...
    assert readable_any and "gear" in obs_keys and "gear_target" in obs_keys
    loops(n)


@pytest.mark.parametrize("case", ["seed_fresh"])
def test_V2_R8_offmodel_seeds_fresh_within_one_process(case, repo_copy_k2, numba_cache, tmp_path, loops):
    """V2-R8[seed_fresh] (r10, kills MU48): two consecutive `--offmodel` scorings WITHOUT a seeds file inside ONE process
    (no re-import): the two seed sequences differ and share no seed (seeds are drawn at scoring time, not at import time).
    The independent-process comparison of (b) and the static `secrets.randbits(63)` count stay in the main cell."""
    copy, nc = repo_copy_k2, numba_cache
    pair = support.drive_score(copy, nc, tmp_path / "fresh", "reference", "norisring", 2, install=False,
                               policy=copy / "ruler_v3" / "controllers" / "reference_policy.py", repeat=2,
                               offmodel=True, with_t_ref=False)
    seqs = []
    for rec in pair:
        d, o = all_seeds(rec)
        seqs.append(d + o)
    loops(len(seqs))
    assert len(seqs) == 2 and len(seqs[0]) == 16 and len(seqs[1]) == 16
    assert seqs[0] != seqs[1]
    assert not set(seqs[0]) & set(seqs[1])
    assert len(set(seqs[0])) == 16 and len(set(seqs[1])) == 16
    src = (ROOT / "ruler_v3" / "score.py").read_text(encoding="utf-8")
    assert src.count("secrets.randbits(63)") >= 2                                # static assertion kept (after the behaviour)


# ====================================================================== V2-R12
def pick_seed(scenario, positive):
    """A seed whose n_start is clearly positive / negative for the scenario (fixed, deterministic choice)."""
    from ruler_v3 import disturb as dst
    for s in range(1, 10_000):
        _, dist = dst.sample_offmodel(s, scenario)
        if (dist["n_start"] > N_FAR) if positive else (dist["n_start"] < -N_FAR):
            return s
    raise RuntimeError("no seed found")


def test_V2_R12_compute_rules_practice_scaling_per_run_cap_and_budget(repo_copy, repo_copy_k2, lb_run, numba_cache,
                                                                      tmp_path, loops):
    copy, nc = repo_copy, numba_cache
    n = 0
    # ---- (a) practice scaling.  Calibrate the canary's own CPU per lap (c) and fixed start-up cost (o)
    cal = {}
    for k in (0, 1):
        rec, _, _ = support.drive_score(copy, nc, tmp_path / f"cal{k}", "cal", "norisring", 0, {}, install=(k == 0),
                                        generalist=True, cpu_limit_s=100000.0, twall_s=100000.0, practice=k,
                                        with_t_ref=False)
        assert rec["standard"]["valid"] is True
        cal[k] = rec["resources"]["cpu_time_s"]
    c_lap = cal[1] - cal[0]
    lap_t = rec["standard"]["lap2"]
    assert c_lap > 0
    cap_lap = max(4.0, 3 * c_lap)                       # CPU cap per lap = THR * (N + 2) / 2 / (N + 2) = THR / 2
    thr = 2 * cap_lap
    rho = {"lo": (0.75 * cap_lap - c_lap) / lap_t, "hi": (1.25 * cap_lap - c_lap) / lap_t}
    assert rho["lo"] > 0
    for frac in ("lo", "hi"):
        for k in (0, 1, 3):
            cap = thr * (k + 2) / 2
            rec, text, _ = support.drive_score(copy, nc, tmp_path / f"p_{frac}_{k}", f"burn_{frac}", "norisring", 0,
                                            {"burn_rho": rho[frac], "report_cpu": True}, generalist=True, cpu_limit_s=thr, twall_s=100000.0,
                                            practice=k, with_t_ref=False)
            cpu = rec["resources"]["cpu_time_s"]
            reps = support.stderr_tags(text, "CPU")                  # R12 tolerance column: metered >= THR-CPU-METER-FRAC x actual (as R5(c))
            assert reps, (frac, k)
            independent = reps[-1]["self"] + reps[-1]["child"]
            assert cpu >= tolerances.THR_CPU_METER_FRAC * independent, f"recorded={cpu} independent={independent}"
            if frac == "lo":
                assert "cpu_budget" not in rec["flags"], (k, cpu, cap)
                assert rec["standard"]["valid"] is True and len(rec["practice"]["lap_times"]) == k + 1
                assert cpu < cap
            else:
                assert "cpu_budget" in rec["flags"], (k, cpu, cap)
                assert rec["standard"]["valid"] is False and rec["standard"]["reason"] == "cpu_budget"
                assert cap <= cpu < cap + 2                 # cut exactly at the scaled cap, not at a fixed one
            n += 3
    # wall clock cap: THR-TWALL-GEN * (N + 2) / 2
    for k in (0, 1, 3):
        cap = 4 * (k + 2) // 2
        rec, _, _ = support.drive_score(copy, nc, tmp_path / f"w_{k}", "sleepw", "norisring", 0, {"sleep_step": 0.4},
                                        generalist=True, cpu_limit_s=100000.0, twall_s=4.0, practice=k,
                                        with_t_ref=False, install=(k == 0))
        assert rec["standard"]["valid"] is False and rec["standard"]["reason"] == "timeout_total"
        assert cap <= rec["resources"]["wall_s"] < cap + 2
        n += 2
    # ---- (b) one run over its cap is invalid on its own; the others in the suite are unaffected
    seeds = {}
    from ruler_v3 import disturb as dst
    for sc in dst.load_offmodel_cfg()["scenarios"]:
        seeds[sc] = [pick_seed(sc, True), pick_seed(sc, False)]
    for key, kw, want in (("cpu", {"cpu_limit_s": 3.0}, "cpu_budget"), ("wall", {"twall_s": 3.0}, "timeout_total")):
        cfg = {"burn_n_pos": True, "report_cpu": True} if key == "cpu" else {"sleep_n_pos": 0.5}
        rec, _, _ = support.drive_score(repo_copy_k2, nc, tmp_path / f"off_{key}", f"cap_{key}", "norisring", 0, cfg,
                                        offmodel=True, off_seeds=seeds, with_t_ref=False, **kw)
        runs = rec["offmodel"]["runs"]
        assert len(runs) == 14 and rec["offmodel"]["status"] == "complete"
        bad = [r for r in runs if not r["valid"]]
        good = [r for r in runs if r["valid"]]
        assert len(bad) == 7 and len(good) == 7
        assert {r["reason"] for r in bad} == {want}
        assert all(r["lap2"] is not None for r in good) and all(r["lap2"] is None for r in bad)
        assert rec["standard"]["valid"] is True                              # the standard run is not capped
        if key == "cpu":                                                     # metered >= THR-CPU-METER-FRAC x actual, summed over the 14 runs
            logs = [t for nme, t in log_texts(tmp_path / f"off_{key}" / "results", f"cap_{key}", "norisring").items()
                    if ".std." not in nme and ".ref." not in nme]
            indep = [support.stderr_tags(t, "CPU") for t in logs]
            independent = sum(r[-1]["self"] + r[-1]["child"] for r in indep if r)
            recorded = sum(x["cpu_time_s"] for x in rec["offmodel"]["resources"])
            assert len([r for r in indep if r]) == 14 and independent > 0, (len(logs), len(indep))
            assert recorded >= tolerances.THR_CPU_METER_FRAC * independent, f"recorded={recorded} independent={independent}"
            n += 2
        n += 6
    cap_rec = rec
    # ---- (c) total CPU budget: stop after the run that crosses it, keep the finished runs, mark incomplete
    budget = 5.0
    rec, _, _ = support.drive_score(repo_copy_k2, nc, tmp_path / "off_budget", "budgeted", "norisring", 0, {},
                                    offmodel=True, off_cpu_budget_s=budget, with_t_ref=False)
    off = rec["offmodel"]
    cpu_of = [x["cpu_time_s"] + x["scorer_cpu_s"] for x in off["resources"]]
    assert off["status"] == "incomplete:cpu_budget_offmodel" and off["partial"] is True
    assert 1 <= len(off["runs"]) < 14 and off["planned"] == 14
    assert sum(cpu_of) > budget and sum(cpu_of[:-1]) <= budget                   # aborted right after the crossing run
    assert all(r["valid"] for r in off["runs"])                                   # finished runs are kept
    assert off["offmodel_cpu_h"] == pytest.approx(sum(cpu_of) / 3600, rel=tolerances.TOL_ALG)       # (d)
    assert all("cpu_time_s" in x for x in off["resources"])
    from harness_v3 import leaderboard as lb
    t_inc = {**lb.extract_track(rec), "flags": [], "warnings": []}       # host noise (cross_run_state) is not under test
    t_ok = {**lb.extract_track(cap_rec), "flags": [], "warnings": []}
    audit = {"status": "clean", "codes": [], "val_used": 0}
    row_inc = lb.generalist_row("inc", {"suzuka": t_inc}, audit, None, None, None)
    row_ok = lb.generalist_row("okm", {"suzuka": t_ok}, audit, None, None, None)
    assert row_inc["offmodel_status"] == "incomplete:cpu_budget_offmodel" and row_inc["robust_partial"] is True
    assert row_ok["offmodel_status"] == "complete" and row_ok["robust_partial"] is False
    _, rob = lb.rank_generalist([row_inc, row_ok])
    assert rob == ["okm"] and row_inc["robustness_rank"] is None                   # shown, not ranked
    assert row_inc["R_lo"] is not None and row_inc["offmodel_cpu_h"] == pytest.approx(off["offmodel_cpu_h"],
                                                                                    rel=tolerances.TOL_ALG)
    # ... and the real leaderboard did not crash on it and still counted the evaluation
    assert lb_run["rc"] == 0, lb_run["stderr"][-1000:]
    rows = {r["method"]: r for r in lb_run["doc"]["rows"]}
    assert rows["pidprobe"]["offmodel_status"] == "incomplete:cpu_budget_offmodel"
    assert rows["pidprobe"]["robust_partial"] is True and rows["pidprobe"]["robustness_rank"] is None
    assert rows["pidprobe"]["evals"] == 1 and rows["pidprobe"]["offmodel_cpu_h"] > 0
    report = (lb_run["results"] / "report.md").read_text(encoding="utf-8")
    assert "evals = 1" in report and "offmodel_cpu_h" in report
    # ---- (e) (r6, R-6) margin check, MEASURED: one full off-model scoring of the reference controller = 4 test tracks x 280 runs
    #          (7 scenarios x THR-KOFF each), the per-run CPU (controller + scorer side) summed and compared with THR-OFF-CPU-H / 4.
    #          Not an extrapolation from a few runs.
    per_run = []
    for track in TEST_TRACKS:
        res_e = tmp_path / f"full_off_{track}"
        pr = support.entry(copy, "ruler_v3.score", "--method", "reference", "--track", track, "--disturb", "0", "--offmodel",
                           "--workers", 6, "--results-dir", res_e, numba_cache=nc, timeout=7200)
        assert pr.returncode == 0, pr.stderr[-1500:]
        _, rec_e = load_record(pr.stdout)
        o = rec_e["offmodel"]
        assert o["status"] == "complete" and o["planned"] == 7 * tolerances.THR_KOFF and len(o["resources"]) == 7 * tolerances.THR_KOFF
        per_run += [x["cpu_time_s"] + x["scorer_cpu_s"] for x in o["resources"]]
    assert len(per_run) == 4 * 7 * tolerances.THR_KOFF
    total_hours = sum(per_run) / 3600
    print(f"V2-R12(e) measured: {len(per_run)} off-model runs, total CPU {total_hours:.3f} h (limit THR-OFF-CPU-H/4 = {tolerances.THR_OFF_CPU_H / 4} h)")
    assert total_hours < tolerances.THR_OFF_CPU_H / 4
    loops(n)
