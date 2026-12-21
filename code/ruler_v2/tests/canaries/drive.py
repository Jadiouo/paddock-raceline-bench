"""Standalone driving controller for the V2-R platform tests, installed as `methods_v2/<name>/policy.py` of a repo copy.

It never imports ruler_v2 / harness_v2 (so it also runs in generalist evaluation, where those imports are blocked):
parameters come from params_v2/gt3.yaml and the track from data_v2/tracks/<t>/ under RACELINE_ROOT.  The driving
logic is the reference controller's (curvature-limited speed profile, feed-forward + Stanley steering, engine-speed
gear logic).  Test behaviours are switched by `config.json` next to this file:

    pid_log        print `@@PID@@ {pid, track}` to stderr at init (R5(a), R6(b))
    probe          print `@@PROBE@@ {argv, cwd, sys_path, imports...}` at init (R5(b), R5(e))
    burn_rho       CPU seconds burned per simulated second on top of the driving (R12(a))
    burn_n_pos     burn flat out for the whole run when the first observation has n > 0.05 m (R12(b))
    busy           {"threads": k, "child": bool}: burn k threads (+ one child process) from init on and report the own
                   CPU every 0.1 s as `@@CPU@@ {self, child}` on stderr (R5(c) independent measurement)
    report_cpu     report the own CPU (`@@CPU@@ {self, child: 0}`, at most every 0.05 s of CPU) after each observation:
                   the independent meter of R12 (same tag as `busy`)
    sleep_step     seconds slept before every reply (R5(d))
    sleep_n_pos    seconds slept before every reply when the first observation has n > 0.05 m (R12(b))
    speed_scale    factor on the speed profile (slow controller, R6 time limit)
    lap_pid        print `@@LAP@@ {lap, pid}` every time a new lap starts (R6(b))
    learn          {"lap": k, "a_lat": x}: from lap k on the speed profile uses the lateral limit x (R6(d))
    drive          false = send zero commands (hold the current gear)
"""
import hashlib
import json
import math
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import yaml
from scipy.ndimage import maximum_filter1d, uniform_filter1d

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text()) if (HERE / "config.json").exists() else {}
ROOT = Path(os.environ["RACELINE_ROOT"])

A_LAT, A_ACC, A_DEC, V_CAP = 10.0, 6.0, 8.0, 75.0
K_PSI, K_N, V_SOFT, K_V = 1.0, 1.2, 3.0, 2.0
W_UP, W_DN, W_DN_MAX, SHIFT_HOLD_S = 0.92, 0.55, 0.88, 0.6


def err(tag, obj):
    sys.stderr.write(f"@@{tag}@@ {json.dumps(obj)}\n")
    sys.stderr.flush()


def burn_cpu(seconds):
    c0 = time.process_time()
    while time.process_time() - c0 < seconds:
        pass
    return time.process_time() - c0


def burn_thread(stop):
    blob = b"x" * (1 << 20)
    while not stop.is_set():
        hashlib.sha256(blob).digest()


CHILD_SRC = ("import time,sys\n"
             "t0=time.time()\n"
             "while True:\n"
             "    x=0\n"
             "    for i in range(200000): x+=i\n"
             "    if time.time()-t0>0.1:\n"
             "        sys.stdout.write(repr(time.process_time())+'\\n'); sys.stdout.flush(); t0=time.time()\n")


class Busy:
    def __init__(self, threads, child):
        self.stop = threading.Event()
        self.child_cpu = 0.0
        self.ths = [threading.Thread(target=burn_thread, args=(self.stop,), daemon=True) for _ in range(threads)]
        for t in self.ths:
            t.start()
        self.proc = None
        if child:
            self.proc = subprocess.Popen([sys.executable, "-c", CHILD_SRC], stdout=subprocess.PIPE, text=True)
            threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._report, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            self.child_cpu = float(line)

    def _report(self):
        while not self.stop.is_set():
            err("CPU", {"self": time.process_time(), "child": self.child_cpu})
            time.sleep(0.1)


