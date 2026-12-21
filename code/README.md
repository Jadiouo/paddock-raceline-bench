# code

This folder holds the simulator, the scoring rules, the track data and the training code.

**You only need the folders ending in `_v2`.** Every result in the case study uses them. v1 stays because v2 imports parts of it. v3 is an unfinished extension with no valid result, and nothing in the case study depends on it.

Folder names and nesting are
exactly as they were during development, because the SHA-256 lists and the programs depend on these paths.

## Quick start

Tested on Linux with Python 3.12; the official score needs Linux. Set up once, from the repository root:

    cd code
    python3 -m venv .venv
    .venv/bin/pip install numpy==2.4.6 scipy==1.17.1 numba==0.68.0 PyYAML==6.0.2 matplotlib==3.10.9

### Replay the network's two failures

    .venv/bin/python -B studies/failure_traces/run_traces.py
    .venv/bin/python -B studies/failure_traces/plot_failures.py

The first command replays all three training runs at Melbourne and Sepang, checks the four recorded failures against the stored results, and ends with `ALL MATCH`. The second draws the two figures of the case study into `studies/failure_traces/`. Together they take under a minute.

### Get an official score

This drives the cautious reference controller for two laps of Silverstone and scores the second, then checks ten runs with disturbances:

    find ruler harness params data ruler_v2 harness_v2 params_v2 data_v2 -type f -exec chmod 664 {} +
    mkdir -p /tmp/paddock-home /tmp/paddock-results
    PADDOCK_SNAPSHOT_HOME=/tmp/paddock-home .venv/bin/python -m ruler_v2.score \
        --method reference --track silverstone --results-dir /tmp/paddock-results

The last command takes up to a minute and prints a line like this:

    RULER2 sha256=8e99db80fce9 | track=silverstone | method=reference | valid=True | lap2=184.486 s | ...

- `lap2` is the scored lap. Any folder name under `data_v2/tracks/` works as `--track`.
- The `chmod` line is needed because the scorer also checks file modes, and Git does not keep them.
- `PADDOCK_SNAPSHOT_HOME` points the scorer at an empty folder. Without it, the scorer lists your whole home folder before and after the run, to catch a controller that leaves files behind. That can take minutes and prints nothing.

The network's recorded results on all its tracks, one row per run and track, are in [`../reports/follow-up-experiments/hold_check/results.json`](../reports/follow-up-experiments/hold_check/results.json).

## Folders by version

| | v1 | v2.1 | v3 |
|---|---|---|---|
| What it is | Single-track car model, 2 tracks. Kept for reference. | Four-wheel flat model, 25 tracks. All results in the case study use this one. | Adds slope, banking and track width. Frozen, but its final re-run has no valid result yet. |
| Simulator and scoring rules | `ruler/` | `ruler_v2/` | `ruler_v3/` |
| Evaluation harness | `harness/` | `harness_v2/` | `harness_v3/` |
| Car parameters and tolerances | `params/` | `params_v2/`, `ruler_v2/tests/tolerances.py` | `params_v3/`, `ruler_v3/tests/tolerances.py` |
| Track data | `data/` | `data_v2/` | `data_v3/` |
| SHA-256 list | `RULER.sha256` (`aa6403fe`) | `RULER_V2.sha256` (`8e99db80`) | `RULER_V3.sha256` (`a43491db`) |

## Other folders

