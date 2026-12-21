"""Generate the tiny per-case policy entry points used by the ruler's scorer (R-B4 12.5): mm/<mode>_<case>.py.  專精研究，不排名."""
from pathlib import Path
from studies.B_study import mismatch as MM

T = '''"""R-B4 {mode} with internal-model mismatch {case} (SDD_v2_RB 12.2).  專精研究，不排名."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import policy

if __name__ == "__main__":
    policy.main(mode="{mode}", cfg={{"mismatch": "{case}"}})
'''
d = Path(__file__).resolve().parent / "mm"
d.mkdir(exist_ok=True)
for mode in ("B4", "E2"):
    for c in MM.IDS:
        (d / f"{mode.lower()}_{c}.py").write_text(T.format(mode=mode, case=c))
print(len(list(d.glob("*.py"))), "files")
