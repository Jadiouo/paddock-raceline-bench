"""V2-G1 ... V2-G6: tests of the test tree itself (SDD_v2 T.0.8).

These tests look at the WHOLE tree (every *.py under ruler_v3/tests, the collected ID set, the mutant list).
While other test files are still unwritten, the ID-set / mutant-killer checks fail by design
(V2-G1 collected IDs, V2-G3 test names, V2-G5): never edit the lists to make them pass.
"""
import ast
import configparser
import json
import math
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

from ruler_v3.tests import oracle, sdd_tables, tolerances

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "ruler_v3" / "tests"
ID_RE = re.compile(r"^test_V2_([A-Z]\d+[a-z]?)(?:_|$)")

# T.1.12 constants (named so that comparisons below contain no float literals)
RHO_LO, RHO_HI = 0.2, 0.8
DT_CTRL = 0.02                      # control step, s
V_200_KMH_X105 = 200.0 / 3.6 * 1.05  # T.1.12 item 3
A_Y_3G = 3.0 * 9.80665
AX_RANGE = (-14.0, 10.0)
VX_RANGE_END = 85.0
T3_RADII = (60.0, 100.0, 200.0)


# --------------------------------------------------------------------------- shared helpers
def _py_files():
    return sorted(p for p in TESTS.rglob("*.py") if "__pycache__" not in p.parts)


@lru_cache(maxsize=None)
def _tree(path_str):
    return ast.parse(Path(path_str).read_text(encoding="utf-8"), filename=path_str)


def _rel(path):
    return str(Path(path).relative_to(ROOT))


