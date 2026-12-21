"""P8 cross-machine reproducibility probe (no GPU, ~1 min).  Prints one JSON object: for non-test tracks, the lap2 (repr) and the
sha256 of the full record log of (a) ruler_v2 reference lap, (b) ruler_v3 flat lap, (c) ruler_v3 default-params lap, (d) the
ruler_v3 reference-controller lap on the A tier.  Same script on two machines -> compare the JSON.
python3 -I -B scripts/v3/repro_check.py > out.json   (run from the repo root; test-group tracks are never touched)"""
import hashlib, json, os, platform, sys
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
import numpy as np
import numba, llvmlite, scipy
import ruler_v2.params as p2, ruler_v2.sim as s2, ruler_v2.track as t2
import ruler_v3.params as p3, ruler_v3.sim as s3, ruler_v3.track as t3
from ruler_v2.controllers.reference import ReferenceController as R2
from ruler_v3.controllers.reference import ReferenceController as R3

C_TRACKS = ["brandshatch", "ims", "sakhir", "hockenheim"]
A_TRACKS = ["zandvoort", "silverstone", "austin"]


def dig(r):
    return dict(valid=bool(r["valid"]), lap2=repr(float(r["lap2"])), log=hashlib.sha256(np.ascontiguousarray(r["log"]).tobytes()).hexdigest()[:24])


out = dict(env=dict(numpy=np.__version__, numba=numba.__version__, llvmlite=llvmlite.__version__, scipy=scipy.__version__,
                    python=platform.python_version(), machine=platform.machine(), cpu=[l.split(':')[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')][0]))
for n in C_TRACKS:
    r2 = s2.run_policy(R2(n).act, t2.load_track(n), p2.load_params(), record=True)
    r3f = s3.run_policy(R2(n).act, t3.load_track(n), p3.load_params({"flat": True}), record=True)
    r3d = s3.run_policy(R2(n).act, t3.load_track(n), p3.load_params(), record=True)
    a, b, c = dig(r2), dig(r3f), dig(r3d)
    out[n] = dict(v2=a, v3_flat=b, v3_default=c, v2_eq_v3_flat=a == b, v2_eq_v3_default=a == c)
for n in A_TRACKS:
    r = s3.run_policy(R3(n).act, t3.load_track(n), p3.load_params(), record=True)
    out[n] = dict(v3_ref=dig(r))
print(json.dumps(out, indent=1, sort_keys=True))
