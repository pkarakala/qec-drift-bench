"""Generic heuristic (profile_tv_full): always buys both pulse profiles at 1.5e5 averages, trims
the signal by the centroid offset and certifies D as the total variation of the measured curves
(no shape model, no correction for the monitor's impulse response). Design rule: under half of
the held-out gap on most draws."""
import numpy as np
from _generic import R

AVG = 150000


def solve(data, lab, factor=1.0):
    recs = []
    R.calibrate(data, lab, recs)
    prof = {}
    for lev in ("signal", "decoy"):
        res = R.run(lab, recs, "pulse_profile", level=lev, strim=data["control"]["strim"],
                    averages=AVG)
        prof[lev] = (np.asarray(res["t_ps"]), np.asarray(res["intensity"]))
    (t, ys), (_, yd) = prof["signal"], prof["decoy"]

    def cen(y):
        y = np.clip(y, 0, None)
        return (t * y).sum() / y.sum()
    off = cen(ys) - cen(yd)
    shifted = np.interp(t, t - off, ys)
    tv = 0.5 * np.abs(shifted / shifted.sum() - yd / yd.sum()).sum()
    D = max(factor * tv, data["nominal"]["D_nom"])
    strim = float(np.clip(data["control"]["strim"] + off, -5, 5))
    return R.answer_from(data, recs, other=True, strim=strim, D=D)