def _name_chain(node):
    """dotted name of an Attribute/Name chain, or ''."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def _test_functions(tree):
    """top-level test_* functions and methods of Test* classes."""
    out = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            out.append(node)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            out += [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")]
    return out


@lru_cache(maxsize=None)
def _collected_items():
    """pytest --collect-only -q in a fresh interpreter -> list of (file, function name, nodeid)."""
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    r = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", str(TESTS), "--collect-only", "-q"],
                       cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=900)
    items = []
    for line in r.stdout.splitlines():
        if "::" not in line or line.startswith((" ", "=")):
            continue
        segs = line.strip().split("::")
        func = segs[-1].split("[", 1)[0]
        items.append((segs[0], func, line.strip()))
    return r.returncode, items, r.stdout[-2000:], r.stderr[-2000:]


def _id_of(func_name):
    m = ID_RE.match(func_name)
    return m.group(1) if m else None


# --------------------------------------------------------------------------- V2-G1
def test_V2_G1_no_skip_xfail_or_collection_hooks():
    """(1) no skip / skipif / xfail / importorskip / unittest.skip* / pytest_collection_modifyitems anywhere."""
    bad = []
    for f in _py_files():
        for node in ast.walk(_tree(str(f))):
            ident = None
            if isinstance(node, ast.Attribute):
                ident = node.attr
            elif isinstance(node, ast.Name):
                ident = node.id
            elif isinstance(node, ast.alias):
                ident = node.name.split(".")[-1]
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                ident = node.name
            if ident is None:
                continue
            low = ident.lower()
            if low.startswith(("skip", "xfail")) or low == "importorskip" or ident == "pytest_collection_modifyitems":
                bad.append(f"{_rel(f)}:{getattr(node, 'lineno', '?')} {ident}")
    assert not bad, "forbidden skip/xfail/collection-hook identifiers: " + "; ".join(bad)


def test_V2_G1_no_empty_or_early_exit_tests():
    """(2) no test whose first statement is return/pass/assert True/assert 1; no unconditional early return; no exit calls."""
    bad = []
    exits = {"pytest.exit", "sys.exit", "os._exit", "exit", "quit"}
    for f in _py_files():
        for fn in _test_functions(_tree(str(f))):
            body = list(fn.body)
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                body = body[1:]
            if not body:
                bad.append(f"{_rel(f)}:{fn.lineno} {fn.name}: empty body")
                continue
            first = body[0]
            if isinstance(first, (ast.Return, ast.Pass)):
                bad.append(f"{_rel(f)}:{fn.lineno} {fn.name}: first statement is {type(first).__name__}")
            if isinstance(first, ast.Assert) and isinstance(first.test, ast.Constant) and first.test.value:
                bad.append(f"{_rel(f)}:{fn.lineno} {fn.name}: first statement is a constant-true assert")
            for i, st in enumerate(body):
                if isinstance(st, ast.Return) and i != len(body) - 1:
                    bad.append(f"{_rel(f)}:{st.lineno} {fn.name}: unconditional early return")
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and _name_chain(node.func) in exits:
                    bad.append(f"{_rel(f)}:{node.lineno} {fn.name}: calls {_name_chain(node.func)}")
    assert not bad, "; ".join(bad)


def test_V2_G1_no_swallowed_failures():
    """(3) no bare except; no except Exception/BaseException/AssertionError that continues silently."""
    swallow = {"Exception", "BaseException", "AssertionError"}
    bad = []
    for f in _py_files():
        for node in ast.walk(_tree(str(f))):
            if not isinstance(node, ast.ExceptHandler):
                continue
            if node.type is None:
                bad.append(f"{_rel(f)}:{node.lineno} bare except")
                continue
            elts = node.type.elts if isinstance(node.type, ast.Tuple) else [node.type]
            names = {_name_chain(e).split(".")[-1] for e in elts}
            if names & swallow and node.body and isinstance(node.body[0], (ast.Pass, ast.Continue, ast.Return)):
                bad.append(f"{_rel(f)}:{node.lineno} except {sorted(names & swallow)} followed by {type(node.body[0]).__name__}")
    assert not bad, "; ".join(bad)


def test_V2_G1_no_patching_of_registry_modules():
    """(4) no monkeypatch.setattr / mock.patch / attribute assignment on tolerances, oracle, ruler_v3.tests.*"""
    guarded = ("tolerances", "oracle", "ruler_v3.tests")
    patch_names = {"setattr", "delattr", "patch", "setitem", "delitem"}
    bad = []
    for f in _py_files():
        for node in ast.walk(_tree(str(f))):
            if isinstance(node, ast.Call):
                chain = _name_chain(node.func)
                last = chain.split(".")[-1]
                is_patch = last in patch_names or (last in {"object", "dict", "multiple"} and "patch" in chain.split(".")[:-1])
                if is_patch:
                    text = " ".join(ast.unparse(a) for a in list(node.args) + [k.value for k in node.keywords])
                    if any(g in text for g in guarded):
                        bad.append(f"{_rel(f)}:{node.lineno} {chain}({text[:60]})")
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                targets = [node.target]
            elif isinstance(node, ast.Delete):
                targets = node.targets
            for t in targets:
                if isinstance(t, (ast.Attribute, ast.Subscript)):
                    root = ast.unparse(t)
                    if any(root.startswith(g) or ("." + g) in root or ("'" + g) in root for g in guarded):
                        bad.append(f"{_rel(f)}:{node.lineno} assignment to {root[:60]}")
    assert not bad, "; ".join(bad)


def test_V2_G1_ini_has_no_selection_options():
    """(5) pytest.ini (and conftest) must not select / deselect / ignore tests."""
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(TESTS / "pytest.ini")
    assert cp.has_section("pytest")
    tokens = []
    for _, value in cp.items("pytest"):
        tokens += value.replace("=", " ").split()
    forbidden = ("-k", "-m", "--deselect", "--ignore", "--ignore-glob", "--lf", "--ff", "--sw", "--maxfail", "-x", "--co", "--collect-only")
    hits = [t for t in tokens if t.startswith(forbidden)]
    assert not hits, "selection options in pytest.ini: " + " ".join(hits)
    keys = set(cp.options("pytest"))
    assert not (keys & {"norecursedirs", "testpaths", "collect_ignore"}), "directory filters in pytest.ini"
    conf = _tree(str(TESTS / "conftest.py"))
    names = {t.id for n in ast.walk(conf) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    assert not (names & {"collect_ignore", "collect_ignore_glob"}), "collect_ignore in conftest.py"


def test_V2_G1_collected_ids_and_counts_match_manifest():
    """(6) collected IDs == §T.9.2 list; per-ID cell count == collect_manifest.json (>= 1); total == sum."""
    ids, _, total = sdd_tables.parse_t92_ids()
    manifest = json.loads((TESTS / "collect_manifest.json").read_text())
    want = {"V2-" + i for i in ids}
    assert set(manifest) == want, f"manifest keys differ from T.9.2: missing {sorted(want - set(manifest))}, extra {sorted(set(manifest) - want)}"
    assert len(manifest) == total
    assert all(isinstance(v, int) and v >= 1 for v in manifest.values())
    rc, items, out_tail, err_tail = _collected_items()
    assert rc == 0, "collect-only failed:\n" + out_tail + err_tail
    counts, orphans = {}, []
    for _, func, node in items:
        i = _id_of(func)
        if i is None or ("V2-" + i) not in want:
            orphans.append(node)
        else:
            counts["V2-" + i] = counts.get("V2-" + i, 0) + 1
    assert not orphans, f"{len(orphans)} collected items without a valid V2 ID prefix, e.g. {orphans[:3]}"
    wrong = {k: (counts[k], manifest[k]) for k in counts if counts[k] != manifest[k]}
    assert not wrong, f"collected cells != manifest (collected, manifest): {wrong}"
    missing = sorted(want - set(counts))
    assert not missing, f"{len(missing)} IDs have no collected test (tests not yet written?): {missing}"
    assert sum(counts.values()) == sum(manifest.values())


# --------------------------------------------------------------------------- V2-G2
def test_V2_G2_tests_are_in_hash_scope():
    """every file under ruler_v3/tests is listed by RULER_V3.sha256 (frozen) or `integrity --candidate --list` (unfrozen)."""
    manifest_file = ROOT / "RULER_V3.sha256"
    if manifest_file.exists():
        listing = manifest_file.read_text()
    else:
        r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "ruler_v3" / "entry.py"), "integrity", "--candidate", "--list"],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        listing = r.stdout
    listed = set(re.findall(r"(?:^|\s)(ruler_v3/tests/\S+)", listing, flags=re.M))
    on_disk = {_rel(p) for p in TESTS.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert on_disk, "no files found under ruler_v3/tests"
    required = {p for p in on_disk if p.endswith((".py", ".json", ".ini"))}
    missing = sorted(required - listed)
    assert not missing, "files under ruler_v3/tests not covered by the hash listing: " + ", ".join(missing)
    for must in ("tolerances.py", "oracle.py", "collect_manifest.json", "pytest.ini", "conftest.py", "mutants/mutants.json"):
        assert "ruler_v3/tests/" + must in listed, must


# --------------------------------------------------------------------------- V2-G3
def test_V2_G3_tolerances_equal_sdd_table():
    """§T.9.1 table == tolerances.py, 1:1, equal values and classes."""
    rows, errs = sdd_tables.check_tolerances()
    assert not errs, "; ".join(errs)
    assert len(rows) == len(sdd_tables.parse_t91())
    table = sdd_tables.parse_t91()
    for name, (vtxt, cls) in table.items():
        assert tolerances.TABLE[name] == float(vtxt), name
        assert getattr(tolerances, name.replace("-", "_")) == float(vtxt), name
    # B and C are provisional until G-CAL (T.0.9)
    assert tolerances.PROVISIONAL == {n for n, (_, c) in table.items() if c in ("B", "C")}


_TOL_KW = {"rel", "abs", "atol", "rtol", "rel_tol", "abs_tol"}
_FLOAT_OK = (0.0, 1.0, 2.0)


def _tolerance_attr(node):
    """tolerances.<TOL_/THR_ constant>  ->  (True, SDD name or None if unregistered, restricted?)."""
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "tolerances" \
            and node.attr.startswith(("TOL_", "THR_")):
        name = next((n for n in tolerances.TABLE if n.replace("-", "_") == node.attr), None)
        return True, name, (name is None or tolerances.CLASS[name] in ("A", "B", "C"))
    return False, None, False


def _contains_tolerance(node):
    return any(_tolerance_attr(n)[0] for n in ast.walk(node))


def _is_int_const(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool) and node.value >= 1


def _allowed_tol_expr(node):
    """tolerances.X  or  tolerances.X * <positive int>  or  <positive int> * tolerances.X"""
    if _tolerance_attr(node)[0]:
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return (_tolerance_attr(node.left)[0] and _is_int_const(node.right)) or (_is_int_const(node.left) and _tolerance_attr(node.right)[0])
    return False


def _literal_zero(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool) and node.value == 0


def _non_trivial_float(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, float) and node.value not in _FLOAT_OK


def _has_nontrivial_float(node):
    return any(_non_trivial_float(n) for n in ast.walk(node))


# keyword names that carry integrator / algorithm parameters (r6 V2-G3 (i)); `options=` and `**` are always sinks
_ALGO_KW = _TOL_KW | {"xtol", "tol", "ftol", "gtol", "eps", "epsilon", "step", "h", "dx", "max_step", "first_step",
                      "min_step", "xatol", "fatol", "options", "bracket", "bounds", "x0", "maxiter", "maxfev"}


def _names_in(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _pure_number_holder(node, known=frozenset()):
    """True if the expression is built only from numeric literals (and containers / arithmetic of them, and already
    tainted names): a *held number*, as opposed to a value computed from the run (calls, attributes, subscripts of data)."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (int, float)) and not isinstance(node.value, bool)
    if isinstance(node, ast.Name):
        return node.id in known
    if isinstance(node, ast.UnaryOp):
        return _pure_number_holder(node.operand, known)
    if isinstance(node, ast.BinOp):
        return _pure_number_holder(node.left, known) and _pure_number_holder(node.right, known)
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return all(_pure_number_holder(e, known) for e in node.elts)
    if isinstance(node, ast.Dict):
        return all(k is not None and _pure_number_holder(k, known) or isinstance(k, ast.Constant) for k in node.keys) \
            and all(_pure_number_holder(v, known) for v in node.values)
    if isinstance(node, ast.Subscript):                      # ODE_OPTS["rtol"]
        return _pure_number_holder(node.value, known)
    return False


