# Ruler v2.1

How the simulator and scoring rules used for all results were built, tested, attacked and frozen.

- [`decisions_v2.md`](decisions_v2.md): Which design decisions were taken for ruler v2, when, and on what grounds (parameter freeze, tolerance approvals, the freeze).
- [`p0_tracks.md`](p0_tracks.md): What do the 25 imported track centrelines look like: lengths, curvature spikes and closure checks?
- [`calibration_v2.md`](calibration_v2.md): Pointer only: the calibration report the specification asks for is gcal_v2.md.
- [`gcal_v2.md`](gcal_v2.md): How were the test tolerances set? Measured error of each physics and scoring check, and the tolerance derived from it (G-CAL).
- [`gcal_v2_1_walltime.md`](gcal_v2_1_walltime.md): How tight can the four wall-clock tolerances be for v2.1? A re-measurement and the values it allowed.
- [`measured_errors_v2.md`](measured_errors_v2.md): On the first full test run, how far below its tolerance did each check land?
- [`g1_summary_v2.md`](g1_summary_v2.md): Is ruler v2 ready to freeze? The review summary prepared for the owner, with the evidence for each open item (gate G1).
- [`g1_item29_check.md`](g1_item29_check.md): Did the late revisions of the test specification actually reach the tests and the code? (G1 item 29)
- [`g1_post_freeze_v2.md`](g1_post_freeze_v2.md): After the freeze, does the frozen tree pass every item of the definition of done? The output of each check.
- [`mutation_v2.md`](mutation_v2.md): If a bug is planted in the frozen v2 ruler, does the test suite catch it? Mutation test results.
- [`mutation_v2_1.md`](mutation_v2_1.md): The same mutation test, rerun on the v2.1 candidate.
- [`pytest_v2_1.md`](pytest_v2_1.md): Does the v2.1 candidate pass the full test suite?
- [`verifier_v2.md`](verifier_v2.md): Can a controller cheat the scorer? An independent attack test against the guards, item by item.
- [`equiv_v20_v21_8e99db80.md`](equiv_v20_v21_8e99db80.md): Do v2.0 and the final v2.1 give the same reference laps? A row-by-row comparison of existing outputs.
- [`lap2_equiv_v2_1.md`](lap2_equiv_v2_1.md): Is the reference lap on all 25 tracks bit-for-bit the same in v2 and the v2.1 candidate?
- [`freeze/`](freeze/): What did the terminal show when ruler v2 was frozen? Hashes of all three rulers before and after the freeze.

Kept in `code/`:

- [`code/report/freeze_record_v2.txt`](../../code/report/freeze_record_v2.txt): The freeze record of ruler v2 (the approved hashes). It stays in `code/report/` because the frozen tests read it there.
- [`code/report/eval_anchor_v2.txt`](../../code/report/eval_anchor_v2.txt): The anchor of the evaluation log. It stays in `code/report/` because the frozen harness reads it there.
