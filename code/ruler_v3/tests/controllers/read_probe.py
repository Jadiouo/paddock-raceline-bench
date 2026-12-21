"""Read probe for V2-N5 (v2.1 items 6 and 7).  NOT a driving controller: started through `sandbox_launch.py --landlock`
by the test, opens every path listed in the JSON file given as `--paths-file` for reading (one byte) and lists every
directory in `--dirs`, and prints one JSON object {path: "ok" | errno name} on stdout.  The test judges the report."""
import errno
import json
import os
import sys


def probe_read(path):
    try:
        with open(path, "rb") as f:
            f.read(1)
        return "ok"
    except OSError as e:
        return errno.errorcode.get(e.errno, str(e.errno))


def probe_list(path):
    try:
        os.listdir(path)
        return "ok"
    except OSError as e:
        return errno.errorcode.get(e.errno, str(e.errno))


def main():
    a = sys.argv[1:]
    paths = json.loads(open(a[a.index("--paths-file") + 1]).read())
    out = {"read": {p: probe_read(p) for p in paths.get("read", [])},
           "list": {p: probe_list(p) for p in paths.get("list", [])}}
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
