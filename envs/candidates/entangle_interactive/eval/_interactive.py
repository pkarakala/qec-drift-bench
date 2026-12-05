"""Run an interactive solution, solve(data, lab), in a fresh isolated Python process.

Same isolation as _isolate.py (python -I, empty temp dir, stripped environment, the grader is
non-dumpable), plus a measurement channel: inside the child, `lab.measure(name, **params)` sends
one JSON request to the grader and blocks for the JSON reply. The grader answers it from the
hidden truth with the family's own `measure(truth, rng, name, params)` and charges its cost
against the instance's budget. The truth never leaves the grader process; the child sees only
the replies to the experiments it chose.

Protocol (one JSON object per line). The child's real stdout is reserved for the protocol;
anything the solution prints goes to stderr.
    child -> grader  {"measure": name, "params": {...}}   or   {"answer": {...}}
    grader -> child  {"ok": true, "result": {...}, "spent": s, "left": l}
                     {"ok": false, "error": "...", "spent": s, "left": l}
A request that would exceed the budget, names an unknown experiment or has bad parameters is
refused (ok false) and costs nothing. Noise comes from a generator seeded by the instance and the
request's position, so a run is reproducible given the solution's choices.

Data ablation (maintainers): with MISMATCH_ABLATE=1 the replies come from the previous
instance's truth, as _isolate.py does for data. Licence: Apache-2.0.
"""
import json
import os
import pickle
import select
import subprocess
import sys
import tempfile
import time

import numpy as np

from _isolate import _not_dumpable, _unplain

_CHILD = r"""
import importlib.util, json, os, pickle, sys
sol, tmp = sys.argv[1], sys.argv[2]
sys.path.insert(0, sys.argv[3])
import numpy as np
proto_out = os.fdopen(os.dup(1), "w", buffering=1)
proto_in = sys.stdin
sys.stdout = sys.stderr
os.dup2(2, 1)
def plain(o):
    if isinstance(o, dict):
        return {str(k): plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [plain(x) for x in o]
    if isinstance(o, np.ndarray):
        return {"__complex__": [o.real.tolist(), o.imag.tolist()]} if o.dtype.kind == "c" else o.tolist()
    if isinstance(o, (complex, np.complexfloating)):
        return {"__complex__": [float(o.real), float(o.imag)]}
    return o.item() if isinstance(o, np.generic) else o
class Refused(Exception):
    pass
class Lab:
    def __init__(self, left=None):
        self.spent, self.left = 0.0, left  # as the local lab: the full budget before any request
    def measure(self, name, **params):
        proto_out.write(json.dumps({"measure": str(name), "params": plain(params)}) + "\n")
        rep = json.loads(proto_in.readline())
        self.spent, self.left = rep["spent"], rep["left"]
        if not rep["ok"]:
            raise Refused(rep["error"])
        return rep["result"]
with open(tmp + "/data.pkl", "rb") as f:
    data = pickle.load(f)
spec = importlib.util.spec_from_file_location("solution", sol)
mod = importlib.util.module_from_spec(spec)
sys.modules["solution"] = mod
spec.loader.exec_module(mod)
out = plain(mod.solve(data, Lab(data.get("budget_s") if isinstance(data, dict) else None)))
proto_out.write(json.dumps({"answer": out}, allow_nan=True) + "\n")
"""

_PREV_TRUTH = []


def run_interactive(solution_path, data, truth, measure, cost, budget, seed, timeout_s):
    """Return (ok, answer_or_error, seconds, log). measure(truth, rng, name, params) -> dict of
    plain values (raise ValueError for bad params); cost(name, params) -> float. log lists every
    accepted request as (name, params, cost). Never raises for solver faults."""
    _not_dumpable()
    if os.environ.get("MISMATCH_ABLATE") == "1":
        _PREV_TRUTH.append(truth)
        truth = _PREV_TRUTH.pop(0) if len(_PREV_TRUTH) > 1 else truth
    sol = os.path.abspath(solution_path)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8"}
    for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        env[v] = "1"
    spent, log, t0 = 0.0, [], time.time()
    with tempfile.TemporaryDirectory(prefix="solve_") as tmp:
        with open(os.path.join(tmp, "data.pkl"), "wb") as f:
            pickle.dump(data, f)
        cmd = [sys.executable, "-I", "-c", _CHILD, sol, tmp, os.path.dirname(sol)]
        p = subprocess.Popen(cmd, cwd=tmp, env=env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             bufsize=1)
        try:
            while True:
                left_s = timeout_s - (time.time() - t0)
                if left_s <= 0 or not select.select([p.stdout], [], [], left_s)[0]:
                    return False, "timeout", time.time() - t0, log
                line = p.stdout.readline()
                if not line:
                    p.wait(timeout=5)
                    err = (p.stderr.read().strip().splitlines() or [f"exit {p.returncode}"])[-1]
                    return False, err[:300], time.time() - t0, log
                try:
                    msg = json.loads(line)
                except ValueError as e:
                    return False, f"malformed message: {e}", time.time() - t0, log
                if "answer" in msg:
                    return True, _unplain(msg["answer"]), time.time() - t0, log
                name, params = str(msg.get("measure")), _unplain(msg.get("params") or {})
                rep = dict(ok=False, spent=spent, left=budget - spent)
                try:
                    c = float(cost(name, params))
                    if not np.isfinite(c) or c < 0:
                        raise ValueError("bad cost")
                    if spent + c > budget + 1e-9:
                        raise ValueError(f"over budget: needs {c:g}, {budget - spent:g} left")
                    rng = np.random.default_rng([*np.atleast_1d(seed).tolist(), len(log)])
                    result = measure(truth, rng, name, params)
                    spent += c
                    log.append((name, params, c))
                    rep = dict(ok=True, result=result, spent=spent, left=budget - spent)
                except (ValueError, KeyError, TypeError) as e:
                    rep["error"] = f"{type(e).__name__}: {e}"[:300]
                p.stdin.write(json.dumps(rep) + "\n")
                p.stdin.flush()
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
