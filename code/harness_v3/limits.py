"""Named constants of the research-layer evaluation protocol (SDD_v2 T.9.1).  Plain data, no imports:
read statically by V2-R5(c) and imported by ruler_v3.loop / ruler_v3.score / harness_v3.*.
A change here changes the ruler (hash scope harness_v3/**)."""

THR_CPU_GEN = 120.0        # THR-CPU-GEN   s, controller process-tree CPU per standard scoring (generalist)
THR_TWALL_GEN = 300.0      # THR-TWALL-GEN s, wall clock per scoring (generalist); practice scales by (N+2)/2
THR_OFF_CPU_H = 12.0       # THR-OFF-CPU-H h, total CPU budget of one off-model scoring (method x track)
THR_KOFF = 40              # THR-KOFF      runs per off-model scenario
THR_EVAL_CAP = 3           # THR-EVAL-CAP  official test-set evaluations per method NAME
THR_SIG = 0.75             # THR-SIG       curvature-signature NCC threshold (L3 / L1)
THR_SIG_MINPTS = 50        # THR-SIG-MINPTS    F4: fewest points of a candidate polyline / 1-D sequence (SDD r7: tightened from 200)
THR_SIG_WIN_FRAC = 0.45    # THR-SIG-WIN-FRAC   F4 sliding window: shortest window, fraction of a lap
THR_SIG_SCALE_LO = 0.8     # THR-SIG-SCALE-LO   F4 sliding window: scale grid lower end
THR_SIG_SCALE_HI = 1.25    # THR-SIG-SCALE-HI   F4 sliding window: scale grid upper end
THR_SIG_AMP_LO = 0.95      # THR-SIG-AMP-LO     F4 sliding window: curvature amplitude ratio lower bound (G-CAL re-verifies)
THR_SIG_AMP_HI = 1.05      # THR-SIG-AMP-HI     F4 sliding window: curvature amplitude ratio upper bound (G-CAL re-verifies)
THR_SIG_MAXEVAL = 400      # THR-SIG-MAXEVAL   F4: signature evaluations per file (time bound)
THR_SIG_MAXMIB = 256       # THR-SIG-MAXMIB    F4: file size limit, MiB (larger files are not completely scanned)
THR_HORIZON = 10.0         # THR-HORIZON   s, allowed receding-horizon prediction (verifier rule, not enforced)
WILSON_Z = 1.959963984540054

V1_ARCHIVE = "/home/lex/Documents/raceline-bench"   # s3.3: v1 archive folder (forbidden for the research layer)
V1_GIT_TAG = "v1-final"

# Shared-state snapshot (V2-S4(8)).  v2.1 (docs/SDD_v2_1_changes.md item 1; PENDING the user's s.T.0.6 approval): the
# list is SPLIT so that the official gate can pass inside the hashed tree.
#   SNAPSHOT_IGNORE      the list an OFFICIAL scoring needs: it must stay EMPTY (V2-S4(12)); non-empty -> OfficialRefused.
#   SNAPSHOT_IGNORE_DEV  paths of KNOWN FOREIGN writers on the shared development host (other agents' tool scratch,
#                        editors, ...).  Used ONLY by unofficial scorings (an official scoring uses no ignore list at
#                        all).  A change under these patterns is counted (`ignored`) but not flagged.  This is a
#                        detection hole by design (a controller could write there too): see report/p1_issues.md.
SNAPSHOT_IGNORE = ()
SNAPSHOT_IGNORE_DEV = (
    "/tmp/claude-*", "/tmp/*copilot-tool-output*", "/home/*/.codex/*", "/home/*/.claude/*", "/home/*/.claude.json*",
    "/home/*/.copilot/*",
    # r7: other agents' parallel pytest sessions and scorings on this shared dev host (their temp trees and private
    # scorer logs appear in /tmp while this scoring runs).  Unofficial scorings only: an official one needs () (s4.3.4 (3)).
    "/tmp/pytest-of-*", "/tmp/paddock-logs-*", "/tmp/paddock-numba-*", "/tmp/paddock-train-*", "/tmp/paddock-sbx-*",
    "/tmp/r7sig/*",      # the parallel F4 (sigscan) agent's scratch directory
)
