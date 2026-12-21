"""Driver: call ruler_v2.score.score_policy of a repo copy with its test hooks (cpu_limit_s, twall_s,
off_cpu_budget_s, seeds ...).  python -I -B drive_score.py <repo copy> <args.json> <out.json>

args.json: {"policy": path, "track": t, "method": m, "k": int, "results_dir": path, "repeat": n, "kwargs": {...}}
Writes {"line": ..., "record": ..., "paths": {...}} to out.json (the full run record of s4.6.6)."""
import json
import sys
from pathlib import Path

root, args_path, out_path = sys.argv[1:4]
sys.path.append(root)

from ruler_v2 import score as sc          # noqa: E402

a = json.loads(Path(args_path).read_text())
kw = a.get("kwargs", {})
if "seeds" in kw and kw["seeds"] is not None:
    kw["seeds"] = [int(s) for s in kw["seeds"]]
outs = [sc.score_policy(Path(a["policy"]), a["track"], a["method"], a.get("k", 0), a.get("results_dir"), **kw)
        for _ in range(int(a.get("repeat", 1)))]          # several scorings in ONE process (V2-R8(b), MU48)
out = outs[0]
Path(out_path).write_text(json.dumps({"line": out["line"], "record": out["record"],
                                      "records": [o["record"] for o in outs],
                                      "paths": {k: str(v) for k, v in out["paths"].items()}}, default=str))
print(out["line"])
