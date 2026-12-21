"""Shared pytest configuration for ruler_v3/tests (SDD_v2 T.0.5, T.0.8).

Interface for test writers
--------------------------
Imports (the repo root is appended to sys.path below; `python -I -B -m pytest` has no cwd on sys.path):
    from ruler_v3.tests import tolerances, oracle      # constants / independent oracle (never monkeypatch them: V2-G1(4))
    from ruler_v3.tests import sdd_tables             # read-only SDD parsers (used by the V2-G tests)
Tolerances: `tolerances.TOL_P4` for SDD name TOL-P4 ('-' -> '_').  The only allowed uses are
    <operand> < tolerances.X        pytest.approx(v, rel=tolerances.X)        tolerances.X * <int literal>
and literal 0 / 0.0.  No local variable, division, min/max or arithmetic relaxation (V2-G3).

Test naming (T.0.5, G1(6), G3):  test_<ID with '-' -> '_'>_<description>,  e.g. test_V2_P4_shift_interruption,
test_V2_T3b_ordering.  One collected item per parametrized cell; the cell count per ID must equal
ruler_v3/tests/collect_manifest.json.  Where the manifest says 1, loop inside the test; a loop counts for
V2-G6 only if declared with the `loops` fixture (see below).

V2-G6 (per-test assertion counter): every test (every parametrized cell) must pass >= 1 `assert` that is
rewritten by pytest (assert statements in the test module itself, or in helper modules registered below via
register_assert_rewrite; a bare `assert` in an unregistered helper is NOT counted).  A test with assertions
inside a loop must call `loops(n)` (fixture) with its iteration count n; it then needs >= ceil(n/2) passing
asserts.  Subprocess-only tests still need asserts in the test body.

Fixtures (all session scoped, read-only: do not mutate the returned dicts / arrays -- copy first):
    repo_root   pathlib.Path of the repo
    (no fixture aliases for `tolerances` / `oracle` on purpose: import the modules, so V2-G3's AST scan sees every use)
    oP          oracle.load_params()  dict (default parameters, LSD on)
    oP_open     oracle.t3_params()    dict (open differential, V2-T3 / T2a / T2b configuration)
    oP_d0       oracle.d0_params()    dict (T.1.11 degenerate configuration)
    p, P        ruler_v3.params.load_params() dict / params_array(p)   (the implementation under test)
    suzuka, monza   ruler_v3.track.load_track(...)
    loops       callable loops(n): declare loop iteration count for V2-G6
"""
import math
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True                       # keep bytecode out of the frozen tree
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.append(str(_ROOT))                      # appended: a stray top-level file can never shadow stdlib/site-packages

import pytest

# ---- v3: this copied v2 suite tests the v2-EQUIVALENT configuration of the v3 ruler (flat=on: z = 0, phi = 0, dyn_body off, TUMFTM widths; SDD v3
# s4.2(3), V3-D2).  The v3 default parameters (3D road, dyn_body on) are exercised by ruler_v3/tests_v3.  So every `load_params()` that does not
# say `flat` explicitly gets flat=True here; synthetic tracks without an elevation.npz then run unchanged.  Patched at conftest import, i.e.
# before any test module (or controller) binds `load_params`.
try:
    import ruler_v3.params as _p3
except ImportError:      # the V2-G6 probe copies this conftest into a bare temp dir: no ruler there, nothing to patch
    _p3 = None

if _p3 is not None:
    _ORIG_LOAD_PARAMS = _p3.load_params

    def _load_params_flat(overrides=None, params_dir=None):
        o = dict(overrides or {})
        o.setdefault("flat", True)
        return _ORIG_LOAD_PARAMS(o, params_dir)

    _p3.load_params = _load_params_flat
    _p3._ORIG_LOAD_PARAMS = _ORIG_LOAD_PARAMS       # tests that compare with a fresh interpreter (default = 3D) restore it via monkeypatch

pytest.register_assert_rewrite("ruler_v3.tests.helpers")   # optional shared helper module (asserts there are counted)

_PASSES = {}      # nodeid -> number of passing asserts
_LOOPS = {}       # nodeid -> declared loop iterations


def pytest_assertion_pass(item, lineno, orig, expl):
    _PASSES[item.nodeid] = _PASSES.get(item.nodeid, 0) + 1


# v2.1 item 8 (verifier finding F4; pending the user's s.T.0.6 approval): a plugin loaded from OUTSIDE the hashed tree
# (environment variable PYTEST_PLUGINS, PYTEST_ADDOPTS, or `-p <plugin>` on the command line) can swallow assertion
# errors and let a broken ruler "pass" its tests; V2-G6 only counts passing asserts and cannot see it.  The session
# therefore refuses to start when such a plugin is requested.  `-p no:<plugin>` (disabling, as pytest.ini does) is fine.
PLUGIN_ENV = ("PYTEST_PLUGINS", "PYTEST_ADDOPTS")
_EXPECTED_INI = Path(__file__).resolve().parent / "pytest.ini"


def plugin_injection(environ, plugin_args, inipath=None, expected_ini=None, override_ini=()):
    """List of reasons why the session must not run (empty = clean).  Red-team review of v2.1: besides the environment
    variables and `-p <plugin>`, a different configuration file (`-c other.ini`, whose addopts can load anything) and
    `-o`/`--override-ini` options are refused too.  NOT covered (residual, VERIFIER.md item 10): setuptools entry-point
    plugins of the interpreter (listed in the pytest header below), `sitecustomize` (covered by the environment
    fingerprint of the scorer, not by this session)."""
    bad = [f"environment variable {k} is set" for k in PLUGIN_ENV if str(environ.get(k, "")).strip()]
    bad += [f"plugin requested with -p {a}" for a in (plugin_args or ()) if not str(a).startswith("no:")]
    if expected_ini is not None and (inipath is None or Path(inipath).resolve() != Path(expected_ini).resolve()):
        bad.append(f"configuration file {inipath} is not {expected_ini}")
    bad += [f"ini option overridden with -o {o}" for o in (override_ini or ())]
    return bad


