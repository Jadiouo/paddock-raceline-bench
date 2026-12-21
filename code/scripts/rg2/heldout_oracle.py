"""Held-out signature oracle (child process).  Uses the harness' own L3 signature code (harness_v2.guard) on the
HARNESS side: the protected test-group signatures stay inside this process; the only thing that leaves it is one
float per query, the maximum NCC (the track name of the best match is NOT returned).  Protocol: one line on stdin =
path of an .npy file holding an (N, 2) polyline; one line on stdout = max NCC."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from harness_v2 import guard  # noqa: E402


def main():
    guard.protected()                    # build the protected signatures once (inside this process only)
    print("READY", flush=True)
    for line in sys.stdin:
        p = line.strip()
        if not p:
            continue
        try:
            xy = np.load(p)
            best, _who = guard.signature_verdict(xy[:, 0], xy[:, 1])
            print(f"{best:.6f}", flush=True)
        except Exception as e:                                   # noqa: BLE001
            print(f"ERR {type(e).__name__}", flush=True)


if __name__ == "__main__":
    main()
