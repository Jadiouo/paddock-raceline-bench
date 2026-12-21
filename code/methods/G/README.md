# G: the student and its training code

The network in the case study was trained with this code: behaviour cloning, then eight DAgger rounds. It was trained three times (seeds 0, 1 and 2). What it achieved is in [`docs/case_study.md`](../../../docs/case_study.md).

| File | What it does |
|---|---|
| `obs_lib.py` | The 33 inputs, the rule-based gearbox, the limits on the outputs, and the network in NumPy. Shared by training and scoring. |
| `dagger.py` | Collects data (the teacher drives, then the student drives while the teacher labels) and fits the network. |
| `train.py` | Runs the stages and picks the saved version on the four validation tracks. |
| `teach.py`, `teacher/` | The teacher: a time-varying LQR that follows a stored optimal plan. |
| `aux_tracks.py`, `mirror.py` | Loads the extra tracks; mirrors tracks left to right. |
| `env.py` | Wraps the frozen simulator for training. |
| `policy.py` | The controller that is scored. |
| `bshield.py`, `vmodel.py`, `refctl.py`, `shield_config.json` | The safety layer: predict five seconds ahead, and hand over to the cautious controller if needed. |
| `eval_shield.py`, `teacher_eval.py`, `teacher_lap.py`, `diag_*.py` | Evaluation and diagnostics. |
| `ppo.py`, `tdyn.py`, `tenv.py`, `vec.py`, `finetune.py`, `equiv.py`, `bench.py` | A reinforcement-learning stage on a batched simulator. The network in the case study did not go through it, but `ppo.py` also defines the network class that `train.py` uses in every stage. |
| `tests/` | Unit tests. Some need the teacher's plans. |

The settings of the recorded run are in [`code/studies/rg2_eval/run/cmds/run_w8.sh`](../../studies/rg2_eval/run/cmds/run_w8.sh) and its log in [`train_log.jsonl`](../../studies/rg2_eval/run/v_w8/train_log.jsonl). `train_config.json` belongs to an earlier run. Training cannot be repeated from this repository alone, because most of the teacher's plans and the extra tracks are not included. The weights of the three training runs are in `code/studies/rg2_eval/run/v_w8*/policy_alone.npz`, and the plans for Melbourne and Sepang in `teacher/plans/`; the [quick start](../../README.md#quick-start) uses them to replay two failures.
