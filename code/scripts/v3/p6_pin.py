"""P6: pin T_QSS (flat and 3D, independent point-mass QSS on the fixed centre line) per track -> ruler_v3/tests_v3/pinned_tracks3.json.
Test-group values are included (they are derived from the geometry and elevation only, no controller, no result)."""
import json, os, sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import numpy as np
import ruler_v3.params as p3, ruler_v3.track as t3
from ruler_v3 import qss3d
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
p = p3.load_params()
out = {}
for n in sorted(os.listdir(os.path.join(ROOT, 'data_v3', 'tracks'))):
    tr = t3.load_track(n); e = tr.elev; z = np.zeros(tr.N)
    out[n] = dict(length=float(tr.length), T_lim=float(t3.time_limit_s(tr)),
                  T_qss_flat=qss3d.lap_time(p, tr.s, tr.kappa, z, z, z),
                  T_qss_3d=qss3d.lap_time(p, tr.s, tr.kappa, np.arctan(np.tan(e['mu'])), e['phi'], e['kappa_v']))
json.dump(out, open(os.path.join(ROOT, 'ruler_v3', 'tests_v3', 'pinned_tracks3.json'), 'w'), indent=1, sort_keys=True)
print(len(out), 'tracks pinned')
