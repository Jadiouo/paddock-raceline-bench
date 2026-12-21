"""pull finished tracks from the school machine into data_aux/teacher/ and update status.json (platform=school)"""
import json, subprocess, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUTD = ROOT / "data_aux" / "teacher"; OUTD.mkdir(parents=True, exist_ok=True)
sp = OUTD / "status_school.json"
st = json.loads(sp.read_text()) if sp.exists() else {}
tracks = (ROOT / ".scratch/school_stage/tracks_school.txt").read_text().split()
def ssh(c): return subprocess.run(["ssh", "<remote-host>", c], capture_output=True, text=True, timeout=300).stdout
summ = ssh("cd ~/rg2-teacher/out && for t in *; do [ -f $t/status.txt ] && echo \"$t|$(tail -1 $t/status.txt)|$(tail -1 $t/wall_s.txt 2>/dev/null)|$(grep -c ^RETRY $t/build_cons.log)\"; done")
new = 0
for line in summ.splitlines():
    t, s, w, r = line.split("|")
    if t not in tracks or t in st: continue
    p = s.split(); ok = p[0] == "OK"
    subprocess.run(["rsync", "-a", f"<remote-host>:rg2-teacher/out/{t}/", str(OUTD / t) + "/"], check=True)
    st[t] = {"track": t, "platform": "school", "success": ok, "failed_stage": None if ok else p[2], "wall_s": float(w) if w else None, "retries": int(r)}
    new += 1
sp.write_text(json.dumps(st, indent=1, sort_keys=True))
print("new", new, "school total", sum(1 for v in st.values() if v.get("platform") == "school"), "of", len(tracks))
