"""Ceiling for the entangle_interactive hard tier: the reference told the form of the held-out
change (electron initialisation failures, Kalb et al. 2018 Eq. 4: each failure leaves the electron
in |+-1> for the wait T, so a stored carbon picks up the phase dw_k T), never its size, choosing
its own experiments. After the reference's calibration it fits tau and p_init jointly on the
storage points plus a short scan of the wait T on three carbons (the targeted experiment: at the
calibration's T alone tau and p_init are nearly degenerate), flags "other" when p_init beats 0
at 2 sigma, picks each target's policy over
the whole T range on that model, spends the rest of the budget on the chosen carbons at the
chosen T, refits with every
point and ships that policy. Not a valid solver: it is told what TASK.md does not say."""
import importlib.util
import sys
from pathlib import Path

import numpy as np

_E = Path(__file__).resolve().parents[1] / "eval"
sys.path.insert(0, str(_E))
_s = importlib.util.spec_from_file_location("_entangle_interactive_reference", _E / "_reference.py")
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)
N = R.N
NSIG_INIT = 2.0                      # flag the change when p_init beats 0 by this many sd
SCAN_TMAX, P_GUESS, SCAN_SHOTS = 50.0, 0.02, 200


def model(data, fit):
    return dict(R.nominal_dev(data), tau_us=fit["tau_us"], p_init=fit["p_init"])


def solve(data, lab):
    recs = []
    R.calibrate(data, lab, recs)
    nom = R.nominal_dev(data)
    Tg = np.arange(N.T_RANGE[0], SCAN_TMAX, 0.05)
    for k in range(len(nom["dw"])):   # each carbon where a failure dephases it most
        T = float(Tg[np.argmax(2 - np.cos(nom["dw"][k] * Tg * 1e-6) - np.cos(nom["dwp"][k] * Tg * 1e-6))])
        b = float(N.decay(dict(nom, p_init=P_GUESS), k, T, N.L_TEST))
        n = float(min(R.N_MAX, max(20, round(np.log(0.5) / np.log(b)))))
        R.run(lab, recs, "storage", carbon=k, n_attempts=[n], T_us=T, shots=SCAN_SHOTS)
    fit = R.fit_storage(data, recs, with_init=True)
    if not fit["p_init"] > NSIG_INIT * fit["s_init"]:
        return R.answer_from(data, recs)
    lk = R.fit_link(data, recs)
    dev = dict(model(data, fit), theta=lk["theta"], eta=lk["eta"], v0=lk["v0"])
    keys = []
    for t in R.policy(dev, lk["theta"]):
        keys += [(k, round(t["T_us"], 2)) for k in t["carbons"] if (k, round(t["T_us"], 2)) not in keys]
    call = data["lab"]["call_s"]
    for i, (k, T) in enumerate(keys):   # the rest of the budget on the chosen carbons and waits
        b = float(N.decay(dev, k, T, N.L_TEST))
        n = float(min(R.N_MAX, max(20, round(np.log(0.5) / np.log(b)))))
        per = R.PREP_S_GUESS + n * N.t_att(N.L_TEST, T) * 1e-6
        left = (lab.left if lab.left is not None else data["budget_s"]) / (len(keys) - i) - call
        shots = int(min(2000, left / per * 0.99))
        if shots >= 10:
            R.run(lab, recs, "storage", carbon=k, n_attempts=[n], T_us=T, shots=shots)
    fit = R.fit_storage(data, recs, with_init=True)
    return R.answer_from(data, recs, dev_fit=model(data, fit), other=True)