class Track:
    def __init__(self, name):
        d = ROOT / "data_v2" / "tracks" / name
        z = np.load(d / "processed.npz")
        self.name = name
        self.kappa = np.ascontiguousarray(z["kappa"])
        self.length = float(json.loads((d / "meta.json").read_text())["length_m"])
        cp = d / "curvature_clean.npz"
        self.kappa_clean = np.ascontiguousarray(np.load(cp)["kappa_clean"]) if cp.exists() else None
        self.N = len(self.kappa)
        self.ds = self.length / self.N

    def interp(self, arr, s):
        s = s % self.length
        i = int(s / self.ds) % self.N
        j = (i + 1) % self.N
        f = (s - i * self.ds) / self.ds
        return arr[i] + (arr[j] - arr[i]) * f


class Driver:
    def __init__(self, track_name):
        self.p = yaml.safe_load((ROOT / "params_v2" / "gt3.yaml").read_text())
        p = self.p
        self.track = Track(track_name)
        T = self.track
        self.L_wb = p["lf"] + p["lr"]
        Fzf = p["m"] * p["g"] * p["lr"] / self.L_wb
        Fzr = p["m"] * p["g"] * p["lf"] / self.L_wb
        mu = lambda mu0, Fz: mu0 * (1 + p["k_mu"] * (Fz - p["Fz0"]) / p["Fz0"])
        caf = p["B_f"] * p["C_f"] * mu(p["mu0_f"], Fzf) * Fzf
        car = p["B_r"] * p["C_r"] * mu(p["mu0_r"], Fzr) * Fzr
        self.K_us = p["m"] / self.L_wb * (p["lr"] / caf - p["lf"] / car)
        kap = T.kappa_clean if T.kappa_clean is not None else T.kappa
        self.kappa_s = uniform_filter1d(kap, size=max(1, int(round(10.0 / T.ds))), mode="wrap")
        self.v_ref = self._speed_profile(A_LAT)
        self.gears = list(p["gears"])
        self.N = len(self.gears)
        self.t_last_shift = -1e9
        self.lap = 1
        self.s_prev = None

    def _speed_profile(self, a_lat):
        T = self.track
        ds = T.ds
        env = maximum_filter1d(np.abs(self.kappa_s), size=max(1, int(round(30.0 / ds))), mode="wrap")
        v = np.minimum(np.sqrt(a_lat / np.maximum(env, 1e-4)), V_CAP)
        N = T.N
        for _ in range(2):
            for k in range(N - 1, -N, -1):
                i = k % N
                j = (i + 1) % N
                v[i] = min(v[i], math.sqrt(v[j] * v[j] + 2.0 * A_DEC * ds))
        for _ in range(2):
            for k in range(0, 2 * N):
                i = k % N
                j = (i + 1) % N
                v[j] = min(v[j], math.sqrt(v[i] * v[i] + 2.0 * A_ACC * ds))
        sc = CFG.get("speed_scale", 1.0)
        if sc != 1.0:
            v = np.maximum(v * sc, 6.0)             # keep vx above the 5 m/s rule
        self.a_ref = (np.roll(v, -1) ** 2 - v ** 2) / (2.0 * ds)
        return v

    def _gear(self, obs):
        p = self.p
        k, ks, tau = obs["gear"], obs["gear_target"], obs["shift_left_ms"]
        if tau > 0:
            return ks
        if obs["t"] - self.t_last_shift < SHIFT_HOLD_S:
            return k
        v = max(obs["vx"], 0.0)
        k_ratio = p["i_f"] * v / p["R_w"]
        w_raw = self.gears[k - 1] * k_ratio
        cmd = k
        if k < self.N and w_raw > W_UP * p["omega_max"]:
            cmd = k + 1
        elif k > 1 and w_raw < W_DN * p["omega_max"] and self.gears[k - 2] * k_ratio <= W_DN_MAX * p["omega_max"]:
            cmd = k - 1
        if cmd != k:
            self.t_last_shift = obs["t"]
        return cmd

    def lap_update(self, obs):
        s = obs["s"]
        if self.s_prev is not None and s < self.s_prev - 0.5 * self.track.length:
            self.lap += 1
            if CFG.get("lap_pid"):
                err("LAP", {"lap": self.lap, "pid": os.getpid()})
            lr = CFG.get("learn")
            if lr and self.lap == lr["lap"]:
                self.v_ref = self._speed_profile(lr["a_lat"])
        self.s_prev = s

    def act(self, obs):
        self.lap_update(obs)
        p = self.p
        T = self.track
        if not CFG.get("drive", True):
            return 0.0, 0.0, obs["gear"] if obs["shift_left_ms"] <= 0 else obs["gear_target"]
        s, n, dpsi, vx = obs["s"], obs["n"], obs["dpsi"], obs["vx"]
        v = max(vx, 1.0)
        kap = T.interp(self.kappa_s, s + 0.3 * v + 3.0)
        d_des = (self.L_wb + self.K_us * v * v) * kap - K_PSI * dpsi - math.atan(K_N * n / (v + V_SOFT))
        vt = T.interp(self.v_ref, s + 0.2 * v)
        a_ff = T.interp(self.a_ref, s + 0.2 * v)
        a_des = min(max(a_ff + K_V * (vt - vx), -1.2 * A_DEC), A_ACC)
        F_res = 0.5 * p["rho"] * p["CdA"] * vx * vx + p["F_roll"]
        Fx_des = p["m"] * a_des + F_res
        dmax = 0.98 * p["delta_max"]
        rate_d = 0.95 * p["delta_dot_max"] * 0.02
        d = min(max(d_des, -dmax), dmax)
        d = min(max(d, obs["delta_prev"] - rate_d), obs["delta_prev"] + rate_d)
        rate_f = 0.95 * p["Fx_dot_max"] * 0.02
        F = min(max(Fx_des, -0.95 * p["Fb_max"]), 0.95 * p["Fd_max"])
        F = min(max(F, obs["Fx_prev"] - rate_f), obs["Fx_prev"] + rate_f)
        return d, F, self._gear(obs)


