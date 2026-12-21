"""Unselected tabulation of the consistent-rate retraining: every saved version of every run.

    .venv/bin/python -B studies/consistent_rate/versions_table.py > studies/consistent_rate/versions_table.md

Added on 2026-12-02, after the results of this study were known; this tabulation is not part of the analysis plan and is descriptive.

Reads only existing files: `run/evalrounds_<ARM>_s<seed>.json` (per-round evaluation of the nine saved versions bc, dagger1 ... dagger8 on the 4
validation tracks, the 9 never-trained real tracks and the 8 heavily trained real tracks, in the query mode of the arm; arm A also at hold 1),
`run/selection_<ARM>_s<seed>.json` (the version that the rule of PLAN.md chose) and the benchmark laps `data_aux/val_B/<track>.json`.
Nothing is evaluated, no test track is opened.  No version is chosen here: all 27 versions of an arm are listed.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "studies" / "consistent_rate" / "run"
ARMS = "ACB"
SEEDS = (0, 1, 2)
TAGS = ["bc"] + [f"dagger{k}" for k in range(1, 9)]
VALTR = ["ims", "norisring", "silverstone", "moscowraceway"]
POOL = ["austin", "catalunya", "hockenheim", "mexicocity", "montreal", "nuerburgring", "shanghai", "sochi", "yasmarina"]
ARM_NAME = {"A": "arm A (training unchanged; evaluation queried every 5 control steps, hold 5)",
            "C": "arm C (network queried at every control step in the rounds, original labels; hold 1)",
            "B": "arm B (network queried at every control step in training, label at the current step; hold 1)"}


def jload(p):
    return json.loads(Path(p).read_text())


def benchmarks():
    bench = {}
    for t in VALTR:
        b = jload(ROOT / f"data_aux/val_B/{t}.json")
        if b.get("lap2_s") is not None:
            bench[t] = float(b["lap2_s"])
        else:                                       # same fallback as summarize.py: the optimiser-predicted lap
            bench[t] = float(b["ocp_status"].split("T_ocp=")[1].split()[0])
    return bench


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def version_rows(rounds, hold, bench):
    """tag -> dict(pool, val, strict, gaps) for the rows of one hold."""
    out = {}
    for t in TAGS:
        rr = [r for r in rounds["rows"] if r["tag"] == t and r["hold"] == hold]
        pool = [r for r in rr if r["group"] == "POOL-UNTAUGHT"]
        val = [r for r in rr if r["group"] == "VAL"]
        assert len(pool) == len(POOL) and len(val) == len(VALTR), (t, hold, len(pool), len(val))
        assert sorted(r["track"] for r in pool) == sorted(POOL) and sorted(r["track"] for r in val) == sorted(VALTR)
        nval = sum(int(r["valid"]) for r in val)
        gaps = {r["track"]: r["lap2"] / bench[r["track"]] - 1 for r in val if r["valid"]}
        strict = nval == len(VALTR) and all(abs(g) <= 0.05 for g in gaps.values())
        out[t] = {"pool": sum(int(r["valid"]) for r in pool), "val": nval, "strict": strict,
                  "err": sum(1 for r in pool + val if r.get("error"))}
    return out


def dist(values, top):
    c = Counter(values)
    return ", ".join(f"{k} track{'s' if k != 1 else ''}: {c.get(k, 0)}" for k in range(top + 1))


def main():
    bench = benchmarks()
    data = {}
    missing = []
    for arm in ARMS:
        for seed in SEEDS:
            fr, fs = RUN / f"evalrounds_{arm}_s{seed}.json", RUN / f"selection_{arm}_s{seed}.json"
            if not fr.exists() or not fs.exists():
                missing.append(f"{arm}{seed}")
                continue
            rounds, sel = jload(fr), jload(fs)
            assert rounds["limit"] is None and sel["limit"] is None
            data[(arm, seed)] = {"rounds": rounds, "sel": sel, "chosen": sel["chosen"],
                                 "own": version_rows(rounds, rounds["select_hold"], bench),
                                 "h1": version_rows(rounds, 1, bench) if 1 in rounds["holds"] and rounds["select_hold"] != 1 else None}
    w = print
    w("# Consistent-rate retraining: all versions, unselected\n")
    w("Added on 2026-12-02, after the results of this study were known; this tabulation is not part of the analysis plan and is descriptive.\n")
    w("Source: `run/evalrounds_<arm>_s<seed>.json` (per-round evaluation of the nine saved versions of each run, network alone, no safety layer), "
      "`run/selection_<arm>_s<seed>.json` (the version chosen by the plan's rule), `data_aux/val_B/<track>.json` (benchmark laps). "
      "Script: `studies/consistent_rate/versions_table.py`; it only reads these files. No version is selected here: every version of every run is counted.\n")
    w("Definitions. Each version is evaluated in the query mode of its arm (arm A: hold 5; arms C and B: hold 1). "
      "\"Unused real\" = the 9 never-trained real tracks (`POOL-UNTAUGHT`). \"Validation\" = the 4 validation tracks. "
      "\"Strict\" = all 4 validation tracks completed and every second lap within 5 percent of its benchmark lap (absolute gap), the strict goal of PLAN.md. "
      "A version marked `*` is the version that the plan's rule chose for that run.\n")
    w("Coverage. For every run the file `evalrounds_*.json` holds all 9 versions x (4 validation + 9 unused real + 8 heavily trained) tracks, with no "
      "error rows in the rows used here, so the full 9 versions x 9 unused real tracks grid exists for all runs. "
      + ("Missing runs: " + ", ".join(missing) + ". " if missing else "No run is missing. ")
      + "`evalfull_*.json` covers only three versions per run (bc, dagger8, chosen) and is not used. "
      "Row counts of the files used: " + ", ".join(f"{a}{s} {len(d['rounds']['rows'])}" for (a, s), d in sorted(data.items())) + ".\n")
    n_err = sum(v["err"] for d in data.values() for v in d["own"].values())
    w(f"Error rows among the validation and unused-real rows used (own query mode): {n_err}.\n")

    w("## Per version\n")
    for arm in ARMS:
        for seed in SEEDS:
            d = data.get((arm, seed))
            if not d:
                continue
            hdr = ["version", "unused real completed (of 9)", "validation completed (of 4)", "strict goal"]
            if d["h1"]:
                hdr += ["hold 1: unused real (of 9)", "hold 1: validation (of 4)", "hold 1: strict"]
            rows = []
            for t in TAGS:
                v = d["own"][t]
                row = [t + (" *" if t == d["chosen"] else ""), v["pool"], v["val"], "met" if v["strict"] else "not met"]
                if d["h1"]:
                    v1 = d["h1"][t]
                    row += [v1["pool"], v1["val"], "met" if v1["strict"] else "not met"]
                rows.append(row)
            w(f"### {arm}{seed}: {ARM_NAME[arm]}\n")
            w(table(hdr, rows))
            w("")

    w("## Summary per arm (27 versions per arm: 3 seeds x 9 versions; own query mode)\n")
    rows = []
    for arm in ARMS:
        ds = [(s, data[(arm, s)]) for s in SEEDS if (arm, s) in data]
        if not ds:
            continue
        pool = [d["own"][t]["pool"] for _, d in ds for t in TAGS]
        val = [d["own"][t]["val"] for _, d in ds for t in TAGS]
        nstrict = sum(int(d["own"][t]["strict"]) for _, d in ds for t in TAGS)
        per_seed = "; ".join(f"s{s}: {max(d['own'][t]['pool'] for t in TAGS)}" for s, d in ds)
        per_seed_v = "; ".join(f"s{s}: {max(d['own'][t]['val'] for t in TAGS)}" for s, d in ds)
        rows.append((f"{arm}", len(pool), max(pool), dist(pool, max(max(pool), 2)), per_seed, max(val), dist(val, 4), per_seed_v, nstrict))
    w(table(["arm", "versions", "max unused real completed", "distribution of unused real completed", "max per seed (unused real)",
             "max validation completed", "distribution of validation completed", "max per seed (validation)", "versions meeting the strict goal"], rows))
    w("")

    w("### Chosen version of each run, for comparison with the maximum\n")
    rows = []
    for arm in ARMS:
        for seed in SEEDS:
            d = data.get((arm, seed))
            if d:
                t = d["chosen"]
                rows.append((f"{arm}{seed}", t, d["own"][t]["pool"], d["own"][t]["val"], "met" if d["own"][t]["strict"] else "not met"))
    w(table(["run", "chosen version", "unused real (of 9)", "validation (of 4)", "strict goal"], rows))
    w("")

    w("### Arm A also at hold 1 (the original way of evaluating; 27 versions)\n")
    if all(("A", s) in data and data[("A", s)]["h1"] for s in SEEDS):
        pool = [data[("A", s)]["h1"][t]["pool"] for s in SEEDS for t in TAGS]
        val = [data[("A", s)]["h1"][t]["val"] for s in SEEDS for t in TAGS]
        w(table(["max unused real", "distribution of unused real", "max validation", "distribution of validation", "versions meeting the strict goal"],
                [(max(pool), dist(pool, max(max(pool), 2)), max(val), dist(val, 4), sum(int(data[("A", s)]["h1"][t]["strict"]) for s in SEEDS for t in TAGS))]))
    else:
        w("Not available for all three seeds.")
    w("")

    w("## Statement check\n")
    ok = {}
    for arm in "AC":
        pool = [data[(arm, s)]["own"][t]["pool"] for s in SEEDS if (arm, s) in data for t in TAGS]
        ok[arm] = (len(pool), max(pool) if pool else None, all(p <= 1 for p in pool))
    n_all = sum(v[0] for v in ok.values())
    mx = max(v[1] for v in ok.values())
    stmt = all(v[2] for v in ok.values()) and n_all == 54
    w(f"Statement: every one of the 54 versions of arms A and C (3 seeds x 9 versions x 2 arms) completes at most 1 of the 9 unused real tracks. "
      f"Versions counted: {n_all}. Largest number completed: {mx}. Statement holds: {'yes' if stmt else 'no'}.")
    w("")
    w("Versions with at least 2 unused real tracks completed, all arms (own query mode):\n")
    rows = [(f"{a}{s}", t, d["own"][t]["pool"], d["own"][t]["val"]) for (a, s), d in sorted(data.items()) for t in TAGS if d["own"][t]["pool"] >= 2]
    w(table(["run", "version", "unused real", "validation"], rows) if rows else "None.")
    w("")
    w("Limits. The simulator is deterministic, so each version-track pair is evaluated once; the counts are of single evaluations. "
      "The three seeds of an arm share part of their random streams (PLAN.md, limits). For arm A the nine versions of a seed are the original run's nine "
      "versions if the reproduction check passed (`results.md`).")


if __name__ == "__main__":
    sys.exit(main())
