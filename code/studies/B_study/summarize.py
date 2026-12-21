"""Collect every solve of a track into stages_<track>.json / .md (homotopy log).  專精研究，不排名."""
import json
import sys
from .common import *  # noqa: F401,F403

ORDER = ["M3", "S1", "S2", "S3", "Fn1", "Fn2", "F1", "F2"]


def key(tag):
    for i, o in enumerate(ORDER):
        if tag.startswith(o):
            return (i, tag)
    return (99, tag)


def main(track):
    d = OUT_ROOT / track
    rows = []
    for j in sorted(d.glob("*.json")):
        if j.name.endswith(".summary.json") or j.name.startswith("stages"):
            continue
        m = json.loads(j.read_text())
        rows.append(dict(tag=j.stem, model=m["model"], ds=round(m["ds"], 2), margin=m["margin"], lat=m["lat"], lsd=m["lsd"],
                         alpha=[m["alpha_max"], m["alpha_max_r"]], T_ocp_s=round(m["T"], 3), status=m["status"],
                         iters=m["iters"], wall_s=round(m["wall"], 1), inf_pr=float(f'{m["inf_pr"]:.2e}')))
    rows.sort(key=lambda r: key(r["tag"]))
    (d / f"stages_{track}.json").write_text(json.dumps(dict(banner=BANNER, track=track, solves=rows), indent=1))
    lines = [f"# {track}: all OCP solves ({BANNER}); T_ocp = predicted lap time (inference)", "",
             "| tag | model | ds | margin | lat | lsd | alpha f/r | T_ocp [s] | status | iters | wall [s] | inf_pr |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f'| {r["tag"]} | {r["model"]} | {r["ds"]} | {r["margin"]} | {r["lat"]} | {r["lsd"]} | {r["alpha"][0]}/{r["alpha"][1]} | '
                     f'{r["T_ocp_s"]} | {r["status"]} | {r["iters"]} | {r["wall_s"]} | {r["inf_pr"]} |')
    (d / f"stages_{track}.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    for t in sys.argv[1:]:
        main(t)
