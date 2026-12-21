"""R-B3 policy entry for mode E0 (see policy.py).  專精研究，不排名."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import policy

if __name__ == "__main__":
    policy.main(mode="E0")
