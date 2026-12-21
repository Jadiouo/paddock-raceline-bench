"""R-B4 policy entry (mode B4 = E2 machinery + A0, A1, A2, A3, A5, A6; see policy.py B4_CFG).  專精研究，不排名."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import policy

if __name__ == "__main__":
    policy.main(mode="B4")
