"""P8 G-CAL (a)/(b) probe: run pytest in-process with a recording plugin; for every PASSING assert whose source mentions
`tolerances.` or `thresholds` it stores (test node id, source line, evaluated explanation).  The recorded left-hand value of
`x < tolerances.TOL_*` is the test's own measured error E (max over loop iterations is taken later).  Measurement only: this run is
NOT the official suite run (the suite refuses outside plugins given with -p; an in-process plugin object is not a -p argument).
usage: python3 -I -B scripts/v3/gcal_probe.py OUT.json [pytest args...]      env NUMBA_NUM_THREADS decides the thread count"""
import json, os, re, sys
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import pytest

REC = []


class Probe:
    def pytest_assertion_pass(self, item, lineno, orig, expl):
        if 'tolerances.' in orig or re.search(r'\bT(6|7|12|13)\[', orig):
            REC.append(dict(node=item.nodeid, line=lineno, orig=orig.strip()[:300], expl=expl.strip()[:400]))


if __name__ == '__main__':
    out = sys.argv[1]
    rc = pytest.main(sys.argv[2:], plugins=[Probe()])
    json.dump(REC, open(out, 'w'), indent=0)
    print('probe records', len(REC), 'rc', int(rc))
    sys.exit(int(rc))
