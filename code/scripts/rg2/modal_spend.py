import json, subprocess, sys
M = "<PROJECTS>/center/.venv/bin/modal"
j = json.loads(subprocess.run([M, "billing", "report", "--for", "this month", "--json"], capture_output=True, text=True, timeout=120).stdout)
tot = sum(float(r["cost"]) for r in j)
mine = sum(float(r["cost"]) for r in j if r["description"] == "rg2-teacher")
print(f"rg2-teacher {mine:.3f}  month_total {tot:.3f}")
sys.exit(2 if (mine >= 9 or tot >= 29) else 0)
