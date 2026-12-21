"""R2: build the recoverable teacher plan of ONE aux track from a warm start (same final problems / flags as the scratch chain
scripts/rg2/teacher_time.sh: C1.0_lsd1.0 and the slow out-lap plan WSb, then rb2_plan).  The warm start only replaces the stages before C1.0.

usage: python studies/rg2_warm/warm_chain.py TRACK GUESS.npz OUTDIR [--jump-tries 2]
Final steps are always IPOPT solves to convergence (success=true in the stage json, same test as the scratch chain's `ok`); the plan file
plan_cons_full.npz is only written if both final solves converged.  A line per stage goes to OUTDIR/<track>/stages.tsv.
Ladder: C1.0_nolsd <- guess;  C1.0_lsd1.0 <- C1.0_nolsd (jump, --jump-tries tries; on failure the scratch chain's LSD ladder 0.3/0.6/0.9/1.0);
WSf5 <- C1.0_nolsd (jump; on failure the scratch chain's f1..f5 ladder).  Every try after the first warm-starts from its own previous iterate.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = "<REPO>/.venv/bin/python"
CA = "--model M1 --ds 3 --qmax 0.85 --alpha 0.08 --alpha-r 0.07 --mu-init 1e-3 --reg-w 1e-2".split()
WS = [("f1", 0.82, 0.077, 0.0685), ("f2", 0.79, 0.073, 0.066), ("f3", 0.76, 0.069, 0.0635), ("f4", 0.73, 0.065, 0.060), ("f5", 0.70, 0.060, 0.055)]


class Chain:
    def __init__(self, track, outdir):
        self.t = track
        self.o = Path(outdir) / track
        self.o.mkdir(parents=True, exist_ok=True)
        self.log = self.o / "stages.tsv"
        self.t0 = time.time()

    def ok(self, tag):
        f = self.o / f"{tag}.json"
        return (self.o / f"{tag}.npz").exists() and f.exists() and json.loads(f.read_text()).get("success") is True

    def stage(self, tag, args, warm, tries):
        """Strict stage: up to `tries` IPOPT runs; the first from `warm`, the next ones from the run's own previous iterate."""
        if self.ok(tag):
            return True
        for k in range(1, tries + 1):
            w = warm
            if k > 1 and (self.o / f"{tag}.npz").exists():
                (self.o / f"{tag}_prev.npz").write_bytes((self.o / f"{tag}.npz").read_bytes())
                w = self.o / f"{tag}_prev.npz"
            t1 = time.time()
            cmd = [PY, "-B", str(ROOT / "scripts/rg2/run_aux.py"), "studies.B_study.run", "--track", self.t, "--out", str(self.o), "--verbose", "0",
                   *args, "--warm", str(w), "--tag", tag]
            subprocess.run(cmd, cwd=ROOT, stdout=open(self.o / "chain.log", "a"), stderr=subprocess.STDOUT,
                           env={"OMP_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": "", "PYTHONNOUSERSITE": "1", "PATH": "/usr/bin:/bin"})
            wall = time.time() - t1
            j = json.loads((self.o / f"{tag}.json").read_text()) if (self.o / f"{tag}.json").exists() else {}
            good = self.ok(tag)
            with open(self.log, "a") as f:
                f.write(f"{tag}\ttry{k}\titers={j.get('iters')}\tipopt_wall={j.get('wall')}\twall={wall:.1f}\tsuccess={good}\tT={j.get('T')}\n")
            if good:
                return True
        return False

    def fail(self, why):
        (self.o / "status.txt").write_text(f"FAIL {self.t} {why} {time.time()-self.t0:.0f}s\n")
        return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track"); ap.add_argument("guess"); ap.add_argument("outdir")
    ap.add_argument("--jump-tries", type=int, default=2)
    a = ap.parse_args()
    c = Chain(a.track, a.outdir)
    g = Path(a.guess).resolve()
    if not c.stage("C1.0_nolsd", [*CA, "--margin", "1.0", "--no-lsd"], g, 4):
        return c.fail("C1.0_nolsd")
    nolsd = c.o / "C1.0_nolsd.npz"
    if not c.stage("C1.0_lsd1.0", [*CA, "--margin", "1.0", "--lsd-scale", "1.0"], nolsd, a.jump_tries):
        w = nolsd
        for s in ("0.3", "0.6", "0.9", "1.0"):
            if not c.stage(f"C1.0_lsd{s}", [*CA, "--margin", "1.0", "--lsd-scale", s], w, 4):
                return c.fail(f"C1.0_lsd{s}")
            w = c.o / f"C1.0_lsd{s}.npz"
    f5 = WS[-1]
    if not c.stage("WSf5_nolsd", ["--model", "M1", "--ds", "3", "--margin", "1.0", "--qmax", str(f5[1]), "--alpha", str(f5[2]), "--alpha-r", str(f5[3]),
                                  "--mu-init", "1e-3", "--reg-w", "1e-2", "--no-lsd"], nolsd, a.jump_tries):
        w = nolsd
        for tag, q, al, ar in WS:
            if not c.stage(f"WS{tag}_nolsd", ["--model", "M1", "--ds", "3", "--margin", "1.0", "--qmax", str(q), "--alpha", str(al), "--alpha-r", str(ar),
                                              "--mu-init", "1e-3", "--reg-w", "1e-2", "--no-lsd"], w, 4):
                return c.fail(f"WS{tag}")
            w = c.o / f"WS{tag}_nolsd.npz"
    (c.o / "WSb_nolsd.npz").write_bytes((c.o / "WSf5_nolsd.npz").read_bytes() if (c.o / "WSf5_nolsd.npz").exists() else b"")
    t1 = time.time()
    r = subprocess.run([PY, "-B", str(ROOT / "scripts/rg2/run_aux.py"), "studies.B_study.rb2_plan", "--track", a.track, "--npz", str(c.o / "C1.0_lsd1.0.npz"),
                        "--margin", "1.0", "--warm-npz", str(c.o / "WSb_nolsd.npz"), "--out", str(c.o / "plan_cons_full.npz")], cwd=ROOT,
                       stdout=open(c.o / "chain.log", "a"), stderr=subprocess.STDOUT,
                       env={"OMP_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": "", "PYTHONNOUSERSITE": "1", "PATH": "/usr/bin:/bin"})
    with open(c.log, "a") as f:
        f.write(f"rb2_plan\t-\t-\t-\twall={time.time()-t1:.1f}\tsuccess={r.returncode == 0}\t-\n")
    if r.returncode != 0:
        return c.fail("rb2plan")
    (c.o / "status.txt").write_text(f"OK {a.track} {time.time()-c.t0:.0f}s\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
