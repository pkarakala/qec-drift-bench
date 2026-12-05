"""Ceiling for the qkd_interactive hard tier: the reference told the form of the held-out change
(signal and decoy pulses that differ in timing and width, so the decoy distance D grows; Huang
et al. 2018, arXiv:1711.00597), never its size, choosing its own experiments. After the
reference's calibration it buys Alice's pulse profile of each level (1.5 x 10^5 averages each, 31 lab
seconds), fits a Gaussian centre and width to each, flags "other" when the signal-decoy offset or
the width ratio departs from commissioning at 4 sigma, moves the signal timing trim onto the
fitted offset, and certifies D at the 97.5th percentile of the decoy distance over the fit errors of the
residual offset and the width ratio (Monte Carlo, fixed seed). Not a valid solver: it is told what
TASK.md does not say."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit

_E = Path(__file__).resolve().parents[1] / "eval"
sys.path.insert(0, str(_E))
_s = importlib.util.spec_from_file_location("_qkd_interactive_reference", _E / "_reference.py")
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)
Q = R.Q
AVG = 150000
PERCENTILE, PERCENTILE_DRAWS = 97.5, 400


def gauss(t, a, c, s):
    return a * np.exp(-0.5 * ((t - c) / s) ** 2)


def fit_profile(res, noise):
    t, y = np.asarray(res["t_ps"]), np.asarray(res["intensity"])
    p, cov = curve_fit(gauss, t, y, p0=[1.0, t[np.argmax(y)], Q.SIG_P],
                       sigma=np.full(t.size, noise), absolute_sigma=True)
    return p, np.sqrt(np.diag(cov))


def solve(data, lab):
    recs = []
    R.calibrate(data, lab, recs)
    noise = data["lab"]["scope_noise"] * np.sqrt(1000 / AVG)
    strim = data["control"]["strim"]
    fits = {}
    for lev in ("signal", "decoy"):
        res = R.run(lab, recs, "pulse_profile", level=lev, strim=strim, averages=AVG)
        if res is None:
            return R.answer_from(data, recs)
        fits[lev] = fit_profile(res, noise)
    (ps, ss), (pd, sd_) = fits["signal"], fits["decoy"]
    dt, s_dt = ps[1] - pd[1], np.hypot(ss[1], sd_[1])
    sc = data["lab"]["scope_sigma_ps"]           # undo the stated impulse response
    ws, wd = np.sqrt(ps[2] ** 2 - sc ** 2), np.sqrt(pd[2] ** 2 - sc ** 2)
    s_ws, s_wd = ps[2] * ss[2] / ws, pd[2] * sd_[2] / wd
    ratio = ws / wd
    s_r = ratio * np.hypot(s_ws / ws, s_wd / wd)
    r_nom = data["nominal"]["signal_width_ratio"]
    if abs(dt) <= 4 * s_dt and abs(ratio - r_nom) <= 4 * s_r:
        return R.answer_from(data, recs)
    new_strim = float(np.clip(strim + dt, -5, 5))
    rng = np.random.default_rng(0)
    draws = [Q.decoy_distance(dict(dt_sig=rng.normal(0, s_dt), dw_nom=rng.normal(ratio, s_r) - 1),
                              dict(strim=0.0)) for _ in range(PERCENTILE_DRAWS)]
    worst = float(np.percentile(draws, PERCENTILE))
    return R.answer_from(data, recs, other=True, strim=new_strim, D=worst)