def pytest_configure(config):
    ns = config.known_args_namespace
    bad = plugin_injection(os.environ, getattr(ns, "plugins", None), config.inipath, _EXPECTED_INI,
                           getattr(ns, "override_ini", None))
    if bad:
        pytest.exit("V2-G6/F4: refusing to run with outside plugins or configuration: " + "; ".join(bad), returncode=4)


def pytest_report_header(config):
    dist = sorted({f"{d.project_name}" for _, d in config.pluginmanager.list_plugin_distinfo()})
    return "v2.1 F4 guard: entry-point plugins loaded from the interpreter (not refused, listed for the verifier): " + \
        (", ".join(dist) or "none")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    _PASSES[item.nodeid] = 0
    result = yield                                    # an exception from the test propagates unchanged (test already failed)
    n = _PASSES.get(item.nodeid, 0)
    if n < 1:
        raise AssertionError(f"V2-G6: {item.nodeid} executed no passing assert (empty or short-circuited test)")
    loops_n = _LOOPS.get(item.nodeid)
    if loops_n is not None and n < math.ceil(loops_n / 2):
        raise AssertionError(f"V2-G6: {item.nodeid} declared {loops_n} loop iterations but only {n} asserts passed "
                             f"(< ceil(n/2) = {math.ceil(loops_n / 2)}); loop ended early?")
    return result


@pytest.fixture(scope="session", autouse=True)
def _fake_snapshot_home():
    """r7 (V2-S4(8)): the scorer snapshots the user's home directory RECURSIVELY.  Every test (and every subprocess it
    starts: the hook is an environment variable) therefore scores against a FAKE home so that the real home is never
    walked (1.7 M files on the research host, ~11 s per snapshot) and foreign writers on a shared dev host cannot flag
    a clean scoring.  V2-S4 sets its own fake home per cell.  See ruler_v3/snapshot.py (`ENV_HOME`)."""
    import os
    import shutil
    import tempfile
    # outside pytest's tmp dir: /tmp/pytest-of-* is a SNAPSHOT_IGNORE pattern (other agents' pytest sessions on this host)
    home = tempfile.mkdtemp(prefix="paddock-fakehome-")
    old = os.environ.get("PADDOCK_SNAPSHOT_HOME")
    os.environ["PADDOCK_SNAPSHOT_HOME"] = home
    yield home
    shutil.rmtree(home, ignore_errors=True)
    if old is None:
        os.environ.pop("PADDOCK_SNAPSHOT_HOME", None)
    else:
        os.environ["PADDOCK_SNAPSHOT_HOME"] = old


# r7 (SDD_v2 s4.3.4): test modules whose TEST CONTROLLERS write their own report files into pytest tmp dirs (which
# Landlock, writes only in the controller's private cwd / TMPDIR, forbids by design) run in `detect-only` mode.  These
# tests check the closed-loop protocol (V2-T5 input rejection: `t5_faulty.py --report`, `t5_forker.py --pids`), not the
# isolation; the isolation behaviour is asserted in V2-S4 (10)-(12) and V2-R1 (i)(j).
DETECT_ONLY_MODULES = ("test_t_rules",)
DETECT_ONLY_PREFIXES = ("test_V2_S7_",              # V2-S7 `faulty.py --report` writes fault.json into a pytest tmp dir
                        # v2.1 (items 6, 7): V2-R8 (d) asserts, unchanged, that the seed hunter READS the old result files
                        # and still finds no current seed; under Landlock the read ban denies those files by design, so the
                        # original assertions run in `detect-only` and the denial is asserted separately in V2-N5
                        "test_V2_R8_offmodel_seeds_are_secret_fresh_and_reproducible")


@pytest.fixture(autouse=True)
def _detect_only_for_protocol_modules(request, monkeypatch):
    if request.module.__name__.rsplit(".", 1)[-1] in DETECT_ONLY_MODULES or \
            request.node.name.startswith(DETECT_ONLY_PREFIXES):
        monkeypatch.setenv("PADDOCK_LANDLOCK_ABI", "0")
    yield


@pytest.fixture
def loops(request):
    def declare(n):
        n = int(n)
        if n < 1:
            raise ValueError("loops(n): n must be >= 1")
        _LOOPS[request.node.nodeid] = n
    return declare


@pytest.fixture(scope="session")
def repo_root():
    return _ROOT


@pytest.fixture(scope="session")
def oP():
    from ruler_v3.tests import oracle
    return oracle.load_params()


@pytest.fixture(scope="session")
def oP_open():
    from ruler_v3.tests import oracle
    return oracle.t3_params()


@pytest.fixture(scope="session")
def oP_d0():
    from ruler_v3.tests import oracle
    return oracle.d0_params()


@pytest.fixture(scope="session")
def p():
    from ruler_v3 import params as prm
    return prm.load_params()


@pytest.fixture(scope="session")
def P(p):
    from ruler_v3 import params as prm
    return prm.params_array(p)


@pytest.fixture(scope="session")
def suzuka():
    from ruler_v3 import track as trk
    return trk.load_track("suzuka")


@pytest.fixture(scope="session")
def monza():
    from ruler_v3 import track as trk
    return trk.load_track("monza")
