# ruler_v3/ -- closed-loop lap simulator, 4-wheel planar model (SDD_v2 Part B s4, Part T)

DRAFT for ruler v2.1 (docs/SDD_v2_1_changes.md item 4; pending the user's s.T.0.6 approval).  SDD_v2 s9 item 13 requires
this file; the frozen v2 tree (tag `ruler-v2-frozen`, h_f `4bbc1e35...`) does not contain it.  The text describes
the code of THIS tree; where v2.1 changed something the paragraph says so.

## Isolated trusted processes

Every trusted Python process runs as `python -I -B` (no cwd / script dir on `sys.path`, no `PYTHON*` variables, no user
site, no bytecode): the scorer, the harness, the integrity checker and pytest.  The human's commands stay as typed
(venv activated):

    python -m ruler_v3.score --method <m> --track <t> [--disturb [K]] [--offmodel] [--generalist] [--practice N]
                             [--official] [--results-dir d] [--seeds-file f]
    python -m harness_v3.leaderboard --mode generalist | --track <t> [--methods A,B] [--K n]
    python -m harness_v3.train_audited --method <m> --mode generalist [--tracks a,b]
    pytest ruler_v3/tests -q
    scripts/check_ruler_v3.sh         # RULER OK <hash> | RULER MODIFIED <files> | RULER UNFROZEN (no RULER_V3.sha256)
    python -I -B ruler_v3/entry.py integrity --candidate        # candidate hash, writes nothing

* `ruler_v3.score` / `harness_v3.leaderboard`, started without `sys.flags.isolated`, re-exec first (before numpy) as
  `[sys.executable, "-I", "-B", <abs>/ruler_v3/entry.py, <module>, *args]`.  `entry.py` accepts only whitelisted modules
  and only isolated state (V2-S3).  Only the first interpreter start-up stage is not isolated (residual risk).
* The controller is not started with `-I` (policies may import sibling modules) but with `-s -B`, through the `-I -B`
  rlimit launcher `ruler_v3/sandbox_launch.py`.  With a usable Landlock + seccomp (`isolation = "landlock"`) the launcher
  confines the controller to writing below its private cwd / TMPDIR and `/dev/null` (s4.3.4), denies it new sockets,
  io_uring, ptrace (seccomp) and, from v2.1, denies it OPENING FOR READING the repo's `.git`, `results_v3`, `report`,
  the in-repo v1 data, the v1 archive, the data of the other TEST tracks, the directories of OTHER methods and studies
  (`methods_v2/*`, `methods/*`, `studies/*`, `.claude/worktrees/*`; the directory holding the controller's own policy file
  stays readable) and the scorer's scratch of other runs (`paddock-logs-*`, `paddock-sbx-*` of concurrent workers,
  `paddock-train-*`, `paddock-numba-*`); directories stay listable, an unlistable directory on the way is handled
  fail-closed instead of aborting (items 6 and 7).  Otherwise the label is `detect-only` and only snapshots, hashes and
  audits remain.
* Training-time Landlock may open the NVIDIA nodes `/dev/nvidia<N>`, `/dev/nvidiactl`, `/dev/nvidia-uvm` (nothing else;
  item 16).  Residual: GPU memory can keep the previous process' data (confidentiality across trainings), and the driver's
  `ioctl` surface is open to the method; scoring never gets these nodes.
* All dependencies live in `.venv` (numpy, scipy, numba, pytest, PyYAML, ...), see `requirements.txt`.
* Test configuration is in scope: `ruler_v3/tests/pytest.ini` and `ruler_v3/tests/conftest.py`.  From v2.1 the session
  refuses to start when `PYTEST_PLUGINS` / `PYTEST_ADDOPTS` is set, a plugin is requested with `-p <plugin>`, another
  configuration file (`-c`) or `-o` is used (item 8).  Not covered: setuptools entry-point plugins (listed in the pytest
  header) and `sitecustomize`.

## Integrity (`ruler_v3/integrity.py`)