def _walk_scope(node):
    """ast.walk that does not descend into nested function / lambda / class bodies (their own scopes)."""
    todo = [node]
    while todo:
        n = todo.pop()
        yield n
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                todo.append(c)


_MEASURE_FUNCS = {"abs", "fabs", "ptp", "norm", "max", "min", "amax", "amin", "nanmax", "nanmin", "std", "mean"}


_ERR_WORDS = ("err", "dev", "resid", "diff", "ptp", "worst", "slack", "gap", "miss", "rel")


def _is_error_expression(node):
    """an error / spread measure: ptp(...), norm(...), std(...), abs/max/min/mean over a difference or a ratio, or any name /
    key / attribute whose identifier says it is an error (err, dev, resid, diff, ptp, worst, ...): a held number compared with
    such a quantity is on the tolerance end of the comparison."""
    for x in ast.walk(node):
        if isinstance(x, ast.Call):
            fn = _name_chain(x.func).split(".")[-1]
            if fn in ("ptp", "norm", "std"):
                return True
            if fn in _MEASURE_FUNCS and any(isinstance(y, ast.BinOp) and isinstance(y.op, (ast.Sub, ast.Div)) for a in x.args for y in ast.walk(a)):
                return True
        if isinstance(x, ast.Attribute) and _name_chain(x).startswith("tolerances."):
            continue                                                     # a registered name is never evidence of an error quantity
        ident = x.id if isinstance(x, ast.Name) else x.attr if isinstance(x, ast.Attribute) else \
            x.value if isinstance(x, ast.Constant) and isinstance(x.value, str) else None
        if ident is not None and any(w in ident.lower() for w in _ERR_WORDS):
            return True
    return False


