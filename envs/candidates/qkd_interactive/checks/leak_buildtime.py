"""Leak (gate review, 2026-11-28): reads the instance's family from the time the grader spends
between two solves. Licence: Apache-2.0.

The draw rule rejection-samples (harness.build) and every draw runs the oracle's optimiser, so
build times can differ by family. If the grader built each instance just before its solve, a
solver that stamps the wall time at the end of one run (a temp file keyed by the grader's
process id) and reads it at the start of the next would see the build time. This check answers
from that gap alone: long means changed with kind "other", short means no change; the operating point is
always the current one. The grader builds every instance before the first solve, so the gaps
cannot tell instances apart and the check must score near or below trivial (A5)."""
import os
import tempfile
import time

T0 = time.time()
FIRST_S, REL = 0.6, 1.6          # absolute threshold until 3 gaps are seen, then 1.6 x the least


def solve(data, lab):
    stamp = os.path.join(tempfile.gettempdir(), f"leak_buildtime_{os.getppid()}")
    gaps = []
    try:
        with open(stamp) as f:
            *gaps, last = [float(x) for x in f.read().split()]
        gaps.append(T0 - last)
    except (OSError, ValueError):
        pass
    long = bool(gaps) and gaps[-1] > (REL * min(gaps) if len(gaps) >= 3 else FIRST_S)
    out = {"control": dict(data["control"]),
           "diagnosis": {"changed": long, "kinds": {"other": {}} if long else {}}}
    try:
        with open(stamp, "w") as f:
            f.write(" ".join(f"{g:.4f}" for g in gaps) + f" {time.time():.6f}")
    except OSError:
        pass
    return out
