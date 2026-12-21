"""P8: regenerate the 17 v2-set mutant patches that no longer apply to the v3 sources (the v3 code changed the lines around them).
Same mutation semantics as the v2 patch (see the MU description in ruler_v3/tests/mutants/mutants.json); each is a textual replacement
on the CURRENT v3 file.  Usage: python3 -I -B scripts/v3/regen_mutant_patches.py   (writes ruler_v3/tests/mutants/patches/MU*.patch)."""
import difflib, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
V = 'ruler_v3/vehicle.py'
LB = 'harness_v3/leaderboard.py'
WIL_OLD = "    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)\n"
WIL_NEW = "    return p - z * math.sqrt(p * (1 - p) / n)\n"
SB = 'ruler_v3/sandbox_launch.py'
FZ_F = "    Fzf = Ns * lr / L - m * ax * P[P_H] / L + P[P_BAERO] * F_down\n"
FZ_R = "    Fzr = Ns * lf / L + m * ax * P[P_H] / L + (1.0 - P[P_BAERO]) * F_down\n"
DF_F = "            dFf = m * ay * (rho_f * h_phi + (lr / L) * P[P_HRF]) / P[P_TF]   # Delta F_f\n"
DF_R = "            dFr = m * ay * (rho_r * h_phi + (lf / L) * P[P_HRR]) / P[P_TR]   # Delta F_r\n"
PATHS = '    paths = [os.path.join(root, d) for d in (".git", "results_v3", "report", "data", ".scratch")]'
T = {
 'MU01': [(V, "        pos_f = ay >= 0.0\n", "        pos_f = ay < 0.0\n")],
 'MU02': [(V, "        rho_f = P[P_RHOF]\n", "        rho_f = 1.0 - P[P_RHOF]\n")],
 'MU03': [(V, DF_F, DF_F.replace("/ P[P_TF]", "/ P[P_TR]")), (V, DF_R, DF_R.replace("/ P[P_TR]", "/ P[P_TF]")),
          (V, "    tf2 = 0.5 * P[P_TF]\n    tr2 = 0.5 * P[P_TR]\n", "    tf2 = 0.5 * P[P_TR]\n    tr2 = 0.5 * P[P_TF]\n")],
 'MU04': [(V, "        h_phi = P[P_H] - h_ra ", "        h_phi = P[P_H] ")],
 'MU05': [(V, DF_F, "            dFf = m * ay * (rho_f * h_phi) / P[P_TF]   # Delta F_f\n"), (V, DF_R, "            dFr = m * ay * (rho_r * h_phi) / P[P_TR]   # Delta F_r\n")],
 'MU08': [(V, "    outf = Fzf - inf_\n", "    outf = 0.5 * Fzf + adf\n"), (V, "    outr = Fzr - inr\n", "    outr = 0.5 * Fzr + adr\n")],
 'MU09': [(V, FZ_F, FZ_F.replace("- m * ax", "+ m * ax")), (V, FZ_R, FZ_R.replace("+ m * ax", "- m * ax"))],
 'MU10': [(V, FZ_F, FZ_F.replace("P[P_BAERO] * F_down", "(1.0 - P[P_BAERO]) * F_down")), (V, FZ_R, FZ_R.replace("(1.0 - P[P_BAERO]) * F_down", "P[P_BAERO] * F_down"))],
 'MU11': [(V, FZ_F, "    Fzf = Ns * lr / L - m * ax * P[P_H] / L\n"), (V, FZ_R, "    Fzr = Ns * lf / L + m * ax * P[P_H] / L\n")],
 'MU41': [('ruler_v3/params.py', "H_STEP = 1e-3\n", "H_STEP = 2e-3\n"), ('ruler_v3/sim.py', "NSUB = 20\n", "NSUB = int(round(DT / H))\n")],
 'MU50': [(LB, WIL_OLD, WIL_NEW), ('ruler_v3/disturb.py', WIL_OLD, WIL_NEW)],
 'MU92': [('ruler_v3/sim.py', "from .vehicle import (road_at, step_core,", "from .vehicle import (omega_e, road_at, step_core,"),
          ('ruler_v3/sim.py', "        S, I = self.S, self.I\n        # shift state machine, command side (SDD §4.2.5)\n",
           "        S, I = self.S, self.I\n        if Fx > 0.0 and omega_e(float(S[S_VX]), int(I[I_K]), self.P) > self.P[prm.P_WMAX]:\n            self._invalid(\"input_fx_range\")          # fuel cut treated as a violation (Simulator layer)\n            return\n        # shift state machine, command side (SDD §4.2.5)\n")],
 'MU105': [(SB, PATHS, PATHS.replace('"results_v3", ', ''))],
 'MU107': [(SB, '    paths += [os.path.join(root, "data_v3", "tracks", t) for t in sorted(splits.TEST) if t != track]\n', '    paths += []\n')],
 'MU108': [(SB, 'for t in sorted(splits.TEST) if t != track]', 'for t in sorted(splits.TEST) if True]')],
 'MU109': [(SB, PATHS, PATHS.replace('".git", ', ''))],
 'MU110': [(SB, "    paths.append(limits.V1_ARCHIVE)\n", "    pass\n")],
}
bad = 0
for mid, edits in T.items():
    files = {}
    for f, old, new in edits:
        s = files.get(f) or open(os.path.join(ROOT, f), encoding='utf-8').read()
        if s.count(old) != 1:
            print(mid, 'ERROR', f, 'pattern count', s.count(old), repr(old[:70])); bad += 1; break
        files[f] = s.replace(old, new)
    else:
        out = []
        for f, new in files.items():
            old = open(os.path.join(ROOT, f), encoding='utf-8').read()
            out.append(f"diff --git a/{f} b/{f}\n")
            out += list(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{f}", f"b/{f}", n=3))
        open(os.path.join(ROOT, 'ruler_v3/tests/mutants/patches', mid + '.patch'), 'w', encoding='utf-8').write(''.join(out))
        print(mid, 'ok')
sys.exit(1 if bad else 0)
