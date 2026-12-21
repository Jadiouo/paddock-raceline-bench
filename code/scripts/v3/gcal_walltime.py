"""P8-7/P8-8 (local only): V2-S5 timing helper run N times (default 5) -> M and the SDD_v2 s.T.0.9 rule values for TOL-S-*.
`bench_s5.py` modes inproc / closed / cold exactly as test_V2_S5 calls them (fresh interpreter, NUMBA_NUM_THREADS=1).
Also records per-run host load.  python3 -I -B scripts/v3/gcal_walltime.py OUT.json [N]"""
import json, math, os, shutil, subprocess, sys, tempfile, time
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
from pathlib import Path
from ruler_v3.tests.test_s_runtime import copy_scope      # same scope-copy helper as the test (imports pytest only)

N = int(sys.argv[2]) if len(sys.argv) > 2 else 5
out = Path(sys.argv[1])
tmp = Path(tempfile.mkdtemp(prefix='p8walltime-', dir=os.environ.get('TMPDIR')))
# same as the suite's autouse fixture (ruler_v3/tests/conftest.py _fake_snapshot_home): the scorer snapshots $HOME recursively
# (1.7 M files on this host -> tens of seconds); the test hook PADDOCK_SNAPSHOT_HOME points it at an empty fake home.
os.environ['PADDOCK_SNAPSHOT_HOME'] = tempfile.mkdtemp(prefix='paddock-fakehome-')
scope = copy_scope(tmp / 'scope' / 'tree')


def bench(mode, extra_env=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON') and k != 'NUMBA_CACHE_DIR'}
    env['NUMBA_NUM_THREADS'] = '1'
    env.update(extra_env or {})
    r = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'ruler_v3', 'tests', 'bench_s5.py'), mode, str(tmp), str(scope)],
                       cwd=str(tmp), env=env, capture_output=True, text=True, timeout=1500)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def ceilx(x, q):
    return math.ceil(x / q - 1e-12) * q


reps = []
for i in range(N):
    load = open('/proc/loadavg').read().split()[:3]
    t0 = time.time()
    a = bench('inproc'); c = bench('closed')
    cdir = tmp / f'numba_cold{i}'
    d = bench('cold', {'NUMBA_CACHE_DIR': str(cdir)})
    reps.append(dict(load=load, secs=round(time.time() - t0, 1),
                     ratio_d0=a['t_v2_d0'] / a['t_v1'], ratio_step=(a['t_v2'] / a['n_steps_v2']) / (a['t_v1'] / a['n_steps_v1']),
                     ratio_closed=c['W_v2'] / c['W_v1'], t_d0=a['t_v2_d0'], t_default=a['t_v2'], t_v1=a['t_v1'], W_v2=c['W_v2'], W_v1=c['W_v1'],
                     cold=d['cold_s'], n_steps_v2=a['n_steps_v2']))
    print(json.dumps(reps[-1]), flush=True)
M = dict(ratio=max(max(r['ratio_d0'], r['ratio_step'], r['ratio_closed']) for r in reps),
         abs=max(max(r['t_d0'], r['t_default']) for r in reps), cl=max(r['W_v2'] for r in reps), cold=max(r['cold'] for r in reps))
rule = dict(TOL_S_RATIO=ceilx(1.5 * M['ratio'], 0.5), TOL_S_ABS=ceilx(1.5 * M['abs'], 0.1), TOL_S_CL=ceilx(1.5 * M['cl'], 5), TOL_S_COLD=ceilx(1.5 * M['cold'], 10))
cur = dict(TOL_S_RATIO=4.0, TOL_S_ABS=0.5, TOL_S_CL=10.0, TOL_S_COLD=20.0)
res = dict(N=N, reps=reps, M=M, rule_value=rule, current=cur, within={k: rule[k] <= cur[k] for k in cur})
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps(dict(M=M, rule=rule, current=cur, within=res['within'])))
shutil.rmtree(tmp, ignore_errors=True)
