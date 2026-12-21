"""Training loss at the first and the last epoch of every stage, for the nine runs of this study.

Reads only run/arm<A|C|B>_s<seed>/train_log.jsonl (fields loss_first, loss_last). Prints a Markdown table to stdout.
Usage: python -B studies/consistent_rate/train_loss_table.py > studies/consistent_rate/train_loss_table.md
"""
import json, os
here = os.path.dirname(os.path.abspath(__file__))
stages = ["bc"] + [f"dagger{i}" for i in range(1, 9)]
print("# Consistent-rate retraining: training loss by stage\n")
print("Added on 2026-12-02, after the results of this study were known; this tabulation is not part of the analysis plan and is descriptive.\n")
print("Source: `run/arm<arm>_s<seed>/train_log.jsonl`, fields `loss_first` and `loss_last` (training loss at the first and the last epoch of the fit of a stage). "
      "Script: `studies/consistent_rate/train_loss_table.py`; it only reads these files. Values are multiplied by 1,000. No held-out loss was recorded.\n")
print("| arm | seed | " + " | ".join(stages) + " | lower at the last epoch in every stage |")
print("|---|---|" + "---|" * (len(stages) + 1))
for arm in "ACB":
    for seed in (0, 1, 2):
        rows = [json.loads(l) for l in open(os.path.join(here, "run", f"arm{arm}_s{seed}", "train_log.jsonl"))]
        assert len(rows) == 9, (arm, seed, len(rows))
        cells = [f"{r['loss_first']*1e3:.2f} → {r['loss_last']*1e3:.2f}" for r in rows]
        ok = all(r["loss_last"] < r["loss_first"] for r in rows)
        print(f"| {arm} | {seed} | " + " | ".join(cells) + f" | {'yes' if ok else 'no'} |")
