# Ruler v3

The 3D version of the ruler (slope, banking, track width): its checks before the freeze and the final re-run plan.

- [`v3_banking_audit.md`](v3_banking_audit.md): Are the extreme banking angles on the high-quality elevation tracks real? A spot check.
- [`v3_d13_prototype.md`](v3_d13_prototype.md): Can the optimal-control expert handle 3D on one track? A prototype on Zandvoort (D13).
- [`v3_d13_zandvoort_homotopy.json`](v3_d13_zandvoort_homotopy.json): Numbers behind v3_d13_prototype.md: the solver steps from flat to full 3D.
- [`v3_b8_sensitivity.md`](v3_b8_sensitivity.md): How much does the 3D lap time depend on body-roll parameters that have no published source? (V3-B8)
- [`v3_b8_sensitivity.json`](v3_b8_sensitivity.json): Numbers behind v3_b8_sensitivity.md.
- [`v3_mutation_p2.md`](v3_mutation_p2.md): If a bug is planted in the new 3D physics, do the v3 tests catch it? (P2)
- [`v3_mutation_p3.md`](v3_mutation_p3.md): The same question for the track-width rules. (P3)
- [`v3_mutation_p4.md`](v3_mutation_p4.md): The same question for the body-roll dynamics. (P4)
- [`v3_mutation_p5.md`](v3_mutation_p5.md): If a guard is deleted from the harness, do the tests notice? (P5)
- [`v3_p8_criteria.md`](v3_p8_criteria.md): What must v3 pass before it is frozen? Criteria written before any of the checks ran (P8).
- [`v3_p8_fix_criteria.md`](v3_p8_fix_criteria.md): Criteria for the extra round of checks added after review.
- [`v3_p8_report.md`](v3_p8_report.md): Did v3 pass its last checks before the freeze? (P8)
- [`v3_p8_tol_s_abs_prereg.md`](v3_p8_tol_s_abs_prereg.md): How would the one wall-clock tolerance that came out red be re-measured? Fixed in advance.
- [`v3_p9_final_criteria.md`](v3_p9_final_criteria.md): How is the final full re-run of v3 after the freeze judged? (P9; no valid result yet)

Kept in `code/`:

- [`code/report/freeze_record_v3.txt`](../../code/report/freeze_record_v3.txt): The freeze record of ruler v3. It stays in `code/report/` because the frozen tests and `check_ruler_v3.sh` read it there.
- [`code/report/v3_s0_sign_check.txt`](../../code/report/v3_s0_sign_check.txt): Symbolic check that the 3D equations match the published paper. Kept in `code/report/` because `code/docs/V3_S0.sha256` lists it.