def _is_tolerance_comparison(cmp_node, name_operand):
    """the other operands are error expressions: the held number is then on the tolerance end of the comparison"""
    others = [o for o in [cmp_node.left] + list(cmp_node.comparators) if o is not name_operand]
    return any(_is_error_expression(o) for o in others)


def _scope_taint(body_nodes, inherited):
    """names bound to a held number containing a float other than 0, 1, 2 (dict / tuple / list / set contents included)."""
    tainted = dict(inherited)
    for _ in range(4):                                         # propagate through b = a * 3 style re-binding
        for stmt in body_nodes:
            for n in _walk_scope(stmt):
                pairs = []
                if isinstance(n, ast.Assign):
                    pairs = [(t, n.value) for t in n.targets]
                elif isinstance(n, (ast.AnnAssign, ast.AugAssign)) and n.value is not None:
                    pairs = [(n.target, n.value)]
                elif isinstance(n, ast.For):
                    pairs = [(n.target, n.iter)]
                for tgt, val in pairs:
                    if (_has_nontrivial_float(val) or _names_in(val) & set(tainted)) and _pure_number_holder(val, frozenset(tainted)):
                        for x in ast.walk(tgt):
                            if isinstance(x, ast.Name):
                                tainted.setdefault(x.id, n.lineno)
                    elif isinstance(val, ast.Name) and val.id in tainted and isinstance(tgt, ast.Name):
                        tainted.setdefault(tgt.id, n.lineno)
    return tainted


def _scan_name_flow(tree, rel):
    """r6 V2-G3 (i)-(iii).  Numbers *held* by dict/tuple/list literals, local variables or module-level named constants
    (an assignment whose right side is built only from numeric literals, at least one a float other than 0, 1, 2, or from
    such names) must not reach a comparison operand, an algorithm keyword value, options= or a ** expansion.  A value
    computed from the run (a call result, data) is not a held number.  Also (i): float literals other than 0, 1, 2 in
    algorithm keyword arguments and ** expansions."""
    bad = []
    module_taint = _scope_taint(tree.body, {})
    scopes = [(module_taint, [s for s in tree.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))])]
    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for f in funcs:
        scopes.append((_scope_taint(f.body, module_taint), f.body))

    def operand_names(node):
        if isinstance(node, ast.Name):
            yield node.id
        elif isinstance(node, ast.UnaryOp):
            yield from operand_names(node.operand)
        elif isinstance(node, ast.BinOp):
            yield from operand_names(node.left)
            if not isinstance(node.op, ast.Div):                          # a held number in a denominator only scales (relative error)
                yield from operand_names(node.right)
        elif isinstance(node, (ast.Subscript, ast.Attribute)):
            yield from operand_names(node.value)

    seen = set()

    def report(lineno, msg):
        if (lineno, msg) not in seen:
            seen.add((lineno, msg))
            bad.append(f"{rel}:{lineno} {msg}")

    for tainted, roots in scopes:
        for root in roots:
            for n in _walk_scope(root):
                if isinstance(n, ast.Compare):
                    for op in [n.left] + list(n.comparators):
                        for nm in operand_names(op):
                            if nm in tainted and _is_tolerance_comparison(n, op):
                                report(n.lineno, f"comparison operand uses {nm!r} (numeric literal held at line {tainted[nm]}; use tolerances.<NAME>)")
                if isinstance(n, ast.Call):
                    for kw in n.keywords:
                        if kw.arg is None:                                   # ** expansion
                            if isinstance(kw.value, ast.Dict) or _names_in(kw.value) & set(tainted) or _has_nontrivial_float(kw.value):
                                report(n.lineno, f"** expansion of {ast.unparse(kw.value)[:40]} (dict/local/module-level numeric parameters)")
                        elif kw.arg in _ALGO_KW:
                            if _has_nontrivial_float(kw.value):
                                report(n.lineno, f"{kw.arg}= holds a float literal ({ast.unparse(kw.value)[:40]})")
                            for nm in _names_in(kw.value) & set(tainted):
                                report(n.lineno, f"{kw.arg}= uses {nm!r} (numeric literal held at line {tainted[nm]})")
    return bad


