"""Test-set reuse counter (SDD_v2 V2-R10, B4): `results_v2/eval_log.jsonl`, an append-only hash chain, plus the
out-of-scope chain-head anchor `report/eval_anchor_v2.txt` (git-tracked).

Line format (canonical JSON, one per line):
    {"seq": n, "prev": <sha256 of the previous line's text, genesis = 64 zeros>, "kind": "official" | "waiver",
     "method": name, "method_files_sha256": ..., "time": ..., "tracks": [...], ["reason": ...]}
The hash of a line is sha256(its text without the newline).  After every appended line `EVAL_HEAD <seq> <hash>` is
printed and appended to the anchor file; verify() requires (a) seq contiguous and every `prev` equal to the hash of
the line before, (b) every anchor row (seq, hash) equal to the chain at that seq, (c) v2.1: the chain ends at its last
anchor row (no unanchored tail).  Any failure -> ChainError (the leaderboard exits 7).

Counting is by METHOD NAME (not by code hash): n = official lines of that name, m = distinct method_files_sha256
among them (information).  Replay in chain order: the (THR_EVAL_CAP + 1)-th and later official evaluation of a name
is flagged `eval_cap_exceeded` unless an UNCONSUMED waiver line of that name precedes it (each waiver cancels one
over-cap evaluation).  Waivers are written only by `scripts/grant_eval_waiver.sh <method> "<reason>"` (outside the
hash scope, needs the human's reason argument); editing harness_v2 settings is not an authorisation route.

    python -m harness_v2.evallog waiver <method> "<reason>" | verify | counts | reanchor <N> "<reason>"
"""
import os
import sys

if __name__ == "__main__" and not sys.flags.isolated:
    _entry = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ruler_v2", "entry.py")
    os.execv(sys.executable, [sys.executable, "-I", "-B", _entry, "harness_v2.evallog", *sys.argv[1:]])

import fcntl
import hashlib
import json
import time
from pathlib import Path

from . import limits

ROOT = Path(__file__).resolve().parent.parent
EVAL_LOG = ROOT / "results_v2" / "eval_log.jsonl"
ANCHOR = ROOT / "report" / "eval_anchor_v2.txt"
GENESIS = "0" * 64


class ChainError(RuntimeError):
    pass