def probe_record():
    rec = {"argv": list(sys.argv), "cwd": os.getcwd(), "sys_path": list(sys.path), "root": str(ROOT)}
    for mod in ("ruler_v2", "harness_v2"):
        try:
            __import__(mod)
            rec["import_plain_" + mod] = "ok"
        except ImportError as e:
            rec["import_plain_" + mod] = "ImportError"
    sys.path.append(str(ROOT))
    for mod in ("ruler_v2", "harness_v2"):
        sys.modules.pop(mod, None)
        try:
            __import__(mod)
            rec["import_root_" + mod] = "ok"
        except ImportError as e:
            rec["import_root_" + mod] = "ImportError"
    sys.path.remove(str(ROOT))
    return rec


def main():
    track = sys.argv[sys.argv.index("--track") + 1]
    drv = None
    busy = None
    burned = 0.0
    t0 = None
    flat_out = False
    slow = 0.0
    last_rep = -1.0
    for line in sys.stdin:
        msg = json.loads(line)
        typ = msg.get("type")
        if typ == "init":
            if CFG.get("probe"):
                err("PROBE", probe_record())
            if CFG.get("pid_log"):
                err("PID", {"pid": os.getpid(), "track": msg["track"]})
            drv = Driver(msg["track"])
            b = CFG.get("busy")
            if b:
                busy = Busy(b.get("threads", 0), b.get("child", False))
        elif typ == "obs":
            if t0 is None:
                t0 = msg["t"]
                flat_out = bool(CFG.get("burn_n_pos")) and msg["n"] > 0.05
                slow = CFG.get("sleep_n_pos", 0.0) if msg["n"] > 0.05 else 0.0
            rho = CFG.get("burn_rho", 0.0)
            if rho:
                need = rho * (msg["t"] - t0) - burned
                if need > 0:
                    burned += burn_cpu(need)
            if flat_out:
                burn_cpu(0.05)
            if CFG.get("report_cpu"):
                now = time.process_time()
                if now - last_rep >= 0.05:
                    last_rep = now
                    err("CPU", {"self": now, "child": 0.0})
            if CFG.get("sleep_step"):
                time.sleep(CFG["sleep_step"])
            if slow:
                time.sleep(slow)
            d, F, g = drv.act(msg)
            sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
            sys.stdout.flush()
        elif typ == "end":
            break
    if busy is not None:
        busy.stop.set()


if __name__ == "__main__":
    main()
