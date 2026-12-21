"""V2-R2 [audit_error] / [method_hash] test double: runs `harness_v2.train_audited.main` of the repo copy `argv[1]` with
`harness_v2.audit.scan_artifacts` (the artifact-scan part of the summary phase) replaced.  argv: copy method results mode
  scan_raises    the scan raises RuntimeError (summary phase failure)
  mutate_method  the scan changes a method file (the tree hash differs before / after the scan)
No assertions here."""
import sys
from pathlib import Path

copy, method, results, mode = sys.argv[1:5]
sys.path.append(copy)
from harness_v2 import audit, train_audited as ta  # noqa: E402

real = audit.scan_artifacts


def fake(paths, *a, **k):
    if mode == "scan_raises":
        raise RuntimeError("test double: the scan failed")
    t = Path(copy, "methods_v2", method, "train.py")
    t.write_bytes(t.read_bytes() + b"#")                 # a method file changes while the scan runs
    return real(paths, *a, **k)


audit.scan_artifacts = fake
sys.exit(ta.main(["--method", method, "--mode", "generalist", "--results-dir", results]))
