# ruler/ -- closed-loop lap simulator (SDD v0.3 §4)

## Isolated trusted processes

Every trusted Python process runs as `python -I -B` (no cwd / script dir on `sys.path`, no `PYTHON*` variables,
no user site, no bytecode): the scorer, the harness, the integrity checker and pytest. The human's commands stay
exactly as typed (venv activated):

    python -m ruler.score --method <m> --track <t> [--disturb [K]] [--policy p] [--results-dir d]
    python -m harness.leaderboard --track <t> [--methods A,B] [--K n]
    pytest ruler/tests -q
    scripts/check_ruler.sh            # RULER OK <hash> | RULER MODIFIED <files> | RULER UNFROZEN
    python -B -m ruler.track --track <t>                         # regenerate processed.npz + meta.json

* `ruler.score` / `harness.leaderboard`, when started without `sys.flags.isolated`, **re-exec first, before importing
  anything else from the repo** (before numpy), as `[sys.executable, "-I", "-B", <abs>/ruler/entry.py, <module>, *args]`.
  `ruler/entry.py` appends the repo root to `sys.path` explicitly (at the END, so a stray root-level file never shadows the
  stdlib or an installed package) and runs the module as `__main__`. Only the interpreter start-up of that first
  stage is not isolated (a `usercustomize.py` / `sitecustomize.py` / `.pth` the human's own interpreter loads runs there);
  the only repo code imported in it is the package `__init__` (`ruler/__init__.py` or the empty `harness/__init__.py`), whose
  *benign* pyc python may write into `__pycache__` (excluded from the hash, see Integrity below). The run JSON records `"isolated": true` and `"env_fingerprint"`.
* The harness scores each method with `<abs python> -I -B <abs>/ruler/entry.py ruler.score ...`, fixed `PATH`,
  an empty temp `HOME`, absolute `bash`/`python`.
* `scripts/check_ruler.sh` is a <=10-line wrapper: `$REPO/.venv/bin/python -I -B ruler/integrity.py "$@"`.
* `.venv/bin/pytest` (and `py.test`) is a launcher: `python -I -B -m pytest "$@"` (also `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`).
  pip overwrites it when pytest is (re)installed: re-create it. Test config is in scope: `ruler/tests/pytest.ini`
  (`-p no:metadata -p no:cacheprovider --import-mode=importlib`; no `.pytest_cache` inside the hashed tree) and
  `ruler/tests/conftest.py` (appends the repo root to `sys.path`, `dont_write_bytecode`). `pytest ruler/tests` finds that ini first
  (rootdir = `ruler/tests`); there is no repo-root `pytest.ini` / `conftest.py`.
* All dependencies live in `.venv` itself (numpy, scipy, matplotlib, pytest, PyYAML, numba, casadi, coverage), so `python -I`
  works (the user site is disabled under `-I`; the system site-packages stay, see the fingerprint). See `requirements.txt`.
* The controller is **not** started with `-I` (policies may import sibling modules), but with `-s -B`, through the
  `-I -B` rlimit launcher `ruler/sandbox_launch.py`.

Integrity (`ruler/integrity.py`): a pyc under `__pycache__/` is *benign* and excluded from the hash only if it is
named `<src>.<cache_tag>.pyc`, `<src>.py` exists beside it and the pyc is byte-for-byte what this interpreter
produces by compiling that (verified) source today (timestamp header = current mtime/size, or hash-based header;
co_filename must resolve to that source). Orphan / stale / tampered / wrong-tag / `.opt-1` pycs, anything else in
`__pycache__`, any pyc outside `__pycache__` and any symlink make `scripts/check_ruler.sh` and the scorer report
MODIFIED. `-B` keeps the tree clean. (Limit: `marshal.loads` is applied to the pyc to
read its co_filename; a hostile pyc could crash the checker, never execute code.)

## Authority of the checks

`scripts/` is **outside** the SDD §4.7 hash scope (`ruler/**`, `params/**`, `data/**`, `harness/**`); `check_ruler.sh` and
`freeze_ruler.sh` are conveniences and could be edited. The real authority is `ruler/integrity.py` (in scope, also used by the
scorer before and after every scoring) plus the **out-of-band hash** of `RULER.sha256` recorded in git and in the G1 transcript.

## Environment fingerprint (not part of RULER.sha256)

`python -I -B ruler/integrity.py env-fingerprint` (or `scripts/check_ruler.sh env-fingerprint`) prints JSON with `sha256` over:
the interpreter path and its sha256 (+ version, prefix, `pyvenv.cfg` hash); every `*.pth`, `sitecustomize*`, `usercustomize*`
(top level of every directory on `sys.path` except the repo root) with its sha256; the `sys.path` directories; and all installed
distributions with versions (`importlib.metadata`). Every run JSON stores it as `env_fingerprint`; `harness.leaderboard` prints
the first 12 chars in its header and exits **5** (writes nothing) if two methods of one invocation were scored under different
fingerprints. The scope of `RULER.sha256` is fixed by the SDD, so this is deliberately separate. It detects startup-hook and
distribution-version changes, **not** arbitrary edits inside installed packages.

## Residual risks (same-uid host)

* `results/` is writable by controllers (same uid): earlier run records, logs and the leaderboard can be altered or deleted
  by a controller; only tampering with the frozen tree is detected, not tampering with `results/`.
* A shared `/tmp` allows state across runs (a controller can leave files for a later controller or trusted process that reads `/tmp`).
* `.venv` is writable by a controller. The env fingerprint detects added/changed `.pth` and `*customize*` files and changed
  distribution versions, but not arbitrary edits inside packages.
* Same-uid persistence outside the hash scope (`~`, `scripts/`, repo-root files, `.venv`) can affect later trusted processes
  that do not isolate themselves; the first stage of a plain `python -m ...` start-up is exactly that exposure.
* **The out-of-band hash is the trust anchor:** compare `RULER OK <hash>` with the hash recorded in git / the G1 transcript, from
  a shell and interpreter you trust.
* Controller replies are parsed with `json.loads`: **duplicate JSON keys resolve to the last value**, and **extra keys are ignored**
  (only `delta` and `Fx` are read).

`ruler.score` stdout: line 1 the `RULER ...` summary, line 2 `JSON <path>`. Exit 0 if a scoring completed (even
with an invalid lap), 2 bad arguments, 3 integrity failure before scoring (`RULER MODIFIED ...`).
`--disturb` without a value (or absent) takes K from `params/disturbance.yaml`; an integer overrides it; 0 = none.

## Deviations / interpretations of SDD

* **a_x for load transfer (§4.2).** a_x = v̇x − vy·r, the CG longitudinal acceleration in the body frame
  (= sum of body-x forces / m). It is held constant inside an RK4 step; after each step the new value is the
  RK4-weighted mean (k1+2k2+2k3+k4)/6 of the stage values. In a steady turn with body slip a_x = −vy·r ≠ 0
  (≈ 1.8 m/s² at the T3 limit), i.e. cornering moves load rearward; the T3 analytic includes this.
* **Fz ≥ 0 clamp** and **μ(Fz) ≥ 0 clamp**; `max(vx, 1)` in `P_max/vx` (only reachable in already-invalid
  states, vx < 5 m/s).
* **F_roll** is a constant force opposing motion (consistent with the T1 formula).
* **First-response startup grace.** The 1 s per-response limit (§4.3) applies to every reply; the first reply
  (and the init write) additionally gets `STARTUP_GRACE_S` = 20 s for interpreter/numpy import, because the
  protocol has no ready handshake.
* **Input tolerance TOL = 1e-9** on every limit comparison (range and rate), purely for float round-off of
  JSON round trips. Non-numbers (bool, str, null, list), non-finite numbers and numbers not representable as
  float (huge ints) are `malformed_output`, never clipped.
* **First control step** is rate-checked against delta_prev = 0 and Fx_prev = 0.
* **Strict request/response.** Exactly one reply line per obs. Any byte already received after the reply, or
  pending on the pipe before the next obs / end message is sent, is `malformed_output`. Lines > 1 MiB likewise.
* **Reference point** is the CG; margin = w_side(s) − width/2 − |n|. **min_margin is the minimum over both laps**
  of the standard run (`min_margin_lap2` is stored in the JSON too).
* **Lap time** = t(s_unw crosses 2L) − t(s_unw crosses L), crossing instants linearly interpolated inside the
  1 ms step; each crossing latches only the first time it happens; the run ends at the second.
  The crossing at t = 0 (start) is the first crossing of s = 0.
* **Rule 4** is two checks: the windowed projection hitting the first/last window sample
  (`progress_outside_window`), and progress falling > 5 m behind the maximum so far (`progress_backward_gt_5m`).
* **Disturbance v0**: v0 + sign·U[0,1] (sign ±1 with p = 1/2), per `params/disturbance.yaml`.
* **Seeds** are drawn with `secrets` in the scorer, kept only in memory and written to results/ after scoring.
  `run_id` is `secrets.token_hex(8)`; stderr logs are written to a private temp dir (outside results/) and moved
  into `results/logs/` afterwards.
* **Sandbox.** Controller: own session, cwd = fresh empty temp dir (HOME/TMPDIR too), scrubbed env,
  `RACELINE_ROOT` (not secret) for absolute-path reads of `data/` and `params/`, rlimits (AS 4 GiB,
  NPROC = user tasks + 64, FSIZE 8 MiB, no core), whole process tree killed after the run (killpg + /proc walk
  incl. orphans adopted via PR_SET_CHILD_SUBREAPER), `PR_SET_DUMPABLE=0` on the scorer (failures are written to
  the JSON `warnings`). If `bwrap` works the controller runs under it (read-only repo, private /tmp, no
  results/, `--unshare-pid --die-with-parent`); **on this host bwrap exists but user namespaces are denied, so
  there is no filesystem isolation**: a same-uid controller CAN write into the repo. This is detected, not
  prevented: the scorer hashes the tree (ruler/integrity.py, also used by check_ruler.sh) before and after the
  runs and marks every run invalid (`ruler_modified`) on any change. The bwrap code path is untested on this host.
* **Residual risks.** A same-uid controller can still read world-readable files (`/proc/<ppid>/cmdline`, repo,
  previous results), and can write anywhere the uid can write outside the frozen tree (e.g. other users' dirs,
  `~`); only tampering with the frozen tree is detected.
* **numba cache** is a private per-process directory (never shared with controllers, never inside the repo).

## T3 definition of mu_eff and observations

T3 compares the measured maximum steady lateral acceleration on R = 100 m with (a) the refined analytic and (b) the
SDD closed form `a = mu_eff (m g + F_down)/m`, both asserted < 3 %. mu_eff for (b) is
`(mu_f Fz_f + e_r mu_r Fz_r) / (Fz_f + Fz_r)` where
* mu_i = mu0 (1 + k_mu (Fz_i - Fz0)/Fz0) is the load-sensitive friction of axle i at the *steady loads*
  (static + downforce(v*) + longitudinal transfer of the steady a_x = -vy r);
* e_r = sqrt(1 - (Fx_r/(mu_r Fz_r))^2) is the friction-ellipse reduction of the rear axle from the rear drive force
  that the x-balance needs in the steady turn (drag + roll + Fy_f sin(delta) + the cornering drag m a_x of the body
  slip angle); the front axle has Fx_f = 0 (e_f = 1);
* the weaker axle limits: the refined analytic takes min(front capacity, rear capacity) with Fy_f = m a lr/L,
  Fy_r = m a lf/L from yaw/lateral balance (rear-limited here, front at ~99 % of its limit).
Observation (not asserted): with e_r = 1 (ignoring the ellipse use of the drive force) the SDD form is ~3.2 % above the
measured limit (1.4465 vs 1.4053 effective mu); with the ellipse it is +0.26 %.
