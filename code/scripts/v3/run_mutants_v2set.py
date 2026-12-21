#!/usr/bin/env python3
"""Mutation runner for the ruler v3 candidate (v2 mutant set MU01.., killers from ruler_v3/tests) (SDD_v2 T.8 V2-X1; outside the hash scope).

Differences from the v2 runner (results_v2/mutation_frozen/run_frozen.py), all forced by the rules of this task:
  * the mutant trees are COPIES of the unfrozen candidate export (`--cand`, default .scratch/cand: no .git, no
    RULER_V2.sha256), made inside the worktree (`--work`, default .scratch/mu) -- never in /tmp, no `git worktree`;
  * a copy of the clean candidate runs the same node ids as control (`control` mode) and `confirm` re-runs on the
    clean copy every node id that failed on a mutant: a mutant counts as KILLED only if a killer-ID cell fails on the
    mutant and the same cell passes on the clean copy.

usage: run_mutants_v2_1.py control|mutants|confirm|repro [MU...]  [--cand DIR] [--work DIR] [--out DIR] [--jobs N] [--from N]
Result files: <out>/mutants.json (one record per MU), <out>/raw/<label>.{json,txt}, <out>/confirm.json, <out>/repro.json.

`repro` (p9 round 5, red-team 4 M1): for every mutant that failed, the cells that failed on it and PASSED on the clean copy (= not in confirm.json's failed cells) are run once more on a
FRESH mutant tree (label rep_<MU>; junit raw/rep_<MU>.sel.xml).  The judge (scripts/v3/p9_final_rerun.sh, p9lib `annotate`) counts a kill as credible only if the cell fails there again with the
same masked message.  Every run first deletes its own junit file, so a crashed pytest can never leave the result of an earlier run behind.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ID_RE = re.compile(r"test_V2_([A-Z]\d+[a-z]?)(?:_|\[|$)")
PY = os.environ.get("MU_PY", "<REPO>/.venv/bin/python")


def sh(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, **k)


def collect(cand):
    out = subprocess.run([PY, "-I", "-B", "-m", "pytest", "ruler_v3/tests", "--collect-only", "-q", "-p", "no:cacheprovider"],
                         cwd=cand, capture_output=True, text=True, env=base_env(cand, "collect")).stdout
    m = {}
    for l in out.splitlines():
        if "::" not in l:
            continue
        mm = ID_RE.search(l.split("::")[1])
        if mm:
            m.setdefault("V2-" + mm.group(1), []).append(l.strip())
    return m


def base_env(cand, label):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST") and not k.startswith("PYTHON")}
    env["CUDA_VISIBLE_DEVICES"] = ""
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["NUMBA_CACHE_DIR"] = str(Path(os.environ.get("MU_NUMBA", ROOT / ".scratch" / "numba_mu")) / label)
    return env


def run_one(label, patch, ids, idmap, a, nodeids=None):
    wt = Path(a.work) / label
    if wt.exists():
        shutil.rmtree(wt)
    wt.parent.mkdir(parents=True, exist_ok=True)
    sh("cp", "-a", str(a.cand), str(wt))
    res = {"label": label, "patch": str(patch) if patch else None, "status": None, "ids": {}}
    t0 = time.time()
    try:
        if patch:
            ap = subprocess.run(["patch", "-p1", "--fuzz=0", "--no-backup-if-mismatch", "-s", "-i", str(Path(patch).resolve())],
                                cwd=str(wt), capture_output=True, text=True)
            if ap.returncode:
                res.update(status="invalid", reason="patch failed: " + (ap.stdout + ap.stderr)[:300])
                return res
        env = base_env(a.cand, label)
        groups = [(None, nodeids)] if nodeids is not None else [(i, idmap[i]) for i in sorted(ids, key=lambda i: len(idmap[i]))]
        raw, failed_any = [], False
        for i, nids in groups:
            if failed_any and nodeids is None:
                res["ids"][i] = {"skipped": "stopped after the first failing ID"}
                continue
            xml = Path(a.out) / "raw" / f"{label}.{i or 'sel'}.xml"
            xml.unlink(missing_ok=True)                       # round 5: a stale junit of an earlier (aborted) run must never be read for this one
            ts = time.time()
            p = subprocess.run([PY, "-I", "-B", "-m", "pytest", "-q", "-rfE", "--tb=short", "-p", "no:cacheprovider",
                                f"--junitxml={xml}"] + ["-x"] * (nodeids is None) + ["ruler_v3/tests/" + n for n in nids], cwd=str(wt), env=env,
                               capture_output=True, text=True)
            dt = time.time() - ts
            raw.append(f"##### {i}  rc={p.returncode}  {dt:.1f}s\n" + p.stdout[-6000:] + "\n" + p.stderr[-1500:])
            cases = []
            try:
                for tc in ET.parse(xml).getroot().iter("testcase"):
                    st = "failed" if tc.find("failure") is not None else "error" if tc.find("error") is not None else \
                         "skipped" if tc.find("skipped") is not None else "passed"
                    cases.append((tc.get("classname", "").split(".")[-1] + "::" + tc.get("name"), st))
            except Exception:
                cases = []
            bad = [c[0] for c in cases if c[1] in ("failed", "error")]
            coll_err = (not cases) and p.returncode != 0
            res["ids"][i] = {"rc": p.returncode, "secs": round(dt, 1), "n": len(cases), "failed": bad,
                             "collect_error": bool(coll_err), "tail": (p.stdout + p.stderr)[-800:] if coll_err else ""}
            if bad or coll_err:
                failed_any = True
        (Path(a.out) / "raw" / f"{label}.txt").write_text("\n".join(raw))
        anyfail = [i for i, v in res["ids"].items() if v.get("failed")]
        coll = [i for i, v in res["ids"].items() if v.get("collect_error")]
        if coll and not anyfail:
            txt = " ".join(res["ids"][i]["tail"] for i in coll)
            res["status"] = "invalid" if re.search(r"ImportError|SyntaxError|ModuleNotFound|IndentationError", txt) else "error_unclassified"
            res["reason"] = txt[-300:]
        else:
            res["status"] = "failed" if anyfail else "passed"
    finally:
        res["secs"] = round(time.time() - t0, 1)
        shutil.rmtree(wt, ignore_errors=True)
        shutil.rmtree(base_env(a.cand, label)["NUMBA_CACHE_DIR"], ignore_errors=True)
    return res


def mutant_tasks(muts, mdir, kill, a, num):
    """[(label, patch path, killer ids)]: every MU of mutants.json plus the b / _alt variants (MU48b excluded)."""
    tasks = [(m["id"], mdir / m["patch"], kill[m["id"]]) for m in muts if num(m["id"]) >= a.min_mu]
    for b in sorted((mdir / "patches").glob("MU*b.patch")) + sorted((mdir / "patches").glob("MU*_alt.patch")):
        bid = b.name[:-6]
        base = re.match(r"(MU\d+)", bid).group(1)
        if bid == "MU48b" or num(base) < a.min_mu:
            continue
        tasks.append((bid, b, kill[base]))
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["control", "mutants", "confirm", "repro"])
    ap.add_argument("only", nargs="*")
    ap.add_argument("--cand", default=str(ROOT / ".scratch" / "cand"))
    ap.add_argument("--work", default=str(ROOT / ".scratch" / "mu"))
    ap.add_argument("--out", default=str(ROOT / "results_v3" / "mutation_v2set"))
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--min-mu", type=int, default=0, help="only mutants numbered >= this")
    ap.add_argument("--skip-ids", default="", help="comma list of killer IDs that fail on the CLEAN copy of this machine (e.g. need test-group data): never used as killers here")
    a = ap.parse_args()
    a.cand, a.work, a.out = Path(a.cand).resolve(), Path(a.work).resolve(), Path(a.out).resolve()
    (a.out / "raw").mkdir(parents=True, exist_ok=True)
    idmap = collect(a.cand)
    mdir = a.cand / "ruler_v3" / "tests" / "mutants"
    muts = json.load(open(mdir / "mutants.json"))["mutants"]
    kill = {m["id"]: sorted({re.match(r"V2-([A-Z]\d+[a-z]?)", k).group(0) for k in m["killers"]}) for m in muts}
    num = lambda s: int(re.match(r"MU(\d+)", s).group(1))
    skip = {x for x in a.skip_ids.split(",") if x}
    full_kill = {k: list(v) for k, v in kill.items()}
    skip |= {i for v in kill.values() for i in v if i not in idmap}          # not collectable here (missing data) -> never a killer on this machine
    print("not collectable here:", sorted(i for v in full_kill.values() for i in v if i not in idmap and i in skip), flush=True)
    kill = {k: [i for i in v if i not in skip] for k, v in kill.items()}
    if a.mode == "control":
        allids = sorted({i for v in kill.values() for i in v})
        if a.only:
            allids = [i for i in allids if i in a.only]

        def f(i):
            r = run_one("ctl_" + i.replace("-", ""), None, [i], idmap, a)
            print("ctl", i, r["status"], r["secs"], flush=True)
            return r
        with ThreadPoolExecutor(a.jobs) as ex:
            rs = list(ex.map(f, sorted(allids, key=lambda i: -len(idmap[i]))))
        json.dump({"results": rs}, open(a.out / "control.json", "w"), indent=1)
    elif a.mode == "mutants":
        tasks = mutant_tasks(muts, mdir, kill, a, num)
        if a.only:
            tasks = [t for t in tasks if t[0] in a.only]

        def f(t):
            if not t[2]:
                r = {"label": t[0], "status": "deferred_local", "ids": {}, "secs": 0.0,
                     "reason": "every killer ID needs data/tools not present on this machine: run on the local machine"}
                json.dump(r, open(a.out / "raw" / f"{t[0]}.json", "w"), indent=1)
                print(t[0], r["status"], flush=True)
                return r
            r = run_one(t[0], t[1], t[2], idmap, a)
            print(t[0], r["status"], r["secs"], flush=True)
            json.dump(r, open(a.out / "raw" / f"{t[0]}.json", "w"), indent=1)
            return r
        with ThreadPoolExecutor(a.jobs) as ex:
            rs = list(ex.map(f, tasks))
        name = "mutants.json" if not a.only and not a.min_mu else f"mutants_{'_'.join(a.only) if a.only else 'from%d' % a.min_mu}.json"
        json.dump({"results": rs}, open(a.out / name, "w"), indent=1)
    elif a.mode == "repro":
        # the cells to repeat: failed on the mutant and NOT failing on the clean copy (confirm.json); `only` = mutant labels (lexmut chunks)
        res = json.load(open(a.out / os.environ.get("MU_SRC", "mutants.json")))["results"]
        conf = json.load(open(a.out / os.environ.get("MU_CONF", "confirm.json")))["results"]
        clean_bad = {n for x in conf for v in x.get("ids", {}).values() for n in v.get("failed", [])}
        nameto = {l.split("::", 1)[1]: l for ls in idmap.values() for l in ls}
        ptask = {t[0]: t for t in mutant_tasks(muts, mdir, kill, a, num)}
        todo = []
        for r in res:
            if r.get("status") != "failed" or (a.only and r["label"] not in a.only) or r["label"] not in ptask:
                continue
            cells = {n for v in r["ids"].values() for n in v.get("failed", [])} - clean_bad
            nids = sorted({nameto[n.split("::")[-1]] for n in cells if n.split("::")[-1] in nameto})
            if nids:
                todo.append((r["label"], nids))

        def f(t):
            r = run_one("rep_" + t[0], ptask[t[0]][1], [], idmap, a, nodeids=t[1])
            r["of"] = t[0]
            print("repro", t[0], r["status"], r["secs"], flush=True)
            return r
        with ThreadPoolExecutor(a.jobs) as ex:
            out = list(ex.map(f, todo))
        json.dump({"results": out}, open(a.out / os.environ.get("MU_REPRO", "repro.json"), "w"), indent=1)
    else:
        src = os.environ.get("MU_SRC", "mutants.json")
        res = json.load(open(a.out / src))["results"]
        sel = {}
        for r in res:
            for i, v in r["ids"].items():
                for n in v.get("failed", []):
                    sel.setdefault(i, set()).add(n)
        if a.only:
            sel = {k: v for k, v in sel.items() if k in a.only}
        nameto = {l.split("::", 1)[1]: l for ls in idmap.values() for l in ls}
        out = []

        def f(i):
            nids = sorted({nameto[n.split("::")[-1]] for n in sel[i] if n.split("::")[-1] in nameto})
            r = run_one("conf_" + i.replace("-", ""), None, [i], idmap, a, nodeids=nids)
            print("conf", i, r["status"], flush=True)
            return r
        with ThreadPoolExecutor(a.jobs) as ex:
            out = list(ex.map(f, sorted(sel)))
        json.dump({"results": out}, open(a.out / os.environ.get("MU_CONF", "confirm.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
