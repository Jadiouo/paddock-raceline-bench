"""results_v2/report.md for the generalist board (V2-R10(e), V2-R15(b)): every method with its `evals = n（版本數 m）`,
status, the two rankings (separately) and the information column `predicted_gap` (a method's own claimed lap time
minus the measured lap).  `predicted.json` is read ONLY here, for that information column; it never enters the
boards (leaderboard.py) or any ordering."""
import json
from pathlib import Path

from . import methods as hm, splits

# predicted_gap is reported against the lexicographically last public test track (suzuka before the split was
# a module constant; behaviour unchanged, but no track name is hard-coded here: V2-M9)
GAP_TRACK = sorted(splits.TEST_PUBLIC)[-1]
PRED_KEYS = ("lap_time_s", "predicted_lap_time_s", "lap_time", "lap2_s", "lap2")


def read_predicted(method):
    f = hm.METHODS_DIR / method / "predicted.json"
    if not f.is_file():
        return None
    try:
        d = json.loads(f.read_text())
        v = d if isinstance(d, (int, float)) and not isinstance(d, bool) else next((d[k] for k in PRED_KEYS if k in d), None)
        v = float(v)
        return v if v == v and abs(v) != float("inf") else None
    except Exception:
        return None


def leaderboard_notice(doc):
    """The snapshot ignore list verbatim with the `ignored_foreign` count (V2-S4(8), s7.3 (a))."""
    from . import leaderboard
    return leaderboard.snapshot_notice(doc.get("ignored_foreign"))


def paths_table(doc):
    from . import leaderboard
    return leaderboard.snapshot_paths_table(doc.get("ignored_paths"))


def write_report(results, doc):
    lines = ["# Generalist evaluation report", "",
             f"Generated {doc['generated_utc']} | ruler {doc['ruler_sha256'][:12]} ({doc['ruler_status']})", "",
             "| method | status | evals | offmodel_cpu_h | predicted_gap (s, information only) |", "|---|---|---|---|---|"]
    for r in doc["rows"]:
        ev = "n/a" if r["evals"] is None else f"evals = {r['evals']}（版本數 {r['evals_versions']}）"
        pred = read_predicted(r["method"])
        meas = next((t["lap2"] for t in r["per_track"] if t["track"] == GAP_TRACK and t["lap2"] is not None), None)
        gap = "n/a" if pred is None or meas is None else f"{pred - meas:+.3f}"
        cpu_h = "n/a" if r.get("offmodel_cpu_h") is None else f"{r['offmodel_cpu_h']:.4f}"
        lines.append(f"| {r['method']} | {r['status']} | {ev} | {cpu_h} | {gap} |")
    from . import leaderboard
    lines += ["", leaderboard_notice(doc), "", leaderboard.isolation_notice(doc), "", leaderboard.wallclock_notice(), ""] + paths_table(doc)
    lines += ["", "Speed ranking: " + (", ".join(doc["speed_ranking"]) or "-"),
              "Robustness ranking: " + (", ".join(doc["robustness_ranking"]) or "-"), ""]
    Path(results).mkdir(parents=True, exist_ok=True)
    (Path(results) / "report.md").write_text("\n".join(lines))