def _canon(rec):
    return json.dumps(rec, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _h(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_chain(path=None):
    """List of (record, line_hash).  Raises ChainError if the chain is not intact."""
    path = Path(EVAL_LOG if path is None else path)
    out = []
    if not path.exists():
        return out
    prev = GENESIS
    lines = path.read_text().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for i, line in enumerate(lines, start=1):
        if not line.strip():
            raise ChainError(f"empty line {i}")
        try:
            rec = json.loads(line)
        except Exception as e:
            raise ChainError(f"line {i} is not JSON: {e}")
        if rec.get("seq") != i or rec.get("prev") != prev:
            raise ChainError(f"chain broken at line {i}")
        if _canon(rec) != line:
            raise ChainError(f"line {i} is not in canonical form")
        prev = _h(line)
        out.append((rec, prev))
    return out


def read_anchor(path=None):
    path = Path(ANCHOR if path is None else path)
    rows = []
    if path.exists():
        for line in path.read_text().splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] == "EVAL_HEAD":
                rows.append((int(parts[1]), parts[2]))
    return rows


def _check_anchors(chain, rows):
    """(a) every anchor row (seq, hash) equals the chain at that seq; (b) v2.1 item 9 (verifier finding F5): the chain
    must END at its last anchor, i.e. no line may follow the last anchor row.  A line appended by hand (a forged
    `waiver`) without an anchor row used to pass `verify`; an honest `_append` writes the anchor row before it lets
    go of the log lock, so a longer chain than the last anchor is never legitimate."""
    last = 0
    for seq, sha in rows:
        if seq > len(chain) or chain[seq - 1][1] != sha:
            raise ChainError(f"anchor mismatch at line {seq}")
        last = max(last, seq)
    if len(chain) != last:
        raise ChainError(f"unanchored tail: the chain has {len(chain)} line(s) but the last anchor row is for line {last}")


def _verify_nolock(log, anchor):
    chain = read_chain(log)
    _check_anchors(chain, read_anchor(anchor))
    return chain


def verify(log=None, anchor=None):
    """Raise ChainError unless the chain is intact, matches every anchor row AND ends at its last anchor row (v2.1
    item 9).  Returns the chain.  Reads under a SHARED lock on the log (an append in progress holds it exclusively
    until its anchor row is written), so a reader never sees a half-finished append as an unanchored tail."""
    path = Path(EVAL_LOG if log is None else log)
    anchor = ANCHOR if anchor is None else anchor
    fd = None
    try:
        fd = os.open(str(path), os.O_RDONLY)
        fcntl.flock(fd, fcntl.LOCK_SH)
    except OSError:
        fd = None                                  # no log yet (empty chain) or not lockable: plain read
    try:
        return _verify_nolock(path, anchor)
    finally:
        if fd is not None:
            os.close(fd)


def _append(rec, log, anchor):
    log, anchor = Path(log), Path(anchor)
    log.parent.mkdir(parents=True, exist_ok=True)
    anchor.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(log), os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        chain = _verify_nolock(log, anchor)
        prev = chain[-1][1] if chain else GENESIS
        rec = dict(rec, seq=len(chain) + 1, prev=prev)
        text = _canon(rec)
        os.write(fd, (text + "\n").encode())
        head = (rec["seq"], _h(text))
        with open(anchor, "a") as f:                # v2.1 item 9: the anchor row is written INSIDE the log lock
            f.write(f"EVAL_HEAD {head[0]} {head[1]}\n")
            f.flush()
            os.fsync(f.fileno())
    finally:
        os.close(fd)
    print(f"EVAL_HEAD {head[0]} {head[1]}")
    return head


def check_anchor_against_git(anchor=None, repo=None, ref="HEAD"):
    """v2.1 item 9 (red-team review): the anchor file is writable by the same uid as a method, so a rewritten chain plus a
    rewritten anchor file used to pass `verify`.  The anchor file is git-tracked (outside the hash scope): the rows
    COMMITTED at `ref` must be a prefix of the current rows (anchors only ever grow).  Returns
    "ok" | "no_git_reference" (not a git checkout, git missing, or the file was never committed: nothing to compare)
    and raises ChainError when a committed row was changed or removed.  Run by the leaderboard before it scores
    anything; it cannot help against someone who also rewrites git history (documented residual)."""
    import subprocess
    anchor = Path(ANCHOR if anchor is None else anchor)
    repo = Path(ROOT if repo is None else repo)
    try:
        rel = os.path.relpath(str(anchor.resolve()), str(repo.resolve()))
        r = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{rel}"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return "no_git_reference"
    if r.returncode != 0:
        return "no_git_reference"
    committed = []
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "EVAL_HEAD":
            committed.append((int(parts[1]), parts[2]))
    current = read_anchor(anchor)
    if current[:len(committed)] != committed:
        raise ChainError(f"anchor file differs from the version committed at {ref}: a committed anchor row was changed or removed")
    return "ok"


def reanchor(expect_lines, reason, log=None, anchor=None):
    """v2.1 item 9: recovery tool for a LEGITIMATE append that was interrupted between the log line and its anchor row
    (code before v2.1 wrote the anchor outside the log lock; a crash or kill in between leaves an unanchored tail that
    `verify` now rejects for good).  A human runs `python -m harness_v2.evallog reanchor <N> "<reason>"` after reading
    the printed tail lines: N must equal the number of unanchored lines, the reason must be non-empty, the chain
    itself must be intact, and the anchor file only ever gets rows APPENDED (EVAL_HEAD rows for the tail plus one
    `# REANCHOR` comment line).  Nothing is rewritten.  Returns the number of rows added."""
    log = EVAL_LOG if log is None else log
    anchor = Path(ANCHOR if anchor is None else anchor)
    if not reason or not str(reason).strip():
        raise ValueError("reanchor needs the human's reason")
    fd = os.open(str(log), os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        chain = read_chain(log)
        rows = read_anchor(anchor)
        for seq, sha in rows:
            if seq > len(chain) or chain[seq - 1][1] != sha:
                raise ChainError(f"anchor mismatch at line {seq}")
        last = max((q for q, _ in rows), default=0)
        tail = chain[last:]
        if len(tail) != int(expect_lines):
            raise ValueError(f"the chain has {len(tail)} unanchored line(s), not {expect_lines}")
        for rec, h in tail:
            print(f"UNANCHORED {_canon(rec)}")
        if not tail:
            return 0
        with open(anchor, "a") as f:
            for i, (rec, h) in enumerate(tail, start=last + 1):
                f.write(f"EVAL_HEAD {i} {h}\n")
            f.write("# REANCHOR %s lines %d-%d reason: %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), last + 1,
                                                            len(chain), " ".join(str(reason).split())))
            f.flush()
            os.fsync(f.fileno())
        return len(tail)
    finally:
        os.close(fd)


def replay(chain, cap=None):
    """Per-line annotation in chain order: for official lines {'n': nth official of that name, 'flagged': bool,
    'waived': bool}; waiver lines {'waiver': True}."""
    cap = limits.THR_EVAL_CAP if cap is None else cap
    n, avail, ann = {}, {}, []
    for rec, _ in chain:
        m = rec["method"]
        if rec["kind"] == "waiver":
            avail[m] = avail.get(m, 0) + 1
            ann.append({"waiver": True})
        else:
            n[m] = n.get(m, 0) + 1
            flagged = waived = False
            if n[m] > cap:
                if avail.get(m, 0) > 0:
                    avail[m] -= 1
                    waived = True
                else:
                    flagged = True
            ann.append({"n": n[m], "flagged": flagged, "waived": waived})
    return ann


def summary(chain=None, log=None, cap=None):
    """{method: {'n': official count, 'versions': distinct method hashes, 'flagged': latest official line flagged,
    'waivers_left': unconsumed waivers}} (information + the flag used by the leaderboard)."""
    chain = read_chain(log) if chain is None else chain
    ann = replay(chain, cap)
    out = {}
    for (rec, _), a in zip(chain, ann):
        m = rec["method"]
        d = out.setdefault(m, {"n": 0, "hashes": set(), "flagged": False, "waivers": 0, "waived": 0})
        if rec["kind"] == "waiver":
            d["waivers"] += 1
        else:
            d["n"] += 1
            d["hashes"].add(rec.get("method_files_sha256"))
            d["flagged"] = a["flagged"]
            d["waived"] += 1 if a["waived"] else 0
    for m, d in out.items():
        d["versions"] = len(d.pop("hashes"))
        d["waivers_left"] = d["waivers"] - d["waived"]
    return out


def record_official(method, method_files_sha256, tracks, log=None, anchor=None, now=None):
    """Append one official test-set evaluation of `method` (one line per evaluation, not per track).  Returns
    {'seq', 'hash', 'n', 'flagged'} where n = this name's official count after this line."""
    log = EVAL_LOG if log is None else log
    anchor = ANCHOR if anchor is None else anchor
    head = _append({"kind": "official", "method": method, "method_files_sha256": method_files_sha256,
                    "time": time.time() if now is None else now, "tracks": sorted(tracks)}, log, anchor)
    s = summary(log=log)[method]
    return {"seq": head[0], "hash": head[1], "n": s["n"], "flagged": s["flagged"]}


def grant_waiver(method, reason, log=None, anchor=None):
    if not reason or not str(reason).strip():
        raise ValueError("a waiver needs the human's reason")
    log = EVAL_LOG if log is None else log
    anchor = ANCHOR if anchor is None else anchor
    return _append({"kind": "waiver", "method": method, "method_files_sha256": None, "reason": str(reason),
                    "time": time.time(), "tracks": []}, log, anchor)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["waiver"] and len(argv) == 3 and argv[1] and argv[2].strip():
        grant_waiver(argv[1], argv[2])
        return 0
    if argv[:1] == ["reanchor"] and len(argv) == 3:
        try:
            n = reanchor(int(argv[1]), argv[2])
        except (ChainError, ValueError) as e:
            print(f"REANCHOR REFUSED {e}")
            return 7
        print(f"REANCHOR OK rows={n}")
        return 0
    if argv[:1] == ["verify"] and len(argv) == 1:
        try:
            ch = verify()
            git_state = check_anchor_against_git()
        except ChainError as e:
            print(f"EVAL LOG INVALID {e}")
            return 7
        print(f"EVAL LOG OK lines={len(ch)} anchor_vs_git={git_state}")
        return 0
    if argv[:1] == ["counts"]:
        try:
            s = summary(verify())
        except ChainError as e:
            print(f"EVAL LOG INVALID {e}")
            return 7
        for m, d in sorted(s.items()):
            print(f"{m} evals={d['n']}（版本數 {d['versions']}）{' flagged:eval_cap_exceeded' if d['flagged'] else ''}")
        return 0
    print('usage: evallog waiver <method> "<reason>" | verify | counts', file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