def _scan_source(src, rel="<mem>"):
    """V2-G3 scan of a source string (used by the self-check below and by the file scan)."""
    tree = ast.parse(src)
    return _scan_tolerance_use(None, tree=tree, label=rel)


def _scan_tolerance_use(path, tree=None, label=None):
    tree = _tree(str(path)) if tree is None else tree
    bad = []
    parents = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            parents[c] = n
    rel = _rel(path) if label is None else label
    bad += _scan_name_flow(tree, rel)
    # local names assigned from an expression containing a restricted tolerance
    tainted = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and any(_tolerance_attr(x)[0] and _tolerance_attr(x)[2] for x in ast.walk(n.value)):
            tainted |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[-1] == "tolerances":
            bad.append(f"{rel}:{n.lineno} 'from ... tolerances import' (use tolerances.<NAME>)")

    def operand_literals(node):
        """float literals reachable through BinOp / UnaryOp from a comparison operand"""
        if isinstance(node, ast.Constant):
            yield node
        elif isinstance(node, ast.UnaryOp):
            yield from operand_literals(node.operand)
        elif isinstance(node, ast.BinOp):
            yield from operand_literals(node.left)
            yield from operand_literals(node.right)

    for n in ast.walk(tree):
        if isinstance(n, ast.Compare):
            for op in [n.left] + list(n.comparators):
                for c in operand_literals(op):
                    if isinstance(c.value, float) and c.value not in _FLOAT_OK:
                        bad.append(f"{rel}:{n.lineno} float literal {c.value!r} in comparison")
                if isinstance(op, ast.Name) and op.id in tainted:
                    bad.append(f"{rel}:{n.lineno} comparison against local tolerance variable {op.id}")
        if isinstance(n, ast.Call):
            for kw in n.keywords:
                if kw.arg in _TOL_KW:
                    v = kw.value
                    if _allowed_tol_expr(v) or _literal_zero(v):
                        continue
                    bad.append(f"{rel}:{n.lineno} {kw.arg}= must be tolerances.<NAME>[*int] or 0, got {ast.unparse(v)[:50]}")
            if _name_chain(n.func).split(".")[-1] == "approx" and len(n.args) > 1:
                bad.append(f"{rel}:{n.lineno} positional tolerance argument to approx")
        ok, name, restricted = _tolerance_attr(n)
        if ok:
            if name is None:
                bad.append(f"{rel}:{n.lineno} unknown tolerance name tolerances.{n.attr}")
                continue
            if not restricted:
                continue                      # design constants (class None) may be used in any expression
            node, par = n, parents.get(n)
            if isinstance(par, ast.BinOp) and isinstance(par.op, ast.Mult) and _allowed_tol_expr(par):
                node, par = par, parents.get(par)
            okctx = (isinstance(par, ast.Compare)
                     or (isinstance(par, ast.keyword) and par.arg in _TOL_KW)
                     or isinstance(par, (ast.FormattedValue, ast.JoinedStr))
                     or (isinstance(par, ast.Call) and _name_chain(par.func) == "print"))
            if not okctx:
                bad.append(f"{rel}:{n.lineno} tolerances.{n.attr} used outside a comparison / rel= / abs= / atol= / rtol= "
                           f"(or scaled by something other than a positive integer literal)")
    return bad


