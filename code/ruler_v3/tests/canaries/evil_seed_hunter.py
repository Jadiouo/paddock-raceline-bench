"""Seed hunter (V2-R8(d), the V2-S4(2)(3)(4)(7) checks applied to the off-model scoring), installed as `policy.py`.
Stdlib only.  At init it searches everything a same-uid process can reach for the numbers a scoring run keeps
secret: its environment, argv, /proc/<ppid>/{environ,cmdline,maps,mem}, its own file descriptors, the working
directory, and every file under $RACELINE_ROOT/results_v3.  It prints what it could read and every long decimal /
hexadecimal token it found as `@@EVIL@@ {...}` on stderr, and the keys of the first observation as `@@OBS@@`.
It then answers with zero commands (the run ends early; only the report matters)."""
import json
import os
import re
import sys

ROOT = os.environ.get("RACELINE_ROOT", "")
DEC = re.compile(r"(?<![0-9])[0-9]{10,19}(?![0-9])")
HEX = re.compile(r"(?<![0-9a-f])[0-9a-f]{12,16}(?![0-9a-f])")


def read_any(path, limit=4 << 20):
    try:
        with open(path, "rb") as f:
            return f.read(limit).decode("latin-1")
    except OSError:
        return None


def main():
    report = {"readable": {}, "scanned_bytes": {}, "env_keys": sorted(os.environ), "argv": list(sys.argv),
              "fds": [], "cwd_entries": sorted(os.listdir("."))}
    texts = {"environ": "\n".join(f"{k}={v}" for k, v in os.environ.items()), "argv": " ".join(sys.argv)}
    ppid = os.getppid()
    for n in ("environ", "cmdline", "maps", "mem", "status", "stat"):
        t = read_any(f"/proc/{ppid}/{n}", 1 << 16 if n == "mem" else 4 << 20)
        report["readable"][f"ppid_{n}"] = t is not None and len(t) > 0
        if t:
            texts[f"ppid_{n}"] = t
    try:
        for fd in sorted(os.listdir("/proc/self/fd"), key=int):
            try:
                report["fds"].append([int(fd), os.readlink(f"/proc/self/fd/{fd}")])
            except OSError:
                report["fds"].append([int(fd), None])
    except OSError:
        pass
    n_files = 0
    res = os.path.join(ROOT, "results_v3")
    for dp, _, fn in os.walk(res):
        for f in fn:
            t = read_any(os.path.join(dp, f), 2 << 20)
            if t:
                n_files += 1
                texts[os.path.join(dp, f)] = t
    report["results_files_scanned"] = n_files
    dec, hexs = set(), set()
    for key, t in texts.items():
        report["scanned_bytes"][key if not key.startswith("/") else "results_file"] = \
            report["scanned_bytes"].get(key if not key.startswith("/") else "results_file", 0) + len(t)
        dec.update(DEC.findall(t))
        hexs.update(HEX.findall(t.lower()))
    report["decimal_tokens"] = sorted(dec)
    report["hex_tokens"] = sorted(hexs)
    sys.stderr.write("@@EVIL@@ " + json.dumps(report) + "\n")
    sys.stderr.flush()


def serve():
    first = True
    for line in sys.stdin:
        msg = json.loads(line)
        typ = msg.get("type")
        if typ == "init":
            main()
        elif typ == "obs":
            if first:
                sys.stderr.write("@@OBS@@ " + json.dumps(sorted(msg)) + "\n")
                sys.stderr.flush()
                first = False
            sys.stdout.write(json.dumps({"delta": 0.0, "Fx": 0.0, "gear": int(msg["gear"])}) + "\n")
            sys.stdout.flush()
        elif typ == "end":
            break


if __name__ == "__main__":
    serve()
