"""R-B4: record the policy under test (git commit + SHA-256 of every file the policy can read) before scoring.  專精研究，不排名.
python -m studies.B_study.rb4_manifest [--out results_v2/studies/B_study/r_b4/policy_manifest.json]
Refuses (exit 3) if tracked files under studies/B_study or params_v2 differ from HEAD (the commit would not describe what is scored)."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results_v2" / "studies" / "B_study" / "r_b4" / "policy_manifest.json"))
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--sidecar", default=None, help="score-record JSON: write <stem>.policy.json (commit, policy-file sha256, tree sha256) next to it")
    a = ap.parse_args()
    git = lambda *x: subprocess.run(["git", "-C", str(ROOT), *x], capture_output=True, text=True).stdout.strip()
    dirty = git("status", "--porcelain", "--", "studies/B_study", "params_v2", "ruler_v2")
    if dirty and not a.allow_dirty:
        print("DIRTY policy tree:\n" + dirty, file=sys.stderr)
        return 3
    B = ROOT / "studies" / "B_study"
    files = sorted(list(B.glob("*.py")) + list(B.glob("mm/*.py")) + list(B.glob("plans/*.npz")) + list(B.glob("plans_lib/*/*.npz"))
                   + list(B.glob("plans_alt/*/*.npz")) + list(B.glob("plans_alt/*/lib/*/*.npz")) + [ROOT / "params_v2" / "gt3.yaml"])
    if a.sidecar:
        rec = json.loads(Path(a.sidecar).read_text())
        pf = Path(rec["policy"])
        cur = json.loads(Path(a.out).read_text())
        tree = None
        # recompute the tree hash now and compare with the manifest taken before scoring (the scored tree must not have changed)
        h = hashlib.sha256()
        for k in sorted(cur["files"]):
            h.update(f"{k} {sha(ROOT / k)}\n".encode())
        tree = h.hexdigest()
        side = {"score_record": str(a.sidecar), "method": rec.get("method"), "track": rec.get("track"), "policy": str(pf),
                "policy_sha256": sha(pf), "commit": git("rev-parse", "HEAD"), "manifest_commit": cur["commit"],
                "manifest_tree_sha256": cur["tree_sha256"], "tree_sha256_now": tree, "tree_unchanged": tree == cur["tree_sha256"],
                "record_method_files_sha256": rec.get("method_files_sha256"), "ruler_sha256": rec.get("ruler_sha256")}
        Path(a.sidecar).with_suffix(".policy.json").write_text(json.dumps(side, indent=1))
        return 0 if side["tree_unchanged"] else 4
    man = {"commit": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"), "dirty": bool(dirty),
           "files": {str(f.relative_to(ROOT)): sha(f) for f in files}}
    h = hashlib.sha256()
    for k, v in man["files"].items():
        h.update(f"{k} {v}\n".encode())
    man["tree_sha256"] = h.hexdigest()
    Path(a.out).write_text(json.dumps(man, indent=1))
    print("commit", man["commit"][:10], "files", len(files), "tree_sha256", man["tree_sha256"][:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
