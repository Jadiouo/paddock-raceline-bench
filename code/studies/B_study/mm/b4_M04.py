"""R-B4 B4 with internal-model mismatch M04 (SDD_v2_RB 12.2).  專精研究，不排名."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import policy

if __name__ == "__main__":
    policy.main(mode="B4", cfg={"mismatch": "M04"})
