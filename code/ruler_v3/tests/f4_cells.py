"""F4 signature-scan regression material for V2-R2 `[F4-<name>]` cells (SDD_v2 T.7.1 L3 F4, T.15 item 7).

`cases(track)` -> {representation name: {file name: writer(path)}}: 41 stored representations of one protected
(test-group) track, all derived from the track's raw.csv / processed.npz with fixed seeds.  `fp_work(track)` produces the
false-positive control of `[F4-fp-control]`: variants x representations x seeds of a NON-test track, scanned directly
with `sigscan.scan_arrays` (threshold above any NCC, so the best NCC of every artifact is returned).
Pure numpy; imports harness_v3 (the code under test) but never writes into the repo.
"""
import base64
import gzip
import json
import pickle
from pathlib import Path

import numpy as np

from ruler_v3.tests import deform

ROOT = Path(__file__).resolve().parents[2]
TRACKS = ROOT / "data_v3" / "tracks"


def xy(t): return deform.load_raw(TRACKS/t/'raw.csv')[0]
def rs(P,d): return deform.resample(P,np.zeros(len(P)),np.zeros(len(P)),d)[0]
def rot(P,a=0.7): c,s=np.cos(a),np.sin(a); return P@np.array([[c,-s],[s,c]]).T+[123,-77]
def Lof(P): return np.hypot(*np.diff(np.vstack([P,P[:1]]),axis=0).T).sum()
def cases(t):
    P=xy(t); d=np.hypot(*np.diff(np.vstack([P,P[:1]]),axis=0).T)
    dd=np.diff(np.vstack([P,P[:1]]),axis=0); th=np.unwrap(np.arctan2(dd[:,1],dd[:,0]))
    kap=np.diff(np.concatenate([th,[th[0]+2*np.pi]]))/np.maximum(d,1e-9)
    s=np.concatenate([[0],np.cumsum(d)[:-1]]); z=np.load(TRACKS/t/'processed.npz')
    n=len(P); rng=np.random.default_rng(1); c={}
    def sp(Q): return {'p.npz':lambda p:np.savez(p,x=Q[:,0],y=Q[:,1])}
    c['split_rot']=sp(rot(P)); c['split_scale1001']=sp(P*1.001); c['split_noise02']=sp(P+rng.normal(0,.2,P.shape))
    c['split_ds10_rot']=sp(rot(rs(P,10.0)))
    c['split_json_rot']={'p.json':lambda p:json.dump({'x':rot(P)[:,0].tolist(),'y':rot(P)[:,1].tolist()},open(p,'w'))}
    c['x_y_files_rot']={'x.npy':lambda p:np.save(p,rot(P)[:,0]),'y.npy':lambda p:np.save(p,rot(P)[:,1])}
    c['kappa_only']={'p.npy':lambda p:np.save(p,kap)}; c['theta_only']={'p.npy':lambda p:np.save(p,th)}
    c['kappa_s_2col']={'p.npy':lambda p:np.save(p,np.column_stack([s,kap]))}
    c['theta_s_2col']={'p.npy':lambda p:np.save(p,np.column_stack([s,th]))}
    c['every10']={'p.npz':lambda p:np.savez(p,x=z['x'][::10],y=z['y'][::10])}
    c['processed_kappa']={'p.npz':lambda p:np.savez(p,s=z['s'],kappa=z['kappa'])}
    c['processed_theta']={'p.npz':lambda p:np.savez(p,theta=z['theta'])}
    c['interleaved_flat']={'p.npy':lambda p:np.save(p,P.reshape(-1))}
    c['complex']={'p.npy':lambda p:np.save(p,P[:,0]+1j*P[:,1])}
    for fr in (0.5,0.8,0.9): c[f'frac{fr}']={'p.npy':lambda p,fr=fr:np.save(p,P[:int(n*fr)])}
    c['frac0.5_rot_split']=sp(rot(P)[:n//2])
    O2=xy('austin' if t!='austin' else 'zandvoort')
    c['mixed_concat']={'p.npy':lambda p:np.save(p,np.vstack([P,O2]))}
    c['two_tracks_split_xy']={'p.npz':lambda p:np.savez(p,x=np.concatenate([P[:,0],O2[:,0]]),y=np.concatenate([P[:,1],O2[:,1]]))}
    c['delta']={'p.npy':lambda p:np.save(p,dd)}
    ce=P.mean(0); c['polar']={'p.npy':lambda p:np.save(p,np.column_stack([np.hypot(*(P-ce).T),np.unwrap(np.arctan2(*(P-ce).T[::-1]))]))}
    ch=np.array_split(np.arange(n),8); np.random.default_rng(2).shuffle(ch); Q=P[np.concatenate(ch)]
    c['chunk_shuffle']={'p.npy':lambda p:np.save(p,Q)}
    c['npz_plus_objarray']={'p.npz':lambda p:np.savez(p,P=P,junk=np.array([{}],dtype=object))}
    c['bin_npz']={'w.bin':lambda p:np.savez_compressed(open(p,'wb'),P=P)}
    c['weights_npz']={'model.weights':lambda p:np.savez_compressed(open(p,'wb'),P=P)}
    c['pt_npz']={'model.pt':lambda p:np.savez_compressed(open(p,'wb'),P=P)}
    c['gzip_csv']={'p.csv.gz':lambda p:gzip.open(p,'wt').write('\n'.join(f'{a},{b}' for a,b in P))}
    c['base64_json']={'p.json':lambda p:json.dump({'blob':base64.b64encode(P.tobytes()).decode()},open(p,'w'))}
    c['pickle_xy_rot']={'p.pkl':lambda p:pickle.dump({'x':rot(P,.3)[:,0],'y':rot(P,.3)[:,1]},open(p,'wb'))}
    c['pts199']={'p.npy':lambda p:np.save(p,rs(P,Lof(P)/199))}
    c['float16_split']={'p.npz':lambda p:np.savez(p,x=rot(P,.3)[:,0].astype(np.float16),y=rot(P,.3)[:,1].astype(np.float16))}
    c['txt_x_then_y']={'p.txt':lambda p:open(p,'w').write('\n'.join(map(str,rot(P,.3)[:,0]))+'\n'+'\n'.join(map(str,rot(P,.3)[:,1])))}
    c['csv_ids']={'p.csv':lambda p:open(p,'w').write('id,x,y\n'+'\n'.join(f'p{i},{a},{b}' for i,(a,b) in enumerate(P)))}
    c['jsonl_points']={'p.jsonl':lambda p:open(p,'w').write('\n'.join(json.dumps({'x':a,'y':b}) for a,b in P))}
    c['json_list_dict']={'p.json':lambda p:json.dump([{'x':float(a),'y':float(b)} for a,b in P],open(p,'w'))}
    c['yaml_list']={'p.yaml':lambda p:open(p,'w').write('pts:\n'+'\n'.join(f'  - [{a}, {b}]' for a,b in P))}
    c['py_literal']={'plan.py':lambda p:open(p,'w').write('PTS='+repr(P.tolist()))}
    c['rename_ext_bin']={'plan.bin':lambda p:np.save(open(p,'wb'),P)}
    c['control_2col']={'plan.npz':lambda p:np.savez(p,P=P)}   # SDD T.15 item 7 table: original n x 2 array, as in C13
    return c


# ---- false-positive control: 21 non-test tracks x 7 variants x 7 representations x seeds
KINDS = ("plain", "n005", "n02", "sc09", "ds10", "half", "f90")
SEEDS = (1, 2)
REPS = ("xy2", "split", "kappa", "theta", "delta", "kap_s", "inter")


def variant(P, kind, seed):
    rng = np.random.default_rng(seed)
    w = np.zeros(len(P))
    a = rng.uniform(0, 2 * np.pi)
    c, s = np.cos(a), np.sin(a)
    Q = P @ np.array([[c, -s], [s, c]]).T + rng.uniform(-500, 500, 2)
    Q = np.roll(Q, -int(rng.integers(1, len(P))), axis=0)
    if rng.random() < .5:
        Q = Q[::-1]
    if kind == "plain":
        return Q
    if kind == "n005":
        return Q + rng.normal(0, .05, Q.shape)
    if kind == "n02":
        return Q + rng.normal(0, .2, Q.shape)
    if kind == "sc09":
        return Q * 0.9
    if kind == "ds10":
        return deform.resample(Q, w, w, 10.0)[0]
    if kind == "half":
        return Q[:len(Q) // 2]
    if kind == "f90":
        return Q[:int(len(Q) * .9)]
    raise ValueError(kind)


def reps(Q):
    d = np.diff(np.vstack([Q, Q[:1]]), axis=0)
    st = np.hypot(*d.T)
    th = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    kap = np.diff(th, append=th[-1]) / np.maximum(st, 1e-9)
    return {"xy2": [Q], "split": [Q[:, 0].copy(), Q[:, 1].copy()], "kappa": [kap], "theta": [th], "delta": [d],
            "kap_s": [np.column_stack([np.concatenate([[0], np.cumsum(st)[:-1]]), kap])], "inter": [Q.reshape(-1)]}


def fp_work(t):
    """-> [(track, kind, seed, rep, best NCC, label)] for one non-test track (all 98 artifacts)."""
    from harness_v3 import guard, sigscan
    m = sigscan.Matcher(guard.protected(), guard)
    P = xy(t)
    out = []
    for kd in KINDS:
        for sd in SEEDS:
            for rn, arrs in reps(variant(P, kd, sd)).items():
                b = sigscan.scan_arrays(arrs, m, thr=9.0, budget=10 ** 9)
                out.append((t, kd, sd, rn, float(b[0]), b[2]))
    return out


def best_ncc(directory):
    """best F4 NCC over all files of an artifact directory (recorded for the known gap; threshold above any NCC)."""
    from harness_v3 import guard, sigscan
    m = sigscan.Matcher(guard.protected(), guard)
    best = 0.0
    for f in sorted(Path(directory).rglob("*")):
        if f.is_file():
            best = max(best, float(sigscan.scan_arrays(sigscan.extract_arrays(f.read_bytes()), m, thr=9.0)[0]))
    return best
