"""Generic strategies for the hard tier, shared by the heuristic_* checks. They see what a
generic agent would see in the standard calibration: the carbons lose coherence much faster
than the stated reset model says. They then try what needs no model of why: take each carbon's
measured loss per attempt as it is (at the calibration's T), or also scan the wait T on the
carbons they would use and keep the best T they measured."""
import numpy as np

from _ref import reference

R = reference()
N = R.N


def measured_extra(data, recs, T):
    """Per-carbon factor: the measured per-attempt coherence at wait T over the stated model at
    the nominal tau, so that the model times the factor is the measurement; and the carbons
    measured at T."""
    dev = R.nominal_dev(data)
    extra, seen = [1.0] * len(dev["dw"]), set()
    for k, t, n, pl, sh in R.storage_points(recs):
        if abs(t - T) > 1e-9 or n <= 0:
            continue
        y = np.clip((2 * pl / sh - 1) / N.CONTRAST, 0.02, 1.0)
        b = y ** (1 / n)   # the last (longest, most precise) point at T wins
        extra[k] = float(min(b / N.decay(dev, k, T, N.L_TEST, hidden=False), 1.0 / b))
        seen.add(k)
    return dict(dev, extra=extra), sorted(seen)


def answer(data, recs, dev_seen, Ts):
    dev, seen = dev_seen
    lk = R.fit_link(data, recs)
    dev = dict(dev, theta=lk["theta"], eta=lk["eta"], v0=lk["v0"])
    out = R.answer_from(data, recs, dev_fit=dev, other=True)
    pairs = [(i, j) for i in seen for j in seen if i != j] or None
    out["control"]["targets"] = R.policy(dev, lk["theta"], Ts=Ts, pairs=pairs)
    out["diagnosis"]["kinds"].pop("reset_slow", None)
    return out


def solve_variant(data, lab, mode, n_scan=8, shots=100):
    recs = []
    T0 = data["control"]["targets"][0]["T_us"]
    if mode == "lean":   # link tests only, then the whole rest on a T scan of the current pair
        c = data["control"]
        comps = np.clip(c["comp"] + np.linspace(-R.SCAN_HALF, R.SCAN_HALF, R.SCAN_N), -np.pi, np.pi)
        R.run(lab, recs, "link_test", alpha=R.ALPHA_CAL, comp=comps.tolist(),
              attempts=R.SCAN_ATT, T_us=T0)
        R.run(lab, recs, "link_test", alpha=R.ALPHA_CAL, comp=[R.fit_link(data, recs)["theta"]],
              attempts=R.LONG_ATT, T_us=T0)
        dev = dict(R.nominal_dev(data), extra=[1.0] * len(data["nominal"]["dw_khz"]))
        cars = sorted(set(c["targets"][0]["carbons"]))
    else:
        R.calibrate(data, lab, recs)
        dev, _ = measured_extra(data, recs, T0)
        if mode == "measured":
            return answer(data, recs, measured_extra(data, recs, T0), [T0])
        # tscan: measure the carbons the measured policy would use at n_scan values of T
        pol = R.policy(dict(dev, theta=0.0), 0.0, Ts=[T0])
        cars = sorted({k for t in pol for k in t["carbons"]})
    Ts = np.linspace(N.T_RANGE[0], N.T_RANGE[1], n_scan)
    best, bestT = -1.0, T0
    for T in Ts:
        bs = []
        for k in cars:
            r = R.run(lab, recs, "storage", carbon=k, n_attempts=[100.0], T_us=float(T),
                      shots=shots)
            if r is None:
                break
            bs.append(r["plus"][0] / shots)
        if len(bs) == len(cars) and min(bs) > best:
            best, bestT = min(bs), float(T)
    dev, _ = measured_extra(data, recs, bestT)
    for k in cars:   # then measure the kept carbons at the kept T, at about half coherence
        b = float(N.decay(dev, k, bestT, N.L_TEST))
        n = float(min(R.N_MAX, max(20, round(np.log(0.5) / np.log(b)))))
        R.run(lab, recs, "storage", carbon=k, n_attempts=[n], T_us=bestT, shots=200)
    return answer(data, recs, measured_extra(data, recs, bestT), [bestT])
