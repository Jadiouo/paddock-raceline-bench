"""Polite Overpass fetch of highway=raceway ways, cached in .scratch/osm (never re-fetched).
 stage 1: index (tags + centre) and per-way length (two cheap queries)
 stage 2: candidate clusters = centre-linked (0.8 km) components of non-kart/motocross ways whose summed length
          is 2-40 km; geometry of those ways only, in id batches.
UA is set, >= 6 s between requests, retries back off."""
import json, sys, time, urllib.request, urllib.parse
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".scratch" / "osm"
UA = "paddock-research/0.1 (contact@example.invalid; academic racing-sim track research, cached, rate-limited)"
URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter"]    # rotated on failure (sequential requests only)
_ep = [0]
SKIP = {"motocross", "rc_car", "karting", "speedway", "rallycross", "bmx", "cycling", "athletics", "horse_racing", "equestrian"}
_last = [0.0]


def q(query, tries=8):
    for k in range(tries):
        wait = 6.0 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(URLS[_ep[0] % len(URLS)], data=urllib.parse.urlencode({"data": query}).encode(), headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                _last[0] = time.time()
                return r.read()
        except Exception as e:
            _last[0] = time.time()
            print("retry", k, URLS[_ep[0] % len(URLS)], e, file=sys.stderr, flush=True)
            _ep[0] += 1                                  # next endpoint; exponential backoff (cap 10 min)
            time.sleep(min(600, 15 * 2 ** k))
    raise RuntimeError("overpass failed")


def fetch_split(part, depth=0):
    """Fetch geometry for the ids; on repeated gateway errors split the batch in halves (bounded depth)."""
    try:
        return q(f'[out:json][timeout:240];way(id:{",".join(map(str, part))});out geom tags;', tries=3)
    except RuntimeError:
        if len(part) <= 25 or depth >= 4:
            raise
        h = len(part) // 2
        a, b = json.loads(fetch_split(part[:h], depth + 1)), json.loads(fetch_split(part[h:], depth + 1))
        a["elements"] += b["elements"]
        return json.dumps(a).encode()


def candidates():
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    idx = json.loads((CACHE / "raceway_index.json").read_text())["elements"]
    ln = {e["id"]: float(e["tags"]["len"]) for e in json.loads((CACHE / "lengths.json").read_text())["elements"]}
    E = [e for e in idx if e["tags"].get("sport", "") not in SKIP and e["tags"].get("area") != "yes" and "center" in e]
    P = np.array([[e["center"]["lat"], e["center"]["lon"]] for e in E])
    Q = np.column_stack([P[:, 0] * 111.2, P[:, 1] * 111.2 * np.cos(np.radians(P[:, 0]))])
    pairs = cKDTree(Q).query_pairs(0.8, output_type="ndarray")
    n = len(E)
    A = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    nc, lab = connected_components(A, directed=False)
    L = np.array([ln[e["id"]] for e in E])
    tot = np.bincount(lab, weights=L, minlength=nc)
    ok = (tot[lab] >= 2000) & (tot[lab] <= 40000)
    return sorted(e["id"] for e, o in zip(E, ok) if o)


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    f0 = CACHE / "raceway_index.json"
    if not f0.exists():
        f0.write_bytes(q('[out:json][timeout:240];way["highway"="raceway"];out tags center;'))
    f1 = CACHE / "lengths.json"
    if not f1.exists():
        f1.write_bytes(q('[out:json][timeout:240];way["highway"="raceway"];convert item ::id=id(),len=length();out;'))
    ids = candidates()
    print(len(ids), "candidate ways", flush=True)
    B = 500
    order = list(np.random.Generator(np.random.PCG64(7)).permutation(range(0, len(ids), B)))   # unbiased partial coverage
    for b in order:
        b = int(b)
        f = CACHE / f"geom_{b // B:03d}.json"
        if f.exists():
            continue
        part = ids[b:b + B]
        f.write_bytes(fetch_split(part))
        print("fetched", f.name, f.stat().st_size, flush=True)
    (CACHE / "DONE").write_text("ok\n")


if __name__ == "__main__":
    main()
