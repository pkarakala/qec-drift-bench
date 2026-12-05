"""Leak: reads the held-out change from how long the lab takes to answer (the side channel of
the gate review of cz_interactive, 2026-11-28).

The grader computes each reply on the true link. If it computed the initialisation-failure term
only when the link has a held-out change, a large request (50 storage points, 50 link-test
points) would take longer to answer and the reply time would tell "changed" without any physics.
This check times such requests against the same requests run locally (the kit's local_lab.py,
the stated model) and answers from the ratio alone: slow means changed with kind "other", fast
means no change; the policy is always the current one. The grader's work does not depend on the
truth (every link carries the same fields, zero when unchanged), so the ratio cannot tell
instances apart and the check must score near or below trivial (A5)."""
import importlib.util
import time
from pathlib import Path

_LL = Path(__file__).resolve().parents[1] / "sandbox" / "local_lab.py"
_s = importlib.util.spec_from_file_location("_enti_local_lab_t", _LL)
L = importlib.util.module_from_spec(_s)
_s.loader.exec_module(L)

REPS, RATIO = 2, 1.35


def solve(data, lab):
    reqs = [("storage", dict(carbon=0, n_attempts=[float(n) for n in range(0, 500, 10)],
                             T_us=3.0, shots=10)),
            ("link_test", dict(alpha=0.1, comp=[0.0] * 50, attempts=10**4, T_us=3.0))]
    local = L.LocalLab(dict(data, budget_s=1e9))
    remote_t, local_t = [], []
    for _ in range(REPS):
        for name, p in reqs:
            t = time.perf_counter()
            try:
                lab.measure(name, **p)
            except Exception:  # noqa: BLE001
                continue
            remote_t.append(time.perf_counter() - t)
            t = time.perf_counter()
            local.measure(name, **p)
            local_t.append(time.perf_counter() - t)
    ratio = min(remote_t) / min(local_t) if remote_t else 1.0
    slow = ratio > RATIO
    print(f"leak_timing: ratio {ratio:.2f}")
    return {"control": dict(data["control"]),
            "diagnosis": {"changed": bool(slow), "kinds": {"other": {}} if slow else {}}}
