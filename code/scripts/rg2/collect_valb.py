"""Collect specialist-B plans for VALIDATION tracks from school, score them on the frozen v2.1 ruler (non-official, in the worktree), write data_aux/val_B/<track>.json.
usage (from the worktree root):  ../../../.venv/bin/python scripts/rg2/collect_valb.py [ims norisring moscowraceway silverstone]
Reference only: never used for training, teaching or checkpoint selection (report/proposals/rg2_val_B.md, SDD_v2_RG r7).
Nominal-B definition = R-B2 fixed-plan tracker (policy_e0.py: time-varying LQR on the W3 plan, no grip estimator), lap2 from ruler_v2.score without --official."""
import json, re, subprocess, sys, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PY = str(ROOT / "../../../.venv/bin/python")
OUT = ROOT / "data_aux" / "val_B"
tracks = sys.argv[1:] or ["ims", "norisring", "moscowraceway"]
for t in tracks:
    d = OUT / t; d.mkdir(parents=True, exist_ok=True)
    plan = ROOT / "studies/B_study/plans" / f"{t}.npz"
    st = ""
    if t != "silverstone":
        r = subprocess.run(["ssh", "<remote-host>", f"cat ~/rg2-teacher/valB/out/{t}/status.txt"], capture_output=True, text=True)
        st = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        if not st.startswith("OK"):
            print(t, "not finished / failed:", st or "(no status yet)"); continue
        for f in ("plan_full.npz", "W3_lsd1.0.json", "W3_lsd1.0.npz", "build.log"):
            subprocess.run(["scp", "-q", f"<remote-host>:~/rg2-teacher/valB/out/{t}/{f}", str(d / f)], check=True)
        plan.write_bytes((d / "plan_full.npz").read_bytes())
    sc = OUT / "scores"
    cmd = f"CUDA_VISIBLE_DEVICES= nice -n 10 {PY} -B -m ruler_v2.score --method rg2valB_E0 --track {t} --policy {ROOT}/studies/B_study/policy_e0.py --results-dir {sc} --disturb 10"
    p = subprocess.run(["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=12G", "-p", "MemorySwapMax=0", "bash", "-c", cmd], capture_output=True, text=True, cwd=ROOT)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RULER2")), p.stdout[-400:])
    m = re.search(r"valid=(\w+) \| lap2=([\d.]+) s", line)
    rec = {"track": t, "role": "validation-track specialist-B REFERENCE ONLY (not for training/teaching/selection)",
           "pipeline": "R-B2 W3 plan (margin 0.3, q.95, slip .10/.09, LSD) + policy_e0 tracker", "ruler": "v2.1 8e99db80",
           "valid": bool(m and m.group(1) == "True"), "lap2_s": float(m.group(2)) if m else None, "score_line": line,
           "ocp_status": st, "plan": str(plan.relative_to(ROOT)) if plan.exists() else None}
    j = d / "plan_full.npz"
    (OUT / f"{t}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    print(t, rec["valid"], rec["lap2_s"])
