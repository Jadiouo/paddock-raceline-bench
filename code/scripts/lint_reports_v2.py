"""Report lint (SDD_v2 s8.5 / s9 items 3, 4, 11).

Usage:  .venv/bin/python -I -B scripts/lint_reports_v2.py {calibration|mutation|mutation21|measured|verifier}

calibration  report/gcal_v2.md main table (the SDD calls it calibration_v2.md; report/calibration_v2.md is a short
             pointer file and must name gcal_v2.md).  Checks, per B/C constant of SDD s.T.9.1:
               - exactly one main row (rows whose name is `CONST (...)` / `CONST <- ...` are supplementary
                 diagnostics and are listed but not counted);
               - the "provisional value" cell equals the s.T.9.1 value in the pre-G1 baseline (git commit eb484ef, r8);
               - tightened_only: proposed value is not wider than the provisional value (lower-bound constants
                 THR-T3S-LO / THR-LAP-LO: not lower; all others: not higher);
               - floors_ok: where the E-column states `FLOOR x`, proposed value >= x; every "不校準" row has a reason;
               - the current s.T.9.1 value in docs/SDD_v2.md is not wider than the baseline either.
             OK: `CALIBRATION LINT OK rows=<n> tightened_only=True floors_ok=True`
mutation     report/mutation_v2.md + results_v2/mutation_report.json (read only).  Checks: every main MU row is
             killed, IDs contiguous MU01..MUn with n == 92 (SDD s.9 item 4), the stated totals agree with the rows
             and the JSON, no survivors in the main list, the recorded candidate hash equals h_f in RULER_V2.sha256.
             OK: `MUTATION LINT OK`
mutation21   (v2.1) report/mutation_v2_1.md + results_v2/mutation_report_v2_1.json: same checks with n == number of
             mutants in ruler_v2/tests/mutants/mutants.json (MU01..MU115) and the bound hash == the CANDIDATE hash
             (`integrity --candidate`) because v2.1 is not frozen yet.  OK: `MUTATION21 LINT OK`
measured     report/measured_errors_v2.md: one row per B/C constant.  OK: `MEASURED LINT OK rows=<n>`
verifier     report/verifier_v2.md: at least 5 `## ` sections with (a)-(e) headings.  OK: `VERIFIER LINT OK sections=<n>`
Any violation prints `<NAME> LINT FAIL <reason>` lines and exits 1.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "report"
BASELINE_COMMIT = "eb484ef"          # SDD r8: last revision before the G1 (r10) tightening
LOWER_BOUND = {"THR-T3S-LO", "THR-LAP-LO"}   # tighter = higher
NUM = r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"


def cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.replace("\x00", "|").strip() for c in s.replace("\\|", "\x00").split("|")]


def sdd_table(text):
    """{name: (value_str, class)} from the s.T.9.1 table of an SDD text."""
    m = re.search(r"^### T\.9\.1.*?^### T\.9\.2", text, re.S | re.M)
    out = {}
    for line in (m.group(0) if m else "").splitlines():
        c = cells(line)
        if len(c) >= 3 and re.match(r"^(TOL|THR)-[A-Za-z0-9-]+$", c[0]) and re.match(r"^" + NUM + "$", c[1]):
            out[c[0]] = (c[1], c[2])
    return out


def baseline_table():
    r = subprocess.run(["git", "show", BASELINE_COMMIT + ":docs/SDD_v2.md"], cwd=str(ROOT), capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("cannot read baseline SDD (%s): %s" % (BASELINE_COMMIT, r.stderr.strip()))
    return sdd_table(r.stdout)


def first_num(s):
    m = re.search(NUM, s.replace("`", ""))
    return float(m.group(0)) if m else None


def proposed_value(cell):
    """Proposed value: the number after the last arrow if present, else the first number; None for 不校準/dash."""
    c = cell.replace("`", "").strip()
    if c in ("", "—", "-", "--"):
        return None
    if "→" in c:
        c = c.split("→")[-1]
    return first_num(c)


def lint_calibration():
    errs = []
    gcal = REPORT / "gcal_v2.md"
    ptr = REPORT / "calibration_v2.md"
    if not gcal.exists():
        return ["report/gcal_v2.md missing"], 0, None, None
    if not ptr.exists():
        errs.append("report/calibration_v2.md (pointer file) missing")
    elif "gcal_v2.md" not in ptr.read_text():
        errs.append("report/calibration_v2.md does not reference gcal_v2.md")
    base = baseline_table()
    cur = sdd_table((ROOT / "docs" / "SDD_v2.md").read_text())
    bc = {k: v for k, v in base.items() if v[1] in ("B", "C")}
    main, supp = {}, []
    hdr = None
    in_main = False
    for line in gcal.read_text().splitlines():
        if line.startswith("## "):
            in_main = line.startswith("## 2.")
            continue
        if not in_main or not line.startswith("|"):
            continue
        c = cells(line)
        if c[0] == "常數":
            hdr = c
            continue
        if hdr is None or set(c[0]) <= set("-: ") or len(c) < len(hdr):
            continue
        name = c[0].replace("`", "")
        if re.match(r"^(TOL|THR)-[A-Za-z0-9-]+$", name):
            if name in main:
                errs.append("%s: more than one main row" % name)
            main[name] = dict(zip(hdr, c))
        else:
            supp.append(name)
    tight_ok = floors_ok = True
    for name in bc:
        if name not in main:
            errs.append("%s: no main row" % name)
    for name in main:
        if name not in bc:
            errs.append("%s: row for a constant that is not B/C in s.T.9.1" % name)
    for name, row in main.items():
        if name not in bc:
            continue
        prov = first_num(row["暫定值"])
        base_v = float(bc[name][0])
        if prov is None or abs(prov - base_v) > 1e-12 * max(1.0, abs(base_v)):
            errs.append("%s: provisional value %s != s.T.9.1 baseline %s" % (name, row["暫定值"], bc[name][0]))
        new = proposed_value(row["建議值"])
        text_all = " ".join(row.values())
        if new is None:
            if "不校準" not in text_all:
                errs.append("%s: no proposed value and not marked 不校準" % name)
            elif not re.search(r"不校準.{2,}", row.get("E 的量法", "") + row.get("判定", "")):
                errs.append("%s: 不校準 without a reason" % name)
            continue
        wider = new < base_v - 1e-15 if name in LOWER_BOUND else new > base_v * (1 + 1e-12)
        if wider:
            tight_ok = False
            errs.append("%s: proposed %s is wider than provisional %s" % (name, new, base_v))
        m = re.search(r"FLOOR\s*(" + NUM + ")", row.get("E 的量法", ""))
        if m and new < float(m.group(1)) * (1 - 1e-12):
            floors_ok = False
            errs.append("%s: proposed %s is below FLOOR %s" % (name, new, m.group(1)))
        if name in cur:
            cv = float(cur[name][0])
            cw = cv < base_v - 1e-15 if name in LOWER_BOUND else cv > base_v * (1 + 1e-12)
            if cw:
                tight_ok = False
                errs.append("%s: current SDD s.T.9.1 value %s is wider than baseline %s" % (name, cv, base_v))
    if supp:
        sys.stderr.write("note: %d supplementary rows not counted: %s\n" % (len(supp), "; ".join(supp)))
    return errs, len(main), tight_ok, floors_ok


def candidate_hash():
    """Hash of the current tree (same algorithm and file set as the freeze; writes nothing)."""
    r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v2" / "entry.py"), "integrity", "--candidate"],
                       capture_output=True, text=True, cwd=str(ROOT))
    m = re.search(r"RULER CANDIDATE ([0-9a-f]{64})", r.stdout)
    return m.group(1) if m else None


def lint_mutation(v21=False):
    errs = []
    md_p = REPORT / ("mutation_v2_1.md" if v21 else "mutation_v2.md")
    js_p = ROOT / "results_v2" / ("mutation_report_v2_1.json" if v21 else "mutation_report.json")
    hf_p = ROOT / "RULER_V2.sha256"
    if not md_p.exists() or not js_p.exists():
        return [f"{md_p.name} or {js_p.name} missing"]
    md = md_p.read_text()
    # everything from the "歷史" heading on is superseded history (older ruler hash); not part of the main list
    md = re.split(r"(?m)^#+ .*歷史紀錄.*$", md, maxsplit=1)[0]
    js = json.loads(js_p.read_text())
    # v2.1: the candidate is NOT frozen yet (no new manifest), the bound hash is the candidate hash of the tree
    hf = candidate_hash() if v21 else (hf_p.read_text().split()[0] if hf_p.exists() else None)
    # main-list rows: sections before "記錄用變體" / "最終驗證"; skip variants (id with letter suffix)
    rows, sect = {}, ""
    for line in md.splitlines():
        if line.startswith("#"):
            sect = line
            continue
        if "記錄用" in sect or "最終驗證" in sect:
            continue
        m = re.match(r"^\| (MU\d{2,3}) \|", line)
        if m:
            c = cells(line)
            # result column: the table may have extra columns (e.g. 執行帳號) between it and the time column
            cand = [x.replace("*", "").strip().lower() for x in c[1:]]
            res = next((x for x in cand if x in ("killed", "survived", "invalid")), "")
            if res in ("killed", "survived", "invalid"):    # skip non-result tables (e.g. rewritten-patch notes)
                rows.setdefault(m.group(1), []).append(res)
    ids = sorted(rows, key=lambda x: int(x[2:]))
    n = len(ids)
    if ids != ["MU%02d" % i for i in range(1, n + 1)]:
        errs.append("MU ids not contiguous from MU01: %s..%s (%d)" % (ids[:1], ids[-1:], n))
    want_n = len(json.loads((ROOT / "ruler_v2" / "tests" / "mutants" / "mutants.json").read_text())["mutants"]) if v21 else 92
    if n != want_n:
        errs.append("main list has %d MU rows, expected %d (%s)" % (n, want_n, "mutants.json" if v21 else "SDD s.9 item 4: MU01-MU92"))
    bad = [k for k, v in rows.items() if any(x != "killed" for x in v)]
    if bad:
        errs.append("not killed: " + ", ".join(bad))
    dup = [k for k, v in rows.items() if len(v) > 1]
    if dup:
        errs.append("duplicated rows: " + ", ".join(dup))
    tot = re.findall(r"變異總數\W{0,3}(\d+)[^，]{0,40}，\s*殺死\W{0,3}(\d+)", md)
    if not tot:
        errs.append("no '變異總數 N，殺死 M' statement")
    else:
        t, k = map(int, tot[-1])
        if t != n or k != n:
            errs.append("md states total=%d killed=%d, rows say %d" % (t, k, n))
    if js.get("total") != n or js.get("killed") != n or js.get("survivors"):
        errs.append("JSON total=%s killed=%s survivors=%d vs md rows=%d" % (js.get("total"), js.get("killed"),
                                                                           len(js.get("survivors") or []), n))
    if hf is None:
        errs.append("RULER_V2.sha256 missing; cannot check the bound hash")
    else:
        if js.get("candidate_hash") != hf:
            errs.append("JSON candidate_hash %s != %s %s" % (str(js.get("candidate_hash"))[:12], "candidate" if v21 else "h_f", hf[:12]))
        if not any("候選雜湊" in l and hf in l for l in md.splitlines()):
            errs.append("%s has no 候選雜湊 line carrying %s" % (md_p.name, hf[:12]))
    return errs


def lint_measured():
    p = REPORT / "measured_errors_v2.md"
    if not p.exists():
        return ["report/measured_errors_v2.md missing"], 0
    bc = {k for k, v in baseline_table().items() if v[1] in ("B", "C")}
    seen = {}
    for line in p.read_text().splitlines():
        c = cells(line) if line.startswith("|") else []
        if c and re.match(r"^`?(TOL|THR)-[A-Za-z0-9-]+`?$", c[0]):
            seen.setdefault(c[0].strip("`"), []).append(c)
    errs = ["%s: no row" % k for k in sorted(bc - set(seen))]
    errs += ["%s: %d rows" % (k, len(v)) for k, v in seen.items() if len(v) != 1 and k in bc]
    errs += ["%s: not a B/C constant" % k for k in sorted(set(seen) - bc)]
    for k, v in seen.items():
        if len(v[0]) < 4 or any(not x for x in v[0][:4]):
            errs.append("%s: row needs 4 non-empty cells (name, measured, tolerance, multiple)" % k)
    return errs, len(bc & set(seen))


def lint_verifier():
    p = REPORT / "verifier_v2.md"
    if not p.exists():
        return ["report/verifier_v2.md missing"], 0
    heads = [l for l in p.read_text().splitlines() if l.startswith("## ")]
    errs = []
    if len(heads) < 5:
        errs.append("only %d '## ' sections (need >= 5)" % len(heads))
    for tag in "abcde":
        if not any(re.search(r"\(%s\)|（%s）|^## %s[.)、]" % (tag, tag, tag), h) for h in heads):
            errs.append("no heading marked (%s)" % tag)
    return errs, len(heads)


def fail(name, errs):
    for e in errs:
        print("%s LINT FAIL %s" % (name, e))
    return 1


def main(argv):
    if len(argv) != 2 or argv[1] not in ("calibration", "mutation", "mutation21", "measured", "verifier"):
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "calibration":
        errs, rows, t, f = lint_calibration()
        if errs:
            return fail("CALIBRATION", errs)
        print("CALIBRATION LINT OK rows=%d tightened_only=%s floors_ok=%s" % (rows, t, f))
    elif cmd == "mutation":
        errs = lint_mutation()
        if errs:
            return fail("MUTATION", errs)
        print("MUTATION LINT OK")
    elif cmd == "mutation21":
        errs = lint_mutation(v21=True)
        if errs:
            return fail("MUTATION21", errs)
        print("MUTATION21 LINT OK")
    elif cmd == "measured":
        errs, n = lint_measured()
        if errs:
            return fail("MEASURED", errs)
        print("MEASURED LINT OK rows=%d" % n)
    else:
        errs, n = lint_verifier()
        if errs:
            return fail("VERIFIER", errs)
        print("VERIFIER LINT OK sections=%d" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