- `methods/`: the controllers that can be scored. `reference/` is the cautious reference controller. `G/` is the code that trains the student (imitation learning, the safety layer, the optimal-control expert's driver). `G_alone/` is the student without the safety layer.
- `methods_v2/`: `Gw8_alone/`, the scoring entry for the student that was evaluated on the test tracks. It is the same network as training run 0 below; the weights are not repeated in this folder.
- `studies/`: research code that is not scored.
  - `B_study/`: the optimal-control benchmark that computes the fastest lap on each track, and its plans (`plans*/`).
  - `B_study_v3/`: the same for the 3D ruler.
  - `G_eval/`: scoring and comparing student versions.
  - `rg2_eval/`: evaluating the second-round students, with the log of one training run and the weights of all three (`run/v_w8*/policy_alone.npz`, runs 0, 1 and 2).
  - `rg2_diag/`: the follow-up diagnostics (D1, D2, E0 to E2).
  - `rg2_warm/`: the warm-start experiment for the expert (R2).
  - The analyses after the main result (reports in [`../reports/follow-up-experiments/`](../reports/follow-up-experiments/README.md)). Their `run/` folders (raw outputs, weights, logs), pre-registered plans and launch scripts (`run*.sh`) are not included, so the scripts need the missing inputs to run. `failure_traces/` is the exception: it runs as is.
    - `aux_eval/`: How often does the network finish the 234 extra tracks it practised on?
    - `teacher_ceiling/`: How many of those tracks can the expert itself finish under the same conditions?
    - `difficulty/`: Is finishing a track related to its geometry?
    - `failure_location/`: Where along the track do failed runs end?
    - `hold_check/`: Does it matter that training holds a command for 5 control steps but scoring issues a new one every step?
    - `consistent_rate/`: Does retraining with matched query rates fix it?
    - `prev_command/`: Does the network lean on its own previous command?
    - `ten_tracks/`: Is it enough to teach two more of the never-trained tracks?
    - `train_coverage/`: Is the training data sparse along the extra tracks?
    - `failure_traces/`: replays two failures and draws the figures of the case study.
- `scripts/`: checks, freezing, data import and report building.
  - top level: ruler checks (`check_ruler*.sh`, `verify_ruler_public.py`), freezing (`freeze_ruler*.sh`), track import (`p0_*`), figure and report builders, calibration against real laps (`fidelity_*`).
  - `rg2/`: building the 300 practice tracks and running the expert on them (local, remote and cloud runners).
  - `v3/`: elevation data import, 3D checks, mutation tests and the v3 re-run scripts.
- `docs/`: the specifications. `SDD.md` is v1, `SDD_v2*.md` is v2 and its changes, `sdd_v3_*.md` is v3. Most are in Traditional Chinese.
- `report/`: only files whose paths are fixed by a SHA-256 list or read by the frozen code. All other reports are in [`../reports/`](../reports/README.md).

## Checking the frozen files

Content check, works on any copy. Run from the repository root:

    python3 code/scripts/verify_ruler_public.py

It fails if a frozen file was changed, removed or added. The 32 v3 files of the 4 test tracks are reported as withheld, because they are deliberately not published.

Full check. Every list records file mode `0664`, and Git does not keep that mode, so set it first. Run inside `code/`:

    find ruler harness params data ruler_v2 harness_v2 params_v2 data_v2 \
         ruler_v3 harness_v3 params_v3 data_v3 -type f -exec chmod 664 {} +
    scripts/check_ruler.sh       # RULER OK aa6403fe...
    scripts/check_ruler_v2.sh    # RULER OK 8e99db80...

The full v3 check cannot pass here. The v3 data of the 4 test tracks is not in this repository, so `scripts/check_ruler_v3.sh` reports those 32 files as missing. The content check covers every v3 file that is present.

## Not included

- The weights from the other experiments, and those of the versions chosen for use with the safety layer.
- The expert's plans used for training, except Melbourne and Sepang, and the practice tracks.
- The raw output of each scoring run and of each study under `studies/`.
- The pre-registered plans and the launch scripts (`run*.sh`) of the studies.
- The v3 data of the 4 test tracks.
- The archive folder of the first version.
- The development history.

## What will not run as is

Some tests need the first version's archive at a fixed path, a Linux kernel with Landlock, and a second user account. Training needs all of the expert's plans and the practice tracks, which are not here. The remote and cloud runners refer to machines that are not available. The numbers in the reports are recorded results; running the tests does not regenerate them.
