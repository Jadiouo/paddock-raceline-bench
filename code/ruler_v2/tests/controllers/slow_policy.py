"""Test controller for V2-M7(b): the v2 reference controller with its speed profile scaled by 0.45 (v1 T7 practice:
a legal but slow driver that must hit the time limit).  Run as `python -B slow_policy.py --track <t>`."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3]))   # appended: the repo root must not shadow installed packages

from ruler_v2.controllers.reference import ReferenceController, serve  # noqa: E402
from ruler_v2.tests import tolerances  # noqa: E402

SCALE = 0.45
V_FLOOR = tolerances.THR_M7_VFLOOR   # m/s (SDD r6, T.9.1 THR-M7-VFLOOR = 6.5): at 0.45x the Spa hairpin profile (9.99 m/s) would fall below 4.5 m/s and hit the vx < 5 rule (4.5.1)
                   # before the time limit does; the floor keeps the driver legal but slow (everywhere else exactly 0.45x)


class SlowController(ReferenceController):
    def __init__(self, track_name, params=None):
        super().__init__(track_name, params)
        scaled = self.v_ref * SCALE
        self.v_ref = scaled.clip(min=V_FLOOR)       # v_cmd = max(0.45 v_ref, THR-M7-VFLOOR)
        self.a_ref = (self.a_ref * SCALE * SCALE)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    a = ap.parse_args()
    serve(lambda t: SlowController(t or a.track))
