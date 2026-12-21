"""Compare studies/aux_eval/run/validity_raw.json against the kind=w8_alone, mode=student rows of studies/rg2_eval/run/eval_w8.json
(valid, reason and lap2 must be identical; s_end / min_margin compared as well and reported)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[2]
ref = {r["track"]: r for r in json.loads((R / "studies/rg2_eval/run/eval_w8.json").read_text())["students"] if r["kind"] == "w8_alone" and r["mode"] == "student"}
new = {r["track"]: r for r in json.loads((R / "studies/aux_eval/run/validity_raw.json").read_text())["students"]}
rows, ok = [], True
for t in ["ims", "norisring", "silverstone", "moscowraceway"]:
    a, b = ref[t], new[t]
    same = {k: a.get(k) == b.get(k) for k in ("valid", "reason", "lap2", "s_end", "min_margin")}
    ok &= same["valid"] and same["lap2"] and same["reason"]
    rows.append(dict(track=t, existing={k: a.get(k) for k in ("valid", "reason", "lap2", "s_end", "min_margin")},
                     new={k: b.get(k) for k in ("valid", "reason", "lap2", "s_end", "min_margin")}, identical=same))
out = dict(passed=bool(ok), criterion="valid, reason and lap2 exactly equal (float ==) for all four tracks", rows=rows)
(R / "studies/aux_eval/run/validity_check.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
