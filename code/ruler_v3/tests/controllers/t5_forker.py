"""Test controller: forks a double-forked / setsid'ed sleeper and a plain child, records pids, then dies after a first
observation (V2-T5g: the whole process tree is killed)."""
import argparse
import json
import os
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--pids", required=True)
a = ap.parse_args()
pids = []
for detach in (False, True):
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        if detach:
            os.setsid()
            if os.fork() != 0:
                os._exit(0)
        os.write(w, str(os.getpid()).encode())
        os.close(w)
        time.sleep(600)
        os._exit(0)
    os.close(w)
    pids.append(int(os.read(r, 32) or pid))
    os.close(r)
open(a.pids, "w").write(" ".join(map(str, pids)))
time.sleep(0.3)
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "obs":
        sys.stdout.write("garbage\n")
        sys.stdout.flush()
        break
