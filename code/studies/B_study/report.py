"""Build results_table.md from the per-track *.summary.json and stages_*.json.  專精研究，不排名."""
import json
from .common import *  # noqa: F401,F403

TRACKS = ["suzuka", "monza", "budapest", "spa", "sakhir"]
TAGS = {"F2_ds3_m0.2": "M1 + smooth LSD", "Fn2_ds3_m0.2_nolsd": "M1, LSD off (equal split)"}


def main():
    L = [f"# R-B1 results -- {BANNER}", "",
         "T_ocp = the OCP's PREDICTED lap time (inference), NOT a ruler measurement.  Reference controller: Suzuka 176.268 s, Monza 147.694 s "
         "(results_v2 early runs, SDD_v2_RB 3); v1 method B Suzuka 121.833 s was on a SINGLE-TRACK car and is not comparable.", "",
         "| track | variant | T_ocp [s] | status | iters | final-stage wall [s] | all solves wall [s] | min Fz_w [N] | ellipse use max | max q | vx max / v_top | open-loop replay (m): time / arc / time+align / arc+align |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for t in TRACKS:
        d = OUT_ROOT / t
        tot = None
        sj = d / f"stages_{t}.json"
        if sj.exists():
            tot = sum(r["wall_s"] for r in json.loads(sj.read_text())["solves"])
        for tag, name in TAGS.items():
            f = d / f"{tag}.summary.json"
            if not f.exists():
                continue
            s = json.loads(f.read_text())
            c = s["checks"]
            rp = s.get("open_loop_replay", {})
            rps = " / ".join(f'{rp[k]["dist_m"]:.0f}' for k in ("time", "arc", "time+align", "arc+align") if k in rp)
            L.append(f'| {t} | {name} | {s["T_ocp_s"]:.3f} | {s["status"]} | {s["iterations"]} | {s["solve_wall_s"]:.0f} | '
                     f'{tot:.0f} | {c["Fz_min_N"]:.0f} | {c["ellipse_usage_max"]:.4f} | {c["q_max"]:.3f} | {c["vx_max_over_top"]:.3f} | {rps} |')
    (OUT_ROOT / "results_table.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
