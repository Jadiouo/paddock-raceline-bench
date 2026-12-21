"""Mutation run for the v3-specific physics (SDD v3 T-10: >= 25 new mutants, 100% killed; survivors must be proven equivalent).
Each mutant = one textual replacement in one file of a private COPY of ruler_v3 (the repo is never touched); tests = ruler_v3/tests_v3
except the slow V3-D2 25-track sweep.  Single process.   python3 -I -B scripts/v3/run_mutants.py [id ...]"""
import json, os, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PY = os.path.join(os.path.dirname(os.path.dirname(ROOT)), '..', '.venv', 'bin', 'python')
PY = os.environ.get('MU_PY', '<REPO>/.venv/bin/python')
V = 'ruler_v3/vehicle.py'
M = [  # (id, file, old, new)
 ('M01', V, "Ns = m * (((g * T3[T_CMU]) * T3[T_CPHI])", "Ns = m * ((g * T3[T_CPHI])"),
 ('M02', V, "Ns = m * (((g * T3[T_CMU]) * T3[T_CPHI])", "Ns = m * ((g * T3[T_CMU])"),
 ('M03', V, "((vx * vx + vy * vy) * T3[T_KN]))\n    else:", "((vx * vx) * T3[T_KN]))\n    else:"),
 ('M04', V, "Ns = m * (((g * T3[T_CMU]) * T3[T_CPHI]) + ((vx * vx + vy * vy) * T3[T_KN]))", "Ns = m * (((g * T3[T_CMU]) * T3[T_CPHI]) - ((vx * vx + vy * vy) * T3[T_KN]))"),
 ('M05', V, "gx = -P[P_G] * smu ", "gx = P[P_G] * smu "),
 ('M06', V, "gy = P[P_G] * cmu * sphi ", "gy = -P[P_G] * cmu * sphi "),
 ('M07', V, "gy = P[P_G] * cmu * sphi ", "gy = P[P_G] * sphi "),
 ('M08', V, "tx = gx * cpr + gy * spr", "tx = gx * cpr - gy * spr"),
 ('M09', V, "ty = -gx * spr + gy * cpr", "ty = gx * spr + gy * cpr"),
 ('M10', V, "psirel = psi - T3[T_TH] ", "psirel = psi + T3[T_TH] "),
 ('M11', V, "vt = vx * cpr - vy * spr ", "vt = vx * cpr + vy * spr "),
 ('M12', V, "vl = vx * spr + vy * cpr", "vl = vx * spr - vy * cpr"),
 ('M13', V, "exh0 = cmu * cth", "exh0 = cth"),
 ('M14', V, "eyh0 = smu * sphi * cth - cphi * sth", "eyh0 = smu * sphi * cth + cphi * sth"),
 ('M15', V, "eyh1 = smu * sphi * sth + cphi * cth", "eyh1 = smu * sphi * sth - cphi * cth"),
 ('M16', V, "ldot = vt / (1.0 - T3[T_N] * oz)", "ldot = vt / (1.0 + T3[T_N] * oz)"),
 ('M17', V, "sdot = ldot * cmu ", "sdot = ldot / cmu "),
 ('M18', V, "thd = T3[T_KH] * sdot ", "thd = T3[T_KH] * ldot "),
 ('M19', V, "corr = sdot * (T3[T_KH] - oz / cmu)", "corr = sdot * (T3[T_KH] - oz)"),
 ('M20', V, "if smu != 0.0 or sphi != 0.0:", "if smu != 0.0:"),
 ('M21', V, "f = (sw - i * ds) / ds", "f = 0.0"),
 ('M22', V, "RS[0] = s0 + cc * (a1[8] + 2.0 * a2[8] + 2.0 * a3[8] + a4[8])", "RS[0] = s0"),
 ('M23', V, "road_at(E, ds, N, L, s0 + h2 * a1[8], T3)", "road_at(E, ds, N, L, s0, T3)"),
 ('M24', V, "RS[1] = n0 + cc * (a1[9] + 2.0 * a2[9] + 2.0 * a3[9] + a4[9])", "RS[1] = n0"),
 ('M25', V, "Fzr = Ns * lf / L +", "Fzr = m * g * lf / L +"),
 ('M26', V, "ndot = vl ", "ndot = vt "),
 ('M27', 'ruler_v3/road.py', "kg = kappa_h * (cmu * cmu)", "kg = kappa_h * cmu"),
 ('M28', 'ruler_v3/road.py', "Oz = kg * cphi - kappa_v * sphi", "Oz = kg * cphi + kappa_v * sphi"),
 ('M29', 'ruler_v3/road.py', "kn = kappa_v * cphi + kg * sphi", "kn = kappa_v * cphi - kg * sphi"),
 ('M30', 'ruler_v3/road.py', "Ox = None if dphi_ds is None else dphi_ds * cmu - kg * np.tan(mu)", "Ox = None if dphi_ds is None else dphi_ds - kg * np.tan(mu)"),
 ('M31', 'ruler_v3/params.py', "v[P_GRAV] = 1.0 if p[\"gravity\"] else 0.0", "v[P_GRAV] = 1.0"),
 ('M32', 'ruler_v3/sim.py', "phi = e[\"phi\"] if p[\"bank\"] else zeros", "phi = e[\"phi\"]"),
 ('M33', 'ruler_v3/sim.py', "kv = e[\"kappa_v\"] if p[\"normal_curv\"] else zeros", "kv = e[\"kappa_v\"]"),
 ('M34', 'ruler_v3/sim.py', "mu = e[\"mu\"] if p[\"gravity\"] else zeros", "mu = e[\"mu\"]"),
 ('M35', 'ruler_v3/sim.py', "<= 0.0:\n                S[S_AIR] += 1.0", "< -1e30:\n                S[S_AIR] += 1.0"),
 ('M36', 'ruler_v3/sim.py', "S[S_AIR] += 1.0", "S[S_AIR] += 0.0"),
 ('M37', V, "        if P[P_GRAV] != 0.0:\n            gx", "        if True:\n            gx"),
 ('M39', V, "            if tx != 0.0:\n                vxd = vxd + tx", "            vxd = vxd + tx"),
 ('M40', V, "            if ty != 0.0:\n                vyd = vyd + ty", "            vyd = vyd + ty"),
 ('M41', V, "        if corr != 0.0:\n            psid = r + corr", "        psid = r + corr"),
 ('M42', 'ruler_v3/sim.py', "if self.P[prm.P_USE3D] != 0.0:\n            if getattr(track, 'elev', None) is None:", "if False:\n            if getattr(track, 'elev', None) is None:"),
 ('M43', 'ruler_v3/track.py', "if a.shape != (N,):", "if False:"),
 ('M44', 'ruler_v3/track.py', "if not np.isfinite(a.astype(np.float64)).all():", "if False:"),
 ('H01', 'harness_v3/guard.py', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz", "PROVENANCE.json")', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "PROVENANCE.json")'),
 ('H02', 'harness_v3/guard.py', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz", "PROVENANCE.json")', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz")'),
 ('H03', 'harness_v3/audit.py', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz", "PROVENANCE.json")   #', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "PROVENANCE.json")   #'),
 ('H04', 'harness_v3/audit.py', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz", "PROVENANCE.json")   #', 'PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz")   #'),
 ('H05', 'harness_v3/audit.py', 'for k in range(1, 8):', 'for k in range(1, 1):'),
 ('H06', 'harness_v3/audit.py', 'ELEV_TOL_MU = 5e-7 ', 'ELEV_TOL_MU = 1e-12 '),
 ('H07', 'harness_v3/audit.py', 'elif len(nums) and any(_find_window(nums, w, tl)', 'elif False and any(_find_window(nums, w, tl)'),
 ('H08', 'harness_v3/audit.py', ' or any(_find_window(arr, w, max(tl, 1e-6 if al == 4 else 0.0)) for w, tl in d.get("elev", ())):', ':'),
 ('H09', 'harness_v3/train_audited.py', 'for d in (".git", "results_v3", "report", ".scratch")]', 'for d in (".git", "results_v3", "report")]'),
 ('H10', 'ruler_v3/sandbox_launch.py', '"report", "data", ".scratch")]', '"report", "data")]'),
 ('H11', 'ruler_v3/sandbox_launch.py', 'for t in sorted(splits.TEST) if t != track]', 'for t in sorted(splits.TEST)]'),
 ('H12', 'harness_v3/guard.py', '        if f.is_file() and _sha(f) in prot["files"]:', '        if False and _sha(f) in prot["files"]:'),
 ('H13', 'ruler_v3/sim.py', 'if p["elev_variant"] == "common" and not p["flat"]:', 'if False:'),
 ('H14', 'ruler_v3/sim.py', 'e["mu_common"] if p["gravity"] else zeros, zeros, zeros, track.ds)', 'e["mu"] if p["gravity"] else zeros, zeros, zeros, track.ds)'),
 ('H15', 'ruler_v3/sim.py', 'used = bool(self.P[prm.P_USE3D] != 0.0 and', 'used = bool(True and'),
 ('H16', 'harness_v3/leaderboard.py', 'return str(np.load(f)["source_tier"])', 'return "A"'),
 ('H17', 'harness_v3/leaderboard.py', '"ruler_version", "source_tier",\n})', '"ruler_version",\n})'),
 ('B01', 'ruler_v3/params.py', "kphi = m_ * h_phi / Gr + m_ * g_ * h_phi", "kphi = m_ * h_phi / Gr"),
 ('B02', 'ruler_v3/params.py', "v[P_CPHI] = 2.0 * p[\"roll_damping_ratio\"] * np.sqrt(kphi * ixs)", "v[P_CPHI] = p[\"roll_damping_ratio\"] * np.sqrt(kphi * ixs)"),
 ('B03', 'ruler_v3/params.py', "ixs = m_ * p[\"roll_gyration_radius_m\"] ** 2", "ixs = m_ * p[\"roll_gyration_radius_m\"]"),
 ('B04', 'ruler_v3/params.py', "h_phi = h_ - (p[\"lr\"] * p[\"h_rf\"] + p[\"lf\"] * p[\"h_rr\"]) / L_", "h_phi = h_ + (p[\"lr\"] * p[\"h_rf\"] + p[\"lf\"] * p[\"h_rr\"]) / L_"),
 ('B05', 'ruler_v3/params.py', "Gr = p[\"roll_gradient_deg_per_g\"] * (np.pi / 180.0) / g_", "Gr = p[\"roll_gradient_deg_per_g\"] * (np.pi / 180.0)"),
 ('B06', V, "rhs = P[P_M] * P[P_HPHI] * ay - P[P_KPHI]", "rhs = P[P_M] * ay - P[P_KPHI]"),
 ('B07', V, "- P[P_CPHI] * T3[T_PHIBD] - P[P_IXS] * phr", "- P[P_CPHI] * T3[T_PHIBD] + P[P_IXS] * phr"),
 ('B08', V, "phr = (vx * vx + vy * vy) * T3[T_D2PHI] + ax * T3[T_DPHI]", "phr = (vx * vx + vy * vy) * T3[T_D2PHI]"),
 ('B09', V, "rhs = rhs + P[P_HPHI] * Ns * T3[T_PHIB]", "rhs = rhs - P[P_HPHI] * Ns * T3[T_PHIB]"),
 ('B10', V, "        if P[P_GROLL] != 0.0:\n            rhs", "        if True:\n            rhs"),
 ('B11', V, "Ns = P[P_M] * (((P[P_G] * T3[T_CMU]) * T3[T_CPHI]) + ((vx * vx + vy * vy) * T3[T_KN]))\n        phr", "Ns = P[P_M] * P[P_G]\n        phr"),
 ('B12', V, "Mel = P[P_KPHI] * T3[T_PHIB] + P[P_CPHI] * T3[T_PHIBD]", "Mel = P[P_KPHI] * T3[T_PHIB]"),
 ('B13', V, "dFf = rho_f * Mel / P[P_TF] +", "dFf = Mel / P[P_TF] +"),
 ('B14', V, "dFr = rho_r * Mel / P[P_TR] + (lf / L) * m * ay * P[P_HRR] / P[P_TR]", "dFr = rho_r * Mel / P[P_TR] + (lr / L) * m * ay * P[P_HRR] / P[P_TR]"),
 ('B15', V, "T3[T_PHIB] = pb0 + h2 * a1[11]", "T3[T_PHIB] = pb0"),
 ('B16', V, "RS[3] = pb0 + cc * (a1[11] + 2.0 * a2[11] + 2.0 * a3[11] + a4[11])", "RS[3] = pb0"),
 ('B17', V, "            RS[4] = pd0 + cc * (a1[12] + 2.0 * a2[12] + 2.0 * a3[12] + a4[12])", "            RS[4] = pd0"),
 ('B18', 'ruler_v3/road.py', "d2 = t[\"cmu\"] * t[\"cmu\"] * d2phi_ds2 - t[\"cmu\"] * t[\"smu\"] * dmu_ds * dphi_ds", "d2 = d2phi_ds2"),
 ('B19', 'ruler_v3/road.py', "d1 = dphi_ds * t[\"cmu\"] ", "d1 = dphi_ds "),
 ('B20', 'ruler_v3/params.py', "v[P_DYNBODY] = 1.0 if (p[\"dyn_body\"] and not p[\"flat\"]) else 0.0", "v[P_DYNBODY] = 1.0 if p[\"dyn_body\"] else 0.0"),
 ('B21', V, "        if P[P_DYNBODY] != 0.0:\n            # SDD v3 s3.5: elastic", "        if True:\n            # SDD v3 s3.5: elastic"),
 ('B22', V, "phibdd = rhs / P[P_IXS]", "phibdd = rhs / P[P_M]"),
 ('B23', V, "phibd_ = T3[T_PHIBD]", "phibd_ = 0.0"),
 ('B24', 'ruler_v3/sim.py', "        S[S_PHIB] = RS[3]\n", "        S[S_PHIB] = 0.0\n"),
 ('B25', 'ruler_v3/vehicle.py', "        pos_f = dFf >= 0.0\n        pos_r = dFr >= 0.0", "        pos_f = ay >= 0.0\n        pos_r = pos_f"),
 ('B26', 'ruler_v3/vehicle.py', "        pos_r = dFr >= 0.0", "        pos_r = dFf >= 0.0"),
 ('W01', 'ruler_v3/sim.py', 'track.wL = np.ascontiguousarray(track.elev["wL3"], dtype=np.float64)', 'track.wL = np.ascontiguousarray(track.elev["wR3"], dtype=np.float64)'),
 ('W02', 'ruler_v3/sim.py', 'track.wR = np.ascontiguousarray(track.elev["wR3"], dtype=np.float64)', 'track.wR = track.wR'),
 ('W03', 'ruler_v3/sim.py', 'if self.p.get("width_source", "tumftm") == "override":', 'if self.p.get("width_source", "tumftm") != "override":'),
 ('W04', 'ruler_v3/sim.py', 'margin = w - hw - abs(n)', 'margin = w - abs(n)'),
 ('W05', 'ruler_v3/sim.py', 'w = wl if n >= 0.0 else wr', 'w = wr if n >= 0.0 else wl'),
 ('W06', 'ruler_v3/sim.py', '        if margin < 0.0:\n            return OFF_TRACK', '        if margin < -0.01:\n            return OFF_TRACK'),
 ('W07', 'ruler_v3/sim.py', "if getattr(track, \"elev\", None) is None:\n                raise ValueError(f\"track {track.name!r} has no elevation.npz but width_source=override\")", "if False:\n                raise ValueError(f\"track {track.name!r} has no elevation.npz but width_source=override\")"),
 ('M38', V, "    if P[P_USE3D] != 0.0:\n        Ns = m", "    if False:\n        Ns = m"),
]
def make_root(mid, fil, old, new):
    d = os.path.join(ROOT, '.scratch', 'mut', mid)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    shutil.copytree(os.path.join(ROOT, 'ruler_v3'), os.path.join(d, 'ruler_v3'), ignore=shutil.ignore_patterns('__pycache__', 'tests'))
    for n in ('ruler_v2', 'params_v3', 'data_v3', 'harness_v3', 'docs', 'scripts'):
        if n == 'harness_v3' and fil.startswith('harness_v3/'):
            shutil.copytree(os.path.join(ROOT, n), os.path.join(d, n), ignore=shutil.ignore_patterns('__pycache__'))
        else:
            os.symlink(os.path.join(ROOT, n), os.path.join(d, n))
    f = os.path.join(d, fil); s = open(f).read()
    if s.count(old) != 1: return d, f'pattern found {s.count(old)} times'
    open(f, 'w').write(s.replace(old, new)); return d, None
def run(d, extra=()):
    cmd = [PY, '-I', '-B', '-m', 'pytest', '-q', '-x', '-p', 'no:cacheprovider', os.path.join(d, 'ruler_v3', 'tests_v3', 'test_v3_g.py'), os.path.join(d, 'ruler_v3', 'tests_v3', 'test_v3_data.py'), os.path.join(d, 'ruler_v3', 'tests_v3', 'test_v3_s1.py'), os.path.join(d, 'ruler_v3', 'tests_v3', 'test_v3_b.py'), os.path.join(d, 'ruler_v3', 'tests_v3', 'test_v3_w.py'), os.path.join(d, 'ruler_v3', 'tests_v3', 'test_v3_d.py'),
           '-k', 'not D2 and not full_sim and not cannot_be_negative_zero' + os.environ.get('V3MUT_KEXTRA', ''), *extra]
    r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS='1'))
    return r.returncode, (r.stdout + r.stderr)[-400:]
