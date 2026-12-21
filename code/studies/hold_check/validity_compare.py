"""Validity check of studies/hold_check/PLAN.md: the H = 1 rows must reproduce, for each of the 275 tracks in each of the three runs, the stored
valid flag, failure reason and second-lap time (exact equality) of the existing evaluations.  Standard library only.

    python3 -I -B studies/hold_check/validity_compare.py   ->  studies/hold_check/run/validity_check.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NEW = ROOT / "studies/hold_check/run/eval_hold1.json"
OUT = ROOT / "studies/hold_check/run/validity_check.json"
KEYS = ("valid", "reason", "lap2")
EXTRA = ("s_end", "min_margin")          # reported, not part of the criterion


def rows(path, kind):
    d = json.loads(Path(path).read_text())["students"]
    return {r["track"]: r for r in d if r["kind"] == kind and r["mode"] == "student"}


def main():
    new = json.loads(NEW.read_text())["students"]
    ref_real = {"s0": rows(ROOT / "studies/rg2_eval/run/eval_w8.json", "w8_alone"),
                "s1": rows(ROOT / "studies/rg2_eval/run/eval_r10a.json", "w8s1_alone"),
                "s2": rows(ROOT / "studies/rg2_eval/run/eval_r10a.json", "w8s2_alone")}
    ref_aux = {k: rows(ROOT / "studies/aux_eval/run/eval_aux_alone.json", k) for k in ("s0", "s1", "s2")}
    cells, mism = {}, []
    n_cmp = 0
    for r in new:
        run, tr, grp = r["weights_name"], r["track"], r["group"]
        ref = ref_aux[run].get(tr) if grp.startswith("AUX") else ref_real[run].get(tr)
        c = cells.setdefault((grp, run), {"group": grp, "run": run, "n": 0, "n_match": 0, "n_match_extra": 0, "n_no_reference": 0})
        c["n"] += 1
        if ref is None:
            c["n_no_reference"] += 1
            mism.append({"group": grp, "run": run, "track": tr, "problem": "no stored row"})
            continue
        n_cmp += 1
        same = all(r[k] == ref[k] for k in KEYS)
        c["n_match"] += int(same)
        c["n_match_extra"] += int(all(r[k] == ref[k] for k in EXTRA))
        if not same:
            mism.append({"group": grp, "run": run, "track": tr, "new": {k: r[k] for k in KEYS + EXTRA},
                         "stored": {k: ref[k] for k in KEYS + EXTRA}, "error": r.get("error")})
    out = {"criterion": "valid, reason, lap2 exactly equal (float ==); s_end and min_margin reported as an extra column",
           "n_rows_new": len(new), "n_compared": n_cmp, "n_match": sum(c["n_match"] for c in cells.values()),
           "n_mismatch": len(mism), "passed": len(mism) == 0 and len(new) == 825,
           "per_group_run": [cells[k] for k in sorted(cells)], "mismatches": mism}
    OUT.write_text(json.dumps(out, indent=1))
    print(f"rows {len(new)}, compared {n_cmp}, match {out['n_match']}, mismatch {len(mism)}, passed {out['passed']}")


if __name__ == "__main__":
    main()
