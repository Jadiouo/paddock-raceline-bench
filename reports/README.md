# Reports

Paths in these reports that do not start with `reports/` or `docs/` are relative to [`code/`](../code/README.md).
Some reports say "the paper": an earlier, longer write-up that is not included. [`docs/case_study.md`](../docs/case_study.md) and [`docs/evidence.md`](../docs/evidence.md) replace it.
Most reports are written in Traditional Chinese.
Some reports name working files from development (logs, plans, scratch folders) that are not published.
[`PATHS.tsv`](PATHS.tsv) maps each report's development path to its path here.

| Topic | What it covers | Files |
|---|---|---:|
| [`follow-up-experiments/`](follow-up-experiments/README.md) | **Start here.** The studies behind the case study: how the network did on the tracks it trained on, where it fails, and the explanations that were tested. The folder's README answers each in a line or two, in English. | 27 |
| [`summary/`](summary/README.md) | The closing report of the main project, the noise levels, and a list of every run. Written before the follow-up studies, so it does not contain the training-track finding. | 3 |
| [`ruler-v2/`](ruler-v2/README.md) | How the simulator and scoring rules used for all results were built, tested, attacked and frozen. | 18 |
| [`student/`](student/README.md) | How the student network was trained, on which tracks, and how it did. | 12 |
| [`final-test/`](final-test/README.md) | The one evaluation on the four held-back test tracks. | 5 |
| [`realism/`](realism/README.md) | How the simulated car compares with real GT3 lap times, and the attempt to calibrate it. | 7 |
| [`ruler-v3/`](ruler-v3/README.md) | The 3D version of the ruler (slope, banking, track width): its checks before the freeze and the final re-run plan. | 14 |
| [`figures/`](figures/README.md) | Figures of ruler v2: the tracks, lap times, calibration, vehicle behaviour, robustness and compute time. |