if __name__ == '__main__':
    only = set(sys.argv[1:])
    res = {}
    # baseline: unmutated copy must pass
    d0 = os.path.join(ROOT, '.scratch', 'mut', 'base'); shutil.rmtree(d0, ignore_errors=True); os.makedirs(d0)
    shutil.copytree(os.path.join(ROOT, 'ruler_v3'), os.path.join(d0, 'ruler_v3'), ignore=shutil.ignore_patterns('__pycache__', 'tests'))
    for n in ('ruler_v2', 'params_v3', 'data_v3', 'harness_v3', 'docs', 'scripts'): os.symlink(os.path.join(ROOT, n), os.path.join(d0, n))
    rc, tail = run(d0); print('baseline rc', rc, flush=True)
    if rc != 0: print(tail); sys.exit(1)
    for mid, fil, old, new in M:
        if only and mid not in only: continue
        t = time.time(); d, err = make_root(mid, fil, old, new)
        if err: res[mid] = ('ERROR', err); print(mid, 'ERROR', err, flush=True); continue
        rc, tail = run(d)
        res[mid] = ('KILLED' if rc != 0 else 'SURVIVED', tail.strip().splitlines()[-1] if tail.strip() else '')
        print(mid, res[mid][0], '%.0fs' % (time.time() - t), res[mid][1][:100], flush=True)
        shutil.rmtree(d, ignore_errors=True)
    json.dump(res, open(os.environ.get('V3MUT_OUT') or os.path.join(ROOT, '.scratch', 'mutants_p2.json'), 'w'), indent=1)
    print('killed', sum(v[0] == 'KILLED' for v in res.values()), 'survived', [k for k, v in res.items() if v[0] == 'SURVIVED'], 'errors', [k for k, v in res.items() if v[0] == 'ERROR'])
