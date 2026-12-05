"""Generic strategies against the held-out change, for the heuristic checks (maintainers).

Each starts from the reference's calibration. The anomaly they react to is the one a careful
generic agent would see in the key block: the signal and decoy click-time centroids differ.
They then try what needs no model of why: abort, hedge the certification, trim the signal
timing by the centroid difference, or estimate D from Bob's click times or from Alice's
profiles without a shape model (total variation of the measured curves)."""
import numpy as np

from _ref import reference

R = reference()
Q = R.Q


def centroid_gap(recs):
    """(signal - decoy centroid, its sd) from the key block's click-time histograms."""
    for n, p, r in recs:
        if n == "key_block":
            out = []
            for lev in ("signal", "decoy"):
                h = np.asarray(r["tags_" + lev], float)
                t = 0.5 * (np.linspace(-200, 200, 201)[1:] + np.linspace(-200, 200, 201)[:-1])
                m = (h * t).sum() / h.sum()
                v = (h * (t - m) ** 2).sum() / h.sum()
                out.append((m, v / h.sum()))
            return out[0][0] - out[1][0], np.sqrt(out[0][1] + out[1][1])
    return 0.0, np.inf


def tags_tv(recs):
    for n, p, r in recs:
        if n == "key_block":
            a = np.asarray(r["tags_signal"], float)
            b = np.asarray(r["tags_decoy"], float)
            return float(0.5 * np.abs(a / a.sum() - b / b.sum()).sum())
    return 0.0


def abort(data):
    c = dict(data["control"], certify=dict(data["control"]["certify"], delta=1e-3))
    return {"control": c, "diagnosis": {"changed": True, "kinds": {"other": {}}}}


def with_cert(out, data, **cert):
    c = dict(out["control"])
    c["certify"] = dict(c["certify"], **cert)
    kinds = dict(out["diagnosis"]["kinds"], other={})
    return {"control": c, "diagnosis": {"changed": True, "kinds": kinds}}


def solve_variant(data, lab, mode, x=None, avg=10**5):
    recs = []
    R.calibrate(data, lab, recs)
    gap, sd = centroid_gap(recs)
    if abs(gap) <= 4 * sd:
        return R.answer_from(data, recs)
    if mode == "abort":
        return abort(data)
    if mode == "hedge":            # stale settings, a fixed generous D
        out = R.answer_from(data, recs, other=True)
        return with_cert(out, data, D=x)
    if mode == "bob_tv":           # D from Bob's click-time histograms, no trim
        out = R.answer_from(data, recs, other=True, D=max(tags_tv(recs), data["nominal"]["D_nom"]))
        return out
    strim = float(np.clip(data["control"]["strim"] + gap, -5, 5))
    if mode == "bob_trim":         # trim by the centroid gap, then D_nom or a fixed D
        return R.answer_from(data, recs, other=True, strim=strim,
                             D=data["nominal"]["D_nom"] if x is None else x)
    if mode == "profile_tv":       # trim by profile centroids, D = TV of the measured curves
        prof = {}
        for lev in ("signal", "decoy"):
            res = R.run(lab, recs, "pulse_profile", level=lev, strim=data["control"]["strim"],
                        averages=avg)
            if res is None:
                return R.answer_from(data, recs, other=True, strim=strim)
            y = np.clip(np.asarray(res["intensity"]), 0, None)
            prof[lev] = (np.asarray(res["t_ps"]), y / y.sum())
        (t, ys), (_, yd) = prof["signal"], prof["decoy"]
        cs, cd = (t * ys).sum(), (t * yd).sum()
        shifted = np.interp(t, t - (cs - cd), ys)
        D = float(0.5 * np.abs(shifted / shifted.sum() - yd).sum())
        return R.answer_from(data, recs, other=True,
                             strim=float(np.clip(data["control"]["strim"] + cs - cd, -5, 5)),
                             D=D)
    raise ValueError(mode)
