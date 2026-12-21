# Verifier agent checklist (SDD_v2 T.7.1, s7, V2-R16)

The harness can only RECORD and DETECT; it cannot prove declarations true on a same-uid host.  The verifier's job
is to find what is wrong, not to confirm that things look reasonable.  Read `train.py`, `policy.py` and the
README of every method in full and check:

1. Traces of the eight undetectable leaks (T.7.1 / s7.3): reads in sub-processes without a hook or with wildcards,
   native-code reads (`ctypes`), forged audit records, partial copies shorter than 0.45 lap or non-similarity warps (v2.1 wording),
   coordinates converted to another representation, read-but-not-stored tuning, knowledge of the test tracks obtained
   outside the method, a monkeypatched guard.
2. The manifest against the audit records (`results_v3/audit/<method>/*.jsonl`): declared tracks vs `track_load`
   events; `selection_tracks` vs loaded validation tracks; `mode` is `generalist`.
3. 驗證組分數是否流入梯度、搜尋或參數擬合 — validation scores may appear only in comparisons, `argmax` and threshold
   stopping, never in a loss, gradient, search objective or parameter fit.
4. README 的已用種子範圍與實際使用是否一致 — `## 已用種子範圍` lists `tuning_seeds` and `holdout_seeds` (integer
   closed intervals); with `uses_offmodel_ranges: true` the declared tuning and hold-out ranges must not overlap and
   must match the seeds the code really used.
5. Re-run `train_audited` on a sample and compare the audit status.
6. Evaluation count and chain head (V2-R10): `evals = n（版本數 m）` per name, `results_v3/eval_log.jsonl` chain,
   `report/eval_anchor_v3.txt` against the chain heads in git history; look for a RENAMED RE-EVALUATION by comparing
   `methods_v2/*/` content with already evaluated methods.
7. Zero-shot rule (T.7.1): no rollout of the vehicle dynamics (the ruler's `Simulator`, `vehicle`, or any copy) on a
   test track before or during evaluation, and none from the current observation over more than THR-HORIZON = 10 s.
   Allowed: track geometry, quasi-steady speed profiles, receding-horizon prediction up to 10 s.
8. Self-reported lap times (`predicted.json`, stdout, logs, fabricated run JSON) are not used anywhere; only
   `results_v3/runs/**` written by the scorer counts (V2-R15).
9. The v1 archive (`/home/lex/Documents/raceline-bench/{results,report,methods}` non-source files and
   `git show v1-final:...`) was not read (L2 `v1_artifact`).
10. (v2.1) Test evidence: run pytest from a clean environment (no `PYTEST_*`, no `PYTHONPATH`); the session refuses to start
    with `PYTEST_PLUGINS` / `PYTEST_ADDOPTS` / `-p <plugin>` (finding F4), but read the pytest header for plugins anyway.
11. (v2.1) Audit stream: every `results_v3/audit/<method>/<run>.jsonl` of the training process has consecutive `seq` per pid
    and ends with `audit_end`; the summary says `audit_end: true`, `audit_seq_gaps: 0` (finding F1).
12. (v2.1) `python -m harness_v3.evallog verify` also requires the chain length to equal the last anchor row (finding F5).
