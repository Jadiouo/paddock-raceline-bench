"""P8-5/P8-6: turn gcal_probe JSON records into a per-constant table.
For every passing `assert LHS <op> RHS` that mentions a registered constant (tolerances.NAME, or T6/T7/T12/T13[key]) it parses the evaluated
sides from pytest's explanation.  margin = allowance / error  (RHS/LHS for `<`,`<=`; LHS/RHS for `>`,`>=`), minimum over all passing asserts.
SDD_v2 s.T.0.9 rule check (class B k=10, class C k=4): passes when margin >= k, i.e. the registered value is not smaller than the rule value.
python3 -I -B scripts/v3/gcal_analyze.py OUT.json probe1.json [probe2.json ...]"""
import json, re, sys, os
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
from ruler_v3.tests import tolerances as TL
CLS = getattr(TL, 'CLASS', {})
NUM = r'[-+]?(?:\d+\.?\d*(?:[eE][-+]?\d+)?|inf|nan)'


def num(s):
    m = re.findall(NUM, s.replace('np.float64(', '(').replace('np.float32(', '('))
    return float(m[-1]) if len(m) == 1 or (len(m) >= 1 and re.fullmatch(r'\s*\(?\s*' + NUM + r'\s*\)?\s*', s)) else None


rows = {}
for f in sys.argv[2:]:
    for r in json.load(open(f)):
        o, e = r['orig'], r['expl'].split('\n')[0].strip()
        names = re.findall(r'tolerances\.(\w+)', o) + ['T%s[%s]' % (a, b) for a, b in re.findall(r'\bT(6|7|12|13)\[[\'"](\w+)[\'"]\]', o)]
        m = re.match(r'^\(?\s*(.*?)\s+(<=|>=|<|>)\s+(.*?)\s*\)?$', e)
        if not names or not m:
            continue
        L, op, R = num(m.group(1)), m.group(2), num(m.group(3))
        if L is None or R is None or L != L or R != R:
            continue
        if op in ('<', '<='):
            err, allow = abs(L), abs(R)
        else:
            err, allow = abs(R), abs(L)
        margin = allow / err if err > 0 else float('inf')
        for n0 in names[:1]:
            fn = re.sub(r'\[.*', '', r['node'].split('::')[-1]).replace('test_', '', 1)
            n = n0 + ('(T3e)' if n0 == 'TOL_T3C' and 'T3e' in r['node'] else '(T3c)' if n0 == 'TOL_T3C' else '') + '@' + fn[:40]
            d = rows.setdefault(n, dict(const=n, cls=CLS.get(n0.replace('_', '-')), base=n0, n=0, max_err=0.0, min_margin=float('inf'), allow=allow, op=op, tests=set()))
            d['n'] += 1
            d['max_err'] = max(d['max_err'], err)
            if margin < d['min_margin']:
                d['min_margin'], d['allow'], d['worst_test'], d['worst_line'] = margin, allow, r['node'], r['orig'][:120]
            d['tests'].add(r['node'].split('::')[-1][:50])
K = {'B': 10.0, 'C': 4.0}
out = []
for n, d in sorted(rows.items()):
    d['tests'] = sorted(d['tests'])[:4]
    k = K.get(d['cls'])
    d['k'] = k
    d['rule_ok'] = None if k is None else bool(d['min_margin'] >= k)
    d['exception'] = {'TOL_T3C(T3e)@' + d['const'].split('@')[-1]: '', 'x': ''}.get('x') or ({'TOL_T3C(T3e)': 'SDD_v2 r8 (T.16 item 1): 2nd single exception, value kept 5e-3, not relaxed', 'THR_T3D_UNST': 'SDD_v2 r7: single exception (not calibrated)'}.get(d['const'].split('@')[0]))
    d['not_calibrated'] = d.get('base') in ('TOL_M_L', 'TOL_M_W', 'TOL_M_X', 'TOL_M_HDG', 'THR_MARGIN', 'THR_LAP_LO', 'THR_LAP_HI', 'THR_T3S_HI', 'TOL_R_COV', 'TOL_R_CORR', 'THR_SIG', 'THR_T3D_UNST')
    if d['not_calibrated']:
        d['rule_ok'] = None
    out.append(d)
json.dump(out, open(sys.argv[1], 'w'), indent=1)
for d in out:
    print(f"{d['const']:<22}{str(d['cls']):<5}n={d['n']:<5}maxE={d['max_err']:.3e} allow={d['allow']:.3e} min_margin={d['min_margin']:.3g} k={d['k']} rule_ok={d['rule_ok']}")