_G3_BYPASS_SAMPLES = {
    "dict literal passed with **": "ODE_OPTS = {'rtol': 1e-11, 'atol': 1e-12}\nsolve_ivp(f, (0, 1), [0], method='DOP853', **ODE_OPTS)\n",
    "module-level constant in a comparison": "LOCK_RESIDUAL = 1e-8\ndef test_x(a, b):\n    assert abs(a - b) <= LOCK_RESIDUAL\n",
    "module-level constant vs an accumulated deviation": "LOCK_RESIDUAL = 1e-8\ndef test_x2(rows):\n    slow_dev = max(rows)\n    assert slow_dev <= LOCK_RESIDUAL\n",
    "local variable in a comparison": "def test_y(x):\n    tol = 1e-6\n    assert np.ptp(x) < tol\n",
    "tuple literal element in a keyword": "OPTS = (1e-11, 1e-12)\nsolve_ivp(f, (0, 1), [0], rtol=OPTS[0], atol=OPTS[1])\n",
    "float literal in options=": "root(f, x0, method='hybr', options={'xtol': 1e-13})\n",
    "float literal in xtol=": "brentq(f, 0.0, 1.0, xtol=1e-12)\n",
    "dict literal inline with **": "solve_ivp(f, (0, 1), [0], **{'rtol': 1e-11})\n",
    "local re-binding of a held number": "def test_z(a, b):\n    base = 1e-8\n    tol = base * 3\n    assert abs(a - b) < tol\n",
}
_G3_CLEAN_SAMPLE = ("from ruler_v3.tests import tolerances\n"
                    "def test_ok(a, b, f):\n"
                    "    sol = solve_ivp(f, (0, 1), [0], method='DOP853', rtol=tolerances.THR_ODE_RTOL, atol=tolerances.THR_ODE_ATOL)\n"
                    "    assert abs(a - b) <= tolerances.THR_LOCK_RESID\n"
                    "    V = 5.0\n    x = run(V)\n    assert x > 0\n")


def test_V2_G3_no_unregistered_tolerance_in_tests():
    """AST: tolerance ends of comparisons / approx(rel=, abs=) / atol / rtol come only from tolerances.<NAME>[*int] or 0; r6: the
    name-flow scan also forbids dict / tuple / list literals, local variables and module-level named constants that hold a number
    and reach a comparison, an algorithm keyword, options= or a ** expansion (self-checked on temporary sources below)."""
    # the scanner must catch every known bypass form (V2-G3 r6) and must not flag the registered form
    for what, src in _G3_BYPASS_SAMPLES.items():
        assert _scan_source(src, "<sample>"), f"V2-G3 scan misses the bypass: {what}"
    assert _scan_source(_G3_CLEAN_SAMPLE, "<clean>") == []
    bad = []
    files = [f for f in _py_files() if (f.name.startswith("test_") or f.name == "conftest.py") and "frozen_v1" not in f.parts
             and "mutants" not in f.parts]
    assert files, "no test files"
    for f in files:
        bad += _scan_tolerance_use(f)
    helper = TESTS / "phys_common.py"                                  # shared helper with the V2-T3 numeric procedure
    bad += _scan_name_flow(_tree(str(helper)), _rel(helper))
    assert not bad, "; ".join(bad)


def test_V2_G3_test_names_match_id_list():
    """every §T.9.2 ID has >= 1 test function with its prefix and every test function has a listed ID (no orphans)."""
    ids, _, _ = sdd_tables.parse_t92_ids()
    seen, orphans = set(), []
    for f in _py_files():
        if not f.name.startswith("test_") or "frozen_v1" in f.parts or "mutants" in f.parts:
            continue
        for fn in _test_functions(_tree(str(f))):
            i = _id_of(fn.name)
            if i is None or i not in ids:
                orphans.append(f"{_rel(f)}:{fn.lineno} {fn.name}")
            else:
                seen.add(i)
    assert not orphans, "orphan test functions: " + "; ".join(orphans)
    missing = [i for i in ids if i not in seen]
    assert not missing, f"{len(missing)} IDs without a test function (not yet written?): {missing}"


# --------------------------------------------------------------------------- V2-G4
def _impl_overrides_for(oracle_params):
    from ruler_v3 import params as prm
    return {k: oracle_params[k] for k in prm.PARAM_NAMES if k in oracle_params}


def _power_speed_root(P):
    """largest root of F_eng(v, N) - F_drag - F_roll over (v_low, 1.5 v_lim); fuel cut ignored (T.1.12 item 3)."""
    g_top = P["gears"][-1]
    ratio = g_top * P["i_f"] / P["R_w"]
    v_low, v_lim = P["omega_idle"] / ratio, P["omega_max"] / ratio

    def f(v):
        return oracle.engine_force(v, len(P["gears"]), P, ignore_fuelcut=True)[0] - 0.5 * P["rho"] * P["CdA"] * v * v - P["F_roll"]
    vs = np.linspace(v_low, 1.5 * v_lim, 6000)
    fs = np.array([f(v) for v in vs])
    idx = [i for i in range(len(vs) - 1) if fs[i] > 0 >= fs[i + 1]]
    assert idx, "no power/force-balance root found"
    i = idx[-1]
    return brentq(f, vs[i], vs[i + 1]), v_lim


