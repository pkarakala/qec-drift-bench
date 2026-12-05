"""Interactive probe: spend the budget on an even coarse survey of the catalogue (a quarter on
link tests over the whole compensation range, the rest on storage decays of every carbon at
three waits and three attempt counts), then the reference's fit with a free "other" flag.
Recorded as a heuristic; on the hard tier it must close under half of the held-out gap."""
import numpy as np

from _probe import run
from _ref import reference

R = reference()
WAITS, COUNTS = (5.0, 15.0, 40.0), (50.0, 200.0, 800.0)


def solve(data, lab):
    recs, lb, budget = [], data["lab"], data["budget_s"]
    t_att = lambda T: R.N.t_att(R.N.L_TEST, T) * 1e-6
    lo, hi = data["experiments"]["link_test"]["params"]["comp"]["range"]
    comp = np.linspace(lo, hi, 9)
    att = int((budget / 4 - lb["call_s"]) / comp.size / t_att(3.0) - lb["point_s"] / t_att(3.0))
    run(lab, recs, "link_test", alpha=0.1, comp=comp.tolist(), attempts=min(att, 10**6),
        T_us=3.0)
    k_all = range(len(data["nominal"]["dw_khz"]))
    per_shot = sum(lb["prep_s"] + n * t_att(T) for T in WAITS for n in COUNTS)
    shots = int((0.7 * budget / len(k_all) - len(WAITS) * lb["call_s"]) / per_shot)
    for k in k_all:
        for T in WAITS:
            run(lab, recs, "storage", carbon=k, n_attempts=list(COUNTS), T_us=T,
                shots=int(np.clip(shots, 10, 2000)))
    return R.answer_from(data, recs, other=True)