Scope: `ruler_v3/ params_v3/ data_v3/ harness_v3/`.  The manifest `RULER_V3.sha256` is `OVERALL` plus one line per file
(sha256, mode, path).  Frozen / unfrozen is decided only by the existence of that file.  A `__pycache__` pyc is benign
only if it is byte-identical to what this interpreter compiles from the (verified) source; any symlink, orphan or
foreign pyc, or non-regular file is `MODIFIED`.  The scorer checks the tree before and after every scoring.
`--candidate` prints the hash of the current tree with the same algorithm and never writes a file.

## Authority of the checks

`scripts/` is outside the hash scope (`check_ruler_v3.sh`, `freeze_ruler_v3.sh`, `check_collect_v2.py`,
`lint_reports_v2.py` are conveniences).  The authority is `ruler_v3/integrity.py` plus the out-of-band hash recorded in
git (`report/freeze_record_v3.txt`) and in the G1 transcript.  Freezing needs the human's G1 approval text.

## Environment fingerprint (not part of the hash)

`integrity.py env-fingerprint` prints the sha256 over the interpreter, `pyvenv.cfg`, every `*.pth` / `sitecustomize*` /
`usercustomize*`, `sys.path` and all installed distributions.  Each run JSON stores it; the leaderboard exits 5 when two
methods of one invocation were scored under different fingerprints.

## Implementation decisions and deviations from SDD_v2

* Test count: SDD s8.5 / s9 item 2 say 92 IDs; `collect_manifest.json` has 93 (v2) and the manifest is authoritative
  (`scripts/check_collect_v2.py`).  v2.1 adds the IDs V2-N1..V2-N8.
* Snapshot ignore list (item 1): `limits.SNAPSHOT_IGNORE` is the list an official scoring needs and is empty;
  the development-host list moved to `limits.SNAPSHOT_IGNORE_DEV` and is used by unofficial scorings only.  An official
  scoring never uses an ignore list; on a busy host it will therefore report `cross_run_state` for foreign writers,
  which is why official scoring is meant for a quiet host (s7.3 (l)).
* Global scoring lock (item 3): `/tmp/paddock-score.lock`.  Opened without `O_CREAT` first (Linux
  `fs.protected_regular` refuses `O_CREAT` on another user's file in `/tmp`), created `0666` when absent, re-checked
  against the path after the flock is won.  Nobody should delete the file; a removal while a scoring holds the lock
  still lets a newcomer lock the new file (residual).
* Audit stream (item 5): every record carries a per-process sequence number, forked children register with
  `proc_start` first, the training process ends with `audit_end`; a gap, an unregistered pid, a missing or inconsistent
  end is an `audit_protocol_violation`.  Registered children without `audit_end` are only reported
  (`audit_children_without_end`).  A training that exits with a non-zero code is `flagged:training_failed` (item 15).
* Eval log (item 9): `evallog.verify` additionally requires the chain to end at its last anchor row; the anchor row is
  written inside the log lock; the leaderboard also compares the anchor file with its committed version
  (`check_anchor_against_git`); `python -m harness_v3.evallog reanchor <N> "<reason>"` is the human's recovery tool for
  an interrupted legitimate append.
* F4 signature scan (item 11): zlib / raw-deflate streams are now unpacked in the container layer.  The other blind spots
  listed in SDD s7.3 (f) remain (see docs/SDD_v2_1_changes.md).

## Residual risks (same-uid host)

The residual risks of SDD_v2 s7.3 and T.7.1 apply unchanged (same uid can read and write most of the user's files,
forge audit records with a consistent sequence, kill or starve the scorer, hold the scoring lock read-only).  Known
and still open after v2.1: `SNAPSHOT_IGNORE_DEV` is a detection hole by construction (unofficial scorings only);
the wall-clock tolerances are provisional until measured on a quiet host (item 2); a lock file deleted under a holder;
a forked child silenced after it registered is indistinguishable from one that ended with `os._exit`; the sequence
counter and the audit module can be rewritten from inside the training process; the anchor file and git history can be
rewritten by the same uid; GPU memory residue; the F4 blind spots above.