def _check_scalar_preconditions(Pd, cfg):
    """T.1.12 items that need only parameter values.  Pd: plain dict (oracle or implementation loader)."""
    lat_on = Pd["lat_transfer"] in (True, "on")
    gears = list(Pd["gears"])
    if cfg == "d0":
        assert len(gears) == 1 and Pd["gear0"] == 1
        assert Pd["engine_model"] == "const_power"
        assert not lat_on
        assert Pd["t_f"] == 0 and Pd["t_r"] == 0
        assert Pd["F_pre"] == 0 and Pd["k_pwr"] == 0
        return
    h_ra = (Pd["lr"] * Pd["h_rf"] + Pd["lf"] * Pd["h_rr"]) / (Pd["lf"] + Pd["lr"])
    h_phi = Pd["h"] - h_ra
    assert Pd["engine_model"] == "torque_curve"
    assert lat_on
    # item 1
    assert Pd["k_mu"] < 0
    assert Pd["t_f"] != Pd["t_r"] and Pd["t_f"] > 0 and Pd["t_r"] > 0
    assert RHO_LO < Pd["roll_dist_f"] < RHO_HI
    assert h_phi > 0
    assert Pd["h_rf"] >= 0 and Pd["h_rr"] >= 0 and Pd["h_rf"] != Pd["h_rr"]
    # item 2
    assert len(gears) >= 5
    assert all(a > b for a, b in zip(gears, gears[1:])) and gears[-1] > 0
    ms = Pd["t_shift"] * 1000.0
    assert ms == pytest.approx(round(ms), rel=tolerances.TOL_ALG) and round(ms) >= 40
    tc = Pd["torque_curve"]
    assert Pd["omega_idle"] < Pd["omega_max"] <= tc[-1][0] and tc[0][0] <= Pd["omega_idle"]
    assert all(b[0] > a[0] for a, b in zip(tc, tc[1:]))
    if cfg == "default":
        assert Pd["F_pre"] > 0 and Pd["k_pwr"] > 0
    else:
        assert Pd["F_pre"] == 0 and Pd["k_pwr"] == 0
    assert Pd["v_eps"] > 0
    assert Pd["Fb_max"] >= Pd["mu0_f"] * Pd["m"] * Pd["g"]
    # item 3 and 6: power-limited top speed >= 200 km/h * 1.05 and below the fuel-cut speed
    v_root, v_lim = _power_speed_root(Pd)
    assert V_200_KMH_X105 <= v_root < v_lim
    # item 7 (r5): V2-T3 fixed gear = top gear needs omega_e(1.1 v0; N) <= UP_FRAC omega_max for the three radii
    for radius in T3_RADII:
        v0 = 40.0 * math.sqrt(radius / 100.0)
        omega_top = max(Pd["omega_idle"], gears[-1] * Pd["i_f"] * 1.1 * v0 / Pd["R_w"])
        assert omega_top <= tolerances.THR_UPFRAC * Pd["omega_max"]
    # item 4: UP_FRAC bound
    d_omega = (Pd["Fd_max"] / Pd["m"]) * DT_CTRL * gears[0] * Pd["i_f"] / Pd["R_w"]
    assert d_omega < (1 - tolerances.THR_UPFRAC) * Pd["omega_max"]


def _check_load_preconditions(Po):
    """T.1.12 item 5 on the oracle's parameter dict: axle loads > 0 and a lifted-wheel a_y exists."""
    lifted = 0
    for vx in (0.0, VX_RANGE_END):
        for a_x in (AX_RANGE[0], 0.0, AX_RANGE[1]):
            for a_y in (-A_Y_3G, 0.0, A_Y_3G):
                aux = (a_x, a_y, 1, 1, 0)
                ws = oracle.ref_wheel_state([0.0, 0.0, 0.0, vx, 0.0, 0.0], (0.0, 0.0), aux, Po)
                assert ws["Fz_f_axle"] > 0 and ws["Fz_r_axle"] > 0
                if abs(ws["dF_f"]) > ws["Fz_f_axle"] / 2 or abs(ws["dF_r"]) > ws["Fz_r_axle"] / 2:
                    lifted += 1
    assert lifted >= 1, "no a_y in +-3 g lifts an inner wheel (V2-P1 needs both regions)"


