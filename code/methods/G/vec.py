"""Vector env over fork()ed worker processes, connected by os.pipe.

Why not multiprocessing.Pipe / Pool: those use socketpair(), and train_audited's seccomp filter denies socket() and
socketpair() (SDD_v2 s4.3.4 (8)); /dev/shm is not writable either.  fork() + os.pipe() are allowed.  A worker owns
several envs (to amortise the pipe round trip) and auto-resets finished ones.

CPU use is bounded by `n_workers` (the parent sleeps while the workers simulate).
"""
import os
import signal
import sys
from multiprocessing.connection import Connection

import numpy as np

from env import GenEnv


def _worker(conn, specs, cfg, seed0):
    envs = [GenEnv(t, seed=seed0 + i, cfg=cfg) for i, t in specs]
    obs = [e.reset() for e in envs]
    conn.send(("ready", np.stack(obs)))
    while True:
        msg = conn.recv()
        op = msg[0]
        if op == "step":
            acts = msg[1]
            out_obs, rew, term, trunc, last, infos = [], [], [], [], [], []
            for e, a in zip(envs, acts):
                o, r, te, tr, info = e.step(a)
                lo = o
                if te or tr:
                    info = dict(info)
                    info["episode"] = {"track": e.name, "steps": e.steps, "reason": info.get("reason"),
                                       "reject": info.get("input_reject", False)}
                    o = e.reset()
                out_obs.append(o), rew.append(r), term.append(te), trunc.append(tr), last.append(lo), infos.append(info)
            conn.send((np.stack(out_obs), np.array(rew), np.array(term), np.array(trunc), np.stack(last), infos))
        elif op == "close":
            conn.send(("bye",))
            return


class ProcVecEnv:
    def __init__(self, tracks, n_envs, n_workers, cfg, seed=0):
        """Env i runs on tracks[i % len(tracks)]; envs are dealt round-robin to the workers."""
        self.n = n_envs
        n_workers = max(1, min(n_workers, n_envs))
        self.assign = [[] for _ in range(n_workers)]
        for i in range(n_envs):
            self.assign[i % n_workers].append(i)
        self.track_of = [tracks[i % len(tracks)] for i in range(n_envs)]
        self.conns, self.pids = [], []
        for w, idx in enumerate(self.assign):
            p2c_r, p2c_w = os.pipe()
            c2p_r, c2p_w = os.pipe()
            pid = os.fork()
            if pid == 0:                                   # ---- child
                try:
                    signal.signal(signal.SIGINT, signal.SIG_IGN)
                    for cw, cr in self.conns:
                        cw.close(), cr.close()
                    os.close(p2c_w), os.close(c2p_r)
                    conn = Connection(c2p_w, readable=False, writable=True)
                    rconn = Connection(p2c_r, readable=True, writable=False)

                    class Duplex:                          # one object, two one-way pipes
                        send = staticmethod(conn.send)
                        recv = staticmethod(rconn.recv)
                    _worker(Duplex, [(i, self.track_of[i]) for i in idx], cfg, seed * 100003 + 7919 * (idx[0] + 1))
                    code = 0
                except BaseException:
                    import traceback
                    traceback.print_exc()
                    code = 1
                finally:
                    os._exit(code)
            os.close(p2c_r), os.close(c2p_w)               # ---- parent
            self.conns.append((Connection(p2c_w, readable=False, writable=True),
                               Connection(c2p_r, readable=True, writable=False)))
            self.pids.append(pid)
        parts = [self._recv(w) for w in range(n_workers)]
        obs = [None] * n_envs
        for w, (tag, o) in enumerate(parts):
            assert tag == "ready"
            for j, i in enumerate(self.assign[w]):
                obs[i] = o[j]
        self.obs = np.stack(obs)
        self.n_workers = n_workers

    def _recv(self, w):
        try:
            return self.conns[w][1].recv()
        except EOFError:
            raise RuntimeError(f"vec env worker {w} died")

    def step(self, actions):
        actions = np.asarray(actions, dtype=np.float64)
        for w, idx in enumerate(self.assign):
            self.conns[w][0].send(("step", actions[idx]))
        obs = np.zeros_like(self.obs)
        last = np.zeros_like(self.obs)
        rew = np.zeros(self.n)
        term = np.zeros(self.n, dtype=bool)
        trunc = np.zeros(self.n, dtype=bool)
        infos = [None] * self.n
        for w, idx in enumerate(self.assign):
            o, r, te, tr, lo, inf = self._recv(w)
            obs[idx], rew[idx], term[idx], trunc[idx], last[idx] = o, r, te, tr, lo
            for j, i in enumerate(idx):
                infos[i] = inf[j]
        self.obs = obs
        return obs, rew, term, trunc, last, infos

    def close(self):
        for w, (cw, cr) in enumerate(self.conns):
            try:
                cw.send(("close",))
                cr.recv()
            except Exception:
                pass
            cw.close(), cr.close()
        for pid in self.pids:
            try:
                os.waitpid(pid, 0)
            except ChildProcessError:
                pass
        self.conns, self.pids = [], []

    def __del__(self):
        if getattr(self, "pids", None):
            try:
                self.close()
            except Exception:
                pass
