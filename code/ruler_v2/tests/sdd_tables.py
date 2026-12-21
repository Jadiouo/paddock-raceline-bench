"""Read-only parsers for the machine-readable tables in docs/SDD_v2.md (never writes anything).

Used by the V2-G meta tests and runnable as a script:
    .venv/bin/python -B ruler_v2/tests/sdd_tables.py        # §T.9.1 vs tolerances.py, §T.9.2 ID list, §T.8.1 ids
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SDD = ROOT / "docs" / "SDD_v2.md"

# regex from §T.9.1 (verbatim)
T91_ROW = re.compile(r"^\| ((?:TOL|THR)-[A-Za-z0-9-]+) \| ([0-9.eE+-]+) \|")


def sdd_text(path=SDD):
    return Path(path).read_text(encoding="utf-8")


def _section(text, start_marker, end_marker):
    i = text.index(start_marker)
    j = text.index(end_marker, i + len(start_marker))
    return text[i:j]


def parse_t91(text=None):
    """§T.9.1 table -> {name: (value_text, class_letter_or_None)} in table order."""
    text = sdd_text() if text is None else text
    sec = _section(text, "### T.9.1 ", "### T.9.2 ")
    out = {}
    for line in sec.splitlines():
        m = T91_ROW.match(line)
        if m:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            cls = cells[2] if cells[2] in ("A", "B", "C", "D") else None
            if m.group(1) in out:
                raise ValueError("duplicate name in T.9.1: " + m.group(1))
            out[m.group(1)] = (m.group(2), cls)
    return out


def _expand(item, letter_prefix_fallback=None):
    """'G1…G6' / 'T4a–T4d' / 'T3b' -> list of ID bodies ('G1', ...)."""
    item = item.strip()
    parts = re.split(r"[…–]", item)
    rx = re.compile(r"^([A-Z])(\d+)([a-z]?)$")
    if len(parts) == 1:
        if not rx.match(parts[0]):
            raise ValueError("bad ID item: " + item)
        return [parts[0]]
    a, b = parts
    ma, mb = rx.match(a), rx.match(b)
    if not (ma and mb) or ma.group(1) != mb.group(1):
        raise ValueError("bad ID range: " + item)
    L = ma.group(1)
    if ma.group(2) == mb.group(2) and ma.group(3) and mb.group(3):          # T4a–T4d
        return [f"{L}{ma.group(2)}{chr(c)}" for c in range(ord(ma.group(3)), ord(mb.group(3)) + 1)]
    if not ma.group(3) and not mb.group(3):                                  # G1…G6
        return [f"{L}{n}" for n in range(int(ma.group(2)), int(mb.group(2)) + 1)]
    raise ValueError("unsupported ID range: " + item)


def parse_t92_ids(text=None):
    """§T.9.2 'ID 清單與預期收集數' paragraph -> (ordered list of ID bodies without 'V2-', group_counts_stated, total_stated)."""
    text = sdd_text() if text is None else text
    sec = _section(text, "### T.9.2 ", "### T.9.3 ")
    para = next(l for l in sec.splitlines() if l.startswith("**ID 清單與預期收集數"))
    body = para.split("：", 1)[1]
    body = body.split("；合計")[0]
    total = int(re.search(r"合計\s*\*\*(\d+)\s*個 ID", para).group(1))
    ids, stated = [], []
    for seg in body.split("；"):
        seg = seg.replace("清單＝", "").replace("**", "").strip()
        if not seg.startswith("V2-"):
            continue
        m = re.match(r"^V2-(.*?)（(\d+)）$", seg)
        if not m:
            raise ValueError("cannot parse ID segment: " + seg)
        items = m.group(1).split("、")
        seg_ids = []
        for it in items:
            seg_ids += _expand(it)
        if len(seg_ids) != int(m.group(2)):
            raise ValueError(f"segment count mismatch {seg!r}: parsed {len(seg_ids)} vs stated {m.group(2)}")
        ids += seg_ids
        stated.append(int(m.group(2)))
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate IDs in T.9.2")
    if len(ids) != total or sum(stated) != total:
        raise ValueError(f"T.9.2 total mismatch: parsed {len(ids)}, stated {total}")
    return ids, stated, total


def parse_t81(text=None):
    """§T.8.1 table -> list of dict(id, description, killers[list of 'P2(c)'-style bodies, no 'V2-'])."""
    text = sdd_text() if text is None else text
    sec = _section(text, "### T.8.1 ", "## §T.9 ")
    rows = []
    for line in sec.splitlines():
        m = re.match(r"^\| (MU\d{2,3}) \| (.*) \| (.*) \|\s*$", line)
        if not m:
            continue
        killers_raw = re.sub(r"（[^）]*）", "", m.group(3))               # drop full-width notes ("不含 …")
        killers = re.findall(r"V2-([A-Z]\d+[a-z]?(?:\([a-z0-9]+\))*)", killers_raw)
        rows.append(dict(id=m.group(1), description=m.group(2).replace("**", ""), killers=killers))
    return rows


def check_tolerances():
    """§T.9.1 vs ruler_v2/tests/tolerances.py: 1:1 names, equal values.  Returns (rows, errors)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import tolerances as T
    sdd = parse_t91()
    rows, errs = [], []
    reg = dict(T.TABLE)
    for name, (vtxt, cls) in sdd.items():
        ident = name.replace("-", "_")
        if name not in reg:
            errs.append(f"missing in tolerances.py: {name}")
            continue
        sv = float(vtxt)
        tv = reg[name]
        same_attr = getattr(T, ident, None) == tv
        ok = (tv == sv) and same_attr and (T.CLASS.get(name) == cls)
        rows.append((name, vtxt, repr(tv), cls, "OK" if ok else "MISMATCH"))
        if not ok:
            errs.append(f"mismatch {name}: SDD {vtxt} (class {cls}) vs tolerances {tv!r} (class {T.CLASS.get(name)}), attr ok={same_attr}")
    for name in reg:
        if name not in sdd:
            errs.append(f"extra in tolerances.py (not in T.9.1): {name}")
    public = {k for k in dir(T) if re.match(r"^(TOL|THR)_", k)}
    expected = {n.replace("-", "_") for n in sdd}
    for k in sorted(public - expected):
        errs.append(f"extra public constant in tolerances.py: {k}")
    return rows, errs


if __name__ == "__main__":
    rows, errs = check_tolerances()
    print(f"{'name':14s} {'SDD':>8s} {'tolerances.py':>14s} cls  status")
    for r in rows:
        print(f"{r[0]:14s} {r[1]:>8s} {r[2]:>14s} {str(r[3]):4s} {r[4]}")
    ids, stated, total = parse_t92_ids()
    print(f"\nT.9.1 rows: {len(rows)}; errors: {len(errs)}")
    for e in errs:
        print("ERROR", e)
    print(f"T.9.2 IDs parsed: {len(ids)} (stated groups {stated}, total {total})")
    mu = parse_t81()
    print(f"T.8.1 mutants parsed: {len(mu)} ({mu[0]['id']}..{mu[-1]['id']})")
    sys.exit(1 if errs else 0)