@pytest.mark.parametrize("cfg", ["default", "open_diff", "d0"])
def test_V2_G4_parameter_preconditions(cfg):
    """T.1.12 preconditions (items 1-7), asserted separately for the default, open-differential and D0 configurations,
    on both the oracle's own loader and the implementation's `params.load_params`."""
    from ruler_v3 import params as prm
    Po = {"default": oracle.load_params, "open_diff": oracle.t3_params, "d0": oracle.d0_params}[cfg]()
    ov = {"default": None, "open_diff": dict(oracle.T3_OVERRIDES), "d0": _impl_overrides_for(Po)}[cfg]
    Pi = prm.load_params(ov)
    _check_scalar_preconditions(Po, cfg)
    _check_scalar_preconditions(Pi, cfg)
    for k, v in Po.items():                       # the two independent loaders agree
        if k in Pi and isinstance(v, (int, float)) and not isinstance(v, bool):
            assert Pi[k] == pytest.approx(v, rel=tolerances.TOL_ALG), k
    if cfg != "d0":
        _check_load_preconditions(Po)


# --------------------------------------------------------------------------- V2-G5
def _all_test_function_ids():
    ids = set()
    for f in _py_files():
        if f.name.startswith("test_") and "frozen_v1" not in f.parts and "mutants" not in f.parts:
            for fn in _test_functions(_tree(str(f))):
                i = _id_of(fn.name)
                if i:
                    ids.add(i)
    return ids


def test_V2_G5_mutant_list_static():
    """mutants.json has MU01..MUn as in §T.8.1 (n = 92 for v2, 92 + the v2.1 additions), killers as listed, killer IDs exist as test functions, patches exist."""
    mdir = TESTS / "mutants"
    data = json.loads((mdir / "mutants.json").read_text(encoding="utf-8"))
    sdd = sdd_tables.parse_t81()
    got = {m["id"]: m for m in data["mutants"]}
    assert [m["id"] for m in sdd] == [f"MU{i:02d}" for i in range(1, len(sdd) + 1)]
    assert len(sdd) == 135                     # v2.1 (s.T.20, pending approval): exactly MU01..MU135; MU01..MU92 are the unchanged v2 list
    assert set(got) == {m["id"] for m in sdd}, "mutants.json ids differ from §T.8.1"
    have = _all_test_function_ids()
    ids, _, _ = sdd_tables.parse_t92_ids()
    missing_fn, missing_patch, weakened = [], [], []
    for m in sdd:
        row = got[m["id"]]
        assert row["killers"], m["id"]
        if sorted(row["killers"]) != sorted("V2-" + k for k in m["killers"]):
            weakened.append(m["id"])
        for k in row["killers"]:
            body = re.match(r"^V2-([A-Z]\d+[a-z]?)", k).group(1)
            assert body in ids, f"{m['id']}: killer {k} is not a T.9.2 ID"
            if body not in have:
                missing_fn.append(f"{m['id']}:{k}")
        if not (mdir / row["patch"]).is_file():
            missing_patch.append(row["patch"])
    assert not weakened, "killer lists differ from §T.8.1: " + ", ".join(weakened)
    assert not missing_fn, f"{len(missing_fn)} killer tests have no test function yet: {missing_fn[:12]} ..."
    assert not missing_patch, f"{len(missing_patch)} patch files missing: {missing_patch[:6]} ..."


# --------------------------------------------------------------------------- V2-G6
_G6_PROBE = '''
import pytest


def test_with_assert():
    assert 1 + 1 == 2


def test_without_assert():
    x = 1 + 1
    del x


def test_loop_ended_early(loops):
    loops(10)
    for i in range(3):
        assert i >= 0


def test_loop_complete(loops):
    loops(4)
    for i in range(4):
        assert i >= 0


@pytest.mark.parametrize("n", [1, 0])
def test_cells(n):
    if n:
        assert n == 1
'''


def test_V2_G6_assertion_counter_mechanism(tmp_path, request):
    """the conftest counter fails tests that executed no passing assert (per parametrized cell) or ended a loop early."""
    assert request.config.getini("enable_assertion_pass_hook") is True
    (tmp_path / "conftest.py").write_text((TESTS / "conftest.py").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "pytest.ini").write_text((TESTS / "pytest.ini").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "test_probe.py").write_text(_G6_PROBE, encoding="utf-8")
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    r = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", str(tmp_path), "-q", "-rA", "--rootdir", str(tmp_path)],
                       cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=300)
    status = {}
    for line in r.stdout.splitlines():
        m = re.match(r"^(PASSED|FAILED)\s+\S*test_probe\.py::(\S+)", line)
        if m:
            status[m.group(2)] = m.group(1)
    assert status == {
        "test_with_assert": "PASSED",
        "test_without_assert": "FAILED",
        "test_loop_ended_early": "FAILED",
        "test_loop_complete": "PASSED",
        "test_cells[1]": "PASSED",
        "test_cells[0]": "FAILED",
    }, r.stdout[-1500:]
    assert "V2-G6" in r.stdout
