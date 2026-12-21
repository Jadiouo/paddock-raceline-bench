"""P0 step 1 (network, run once): fetch TUMFTM racetrack-database tracks at a pinned commit.

Usage: python -B scripts/p0_fetch_tracks.py [--date YYYY-MM-DD]
Writes data_v2/tracks/<lowercase name>/{raw.csv, LICENSE, SOURCE.md}.
Verifies every file against the git blob sha1 listed by the GitHub tree API at the pinned commit.
The pinned commit is the one named in SDD_v2 s4.1.1 / T.5.1.
"""
import argparse
import datetime
import hashlib
import json
import urllib.request
from pathlib import Path

COMMIT = "e59595d1f3573b30d1ded6a08984935b957688e0"
REPO = "TUMFTM/racetrack-database"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data_v2" / "tracks"


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def git_blob_sha1(b):
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    a = ap.parse_args()
    tree = json.loads(get(f"https://api.github.com/repos/{REPO}/git/trees/{COMMIT}?recursive=1"))
    assert not tree.get("truncated")
    entries = {e["path"]: e for e in tree["tree"] if e["type"] == "blob"}
    lic = get(f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/LICENSE")
    assert git_blob_sha1(lic) == entries["LICENSE"]["sha"]
    names = sorted(p for p in entries if p.startswith("tracks/") and p.endswith(".csv"))
    print(f"{len(names)} tracks at {COMMIT}")
    for p in names:
        stem = p[len("tracks/"):-4]
        url = f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/{p}"
        raw = get(url)
        assert git_blob_sha1(raw) == entries[p]["sha"], p
        d = OUT / stem.lower()
        d.mkdir(parents=True, exist_ok=True)
        (d / "raw.csv").write_bytes(raw)
        (d / "LICENSE").write_bytes(lic)
        (d / "SOURCE.md").write_text(
            f"# Source: {stem} centerline\n\n"
            f"- Upstream: https://github.com/{REPO}\n"
            f"- File URL (pinned): {url}\n"
            f"- Upstream master commit SHA: {COMMIT}\n"
            f"- Download date: {a.date}\n"
            f"- sha256 of raw.csv: {hashlib.sha256(raw).hexdigest()}\n"
            f"- git blob sha1 (verified against GitHub tree API): {entries[p]['sha']}\n"
            "- Columns: x_m, y_m, w_tr_right_m, w_tr_left_m\n"
            "- License: LGPL-3.0 (see LICENSE in this directory, copied from upstream repo root at the same commit)\n")
        print(stem.lower(), hashlib.sha256(raw).hexdigest()[:16])


if __name__ == "__main__":
    main()
