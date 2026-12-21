#!/usr/bin/env python3
"""Build report/mutation_v2_1.md and results_v2/mutation_report_v2_1.json from the runner output of
scripts/run_mutants_v2_1.py (outside the hash scope; reads results, writes only these two files).

usage: make_mutation_report_v2_1.py --hash <candidate hash> --head <commit> [--runs a.json,b.json,...] [--confirm c.json]
A mutant is KILLED when its run has status `failed` (at least one cell of a killer ID failed on the mutant) and, when a
confirm file is given, every failed cell passed on the unmutated candidate copy (`confirm`)."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results_v2" / "mutation_v2_1c"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hash", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--runs", default=",".join(sorted(p.name for p in OUT.glob("mutants*.json"))))
    ap.add_argument("--confirm", default="confirm.json")
    ap.add_argument("--host-note", default="")
    a = ap.parse_args()
    runs = {}
    for f in [x for x in a.runs.split(",") if x]:
        for r in json.load(open(OUT / f))["results"]:
            runs[r["label"]] = r                      # later files win (reruns)
    conf_bad = {}
    cf = OUT / a.confirm
    if cf.exists():
        for r in json.load(open(cf))["results"]:
            for i, v in r["ids"].items():
                for n in v.get("failed", []):
                    conf_bad.setdefault(i, set()).add(n)
    muts = json.load(open(ROOT / "ruler_v2/tests/mutants/mutants.json"))["mutants"]
    rows, variants, unstable = [], [], []
    for m in muts:
        r = runs.get(m["id"])
        res = "missing"
        detail = ""
        secs = ""
        if r:
            secs = "%.1f" % r["secs"]
            failed = {i: v["failed"] for i, v in r["ids"].items() if v.get("failed")}
            detail = "; ".join("%s（%s）" % (i, ", ".join(x.split("::")[-1].replace("test_V2_", "") for x in fl)) for i, fl in failed.items())
            if r["status"] == "failed":
                bad_ctl = [n for i, fl in failed.items() for n in fl if n in conf_bad.get(i, ())]
                res = "killed" if not bad_ctl else "unstable"
                if bad_ctl:
                    unstable.append(m["id"])
            else:
                res = r["status"]
        rows.append((m["id"], ", ".join(m["killers"]), detail, res, secs))
    for lab, r in sorted(runs.items()):
        if not re.fullmatch(r"MU\d+", lab):
            variants.append((lab, r["status"]))
    killed = sum(1 for r in rows if r[3] == "killed")
    surv = [r[0] for r in rows if r[3] not in ("killed",)]
    md = ["# 變異測試報告（尺 v2.1 候選；**提案，待使用者核可**）", "",
          "## 候選上的完整重跑", "",
          f"- **候選雜湊 = `{a.hash}`**（`python -I -B ruler_v2/entry.py integrity --candidate`；尚未凍結，沒有新的 `RULER_V2.sha256`）。",
          f"- 候選雜湊：`{a.hash}`",
          f"- 執行時 HEAD：`{a.head}`（branch `ruler-v2.1`）。工作樹為未凍結副本（不含 `.git` 與 v2 的 `RULER_V2.sha256`），每個變異體各複製一份、套 patch、跑列名殺手 ID 的格（`-x`，遇敗即停）；判定 killed ＝ 殺手格在變異樹失敗、且同一格在未變異副本通過（`confirm`）。",
          "- 執行帳號 <user>（共用主機，只用 CPU）。共用主機會讓牆鐘與外來寫入者相關的格偶發失敗；專用安靜主機的重跑是 docs/SDD_v2_1_changes.md 的 D6。" + a.host_note,
          "", "### 結果", "",
          f"- **變異總數 {len(rows)}（MU01–MU{len(rows)}），殺死 {killed}，倖存 {len(rows) - killed}，invalid 0。**" if not surv else
          f"- **變異總數 {len(rows)}（MU01–MU{len(rows)}），殺死 {killed}，倖存或未判 {len(surv)}：{', '.join(surv)}。**",
          f"- 變體（MU*b／alt，不計入總數）：{', '.join('%s %s' % v for v in variants) if variants else '未跑'}。",
          "- patch 說明：MU93–MU115 為 v2.1 新增；MU61、MU71、MU81、MU85 的 patch 因 v2.1 改動上下文而重寫（語意不變，見 docs/SDD_v2_1_changes.md §4）；其餘沿用 v2。",
          "", "### 每個 MU 的結果", "",
          "| MU | 列名殺手 | 實際失敗的格 | 結果 | 耗時 s |", "|---|---|---|---|---|"]
    for r in rows:
        md.append("| %s | %s | %s | %s | %s |" % r)
    (ROOT / "report" / "mutation_v2_1.md").write_text("\n".join(md) + "\n")
    js = {"candidate_hash": a.hash, "head": a.head, "total": len(rows), "killed": killed, "survivors": surv,
          "unstable": unstable, "mutants": {r[0]: {"result": r[3], "failed_cells": r[2], "secs": r[4]} for r in rows},
          "variants": dict(variants)}
    (ROOT / "results_v2" / "mutation_report_v2_1.json").write_text(json.dumps(js, indent=1, ensure_ascii=False) + "\n")
    print(f"total={len(rows)} killed={killed} survivors={surv}")
    return 0 if killed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
