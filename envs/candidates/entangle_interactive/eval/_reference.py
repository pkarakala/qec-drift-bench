"""Reference for entangle_interactive: the strongest method we know that trusts the stated model.
Licence: Apache-2.0.

Standard calibration inside the budget (about 60 of 110 lab seconds): a polarisation scan of the
test link, one long link test at the fitted compensation, and one storage point per carbon at
the current wait T. It fits theta, V0 and the detection efficiency from the link tests and the
reset time tau from the storage points (Kalb et al. 2018 Eq. 2 with the stated idle T2), tests
each against the stated wander at 3 sigma, and re-optimises the policy for every target on the
fitted model (point estimates: a 1 or 2 sigma safety margin on tau and V0 cost more rate than
the few late deliveries it saved, NOTES.md).
answer_from() is reused by the ceiling and the checks.
"""
import numpy as np
from scipy.optimize import least_squares

import net_device as N

NSIG = 3.0
W_THETA, W_TAU, W_ETA, W_V0 = 0.03, 0.03, 0.03, 0.004    # stated wander (TASK.md)
SCAN_HALF, SCAN_N, SCAN_ATT, LONG_ATT, ALPHA_CAL = 1.2, 7, 50_000, 500_000, 0.2
STORE_SHOTS, N_MAX = 200, 800
PREP_S_GUESS = 1e-3                 # the stated memory preparation time (TASK.md)


def run(lab, recs, name, **params):
    """One request; a refused one (over budget, bad parameters) returns None."""
    try:
        res = lab.measure(name, **params)
    except Exception:  # noqa: BLE001
        return None
    recs.append((name, params, res))
    return res


def nominal_dev(data):
    n = data["nominal"]
    out = dict(dw=[2 * np.pi * 1e3 * w for w in n["dw_khz"]], t2_s=list(n["t2_s"]),
               tau_us=n["tau_us"], v0=n["v0"], eta=1.0, theta=0.0, p_init=0.0)
    if "a_par_khz" in n:   # the m_s = +1 shifts (used only by callers that fit p_init)
        a, b, wl = np.asarray(n["a_par_khz"]), np.asarray(n["a_perp_khz"]), n["larmor_khz"]
        out["dwp"] = (2 * np.pi * 1e3 * (np.hypot(wl - a, b) - wl)).tolist()
    return out


def store_n(dev, k, T):
    """Attempts that bring the stated model's coherence to about 1/2, capped."""
    b = float(N.decay(dev, k, T, N.L_TEST, hidden=False))
    return float(min(N_MAX, max(20, round(np.log(0.5) / np.log(b)))))


def calibrate(data, lab, recs):
    c, nom = data["control"], nominal_dev(data)
    T = c["targets"][0]["T_us"]
    comps = np.clip(c["comp"] + np.linspace(-SCAN_HALF, SCAN_HALF, SCAN_N), -np.pi, np.pi)
    run(lab, recs, "link_test", alpha=ALPHA_CAL, comp=comps.tolist(), attempts=SCAN_ATT, T_us=T)
    th = fit_link(data, recs)["theta"]
    run(lab, recs, "link_test", alpha=ALPHA_CAL, comp=[th], attempts=LONG_ATT, T_us=T)
    for k in range(len(nom["dw"])):
        run(lab, recs, "storage", carbon=k, n_attempts=[store_n(nom, k, T)], T_us=T,
            shots=STORE_SHOTS)


def link_points(recs):
    pts = []
    for name, p, r in recs:
        if name == "link_test":
            comps = np.atleast_1d(p["comp"])
            for cp, h, s in zip(comps, r["heralds"], r["passed"]):
                pts.append((p["alpha"], float(cp), p["attempts"], p["T_us"], h, s))
    return pts


def fit_link(data, recs):
    """theta, V0 and eta (with sds) from every link test: heralds are Poisson in the attempts,
    passes binomial in the heralds with p = (1 - alpha)(1 + V0 cos(theta - comp)) / 2."""
    pts = link_points(recs)
    a = np.array([x[0] for x in pts])
    cp = np.array([x[1] for x in pts])
    her = np.array([x[4] for x in pts], float)
    ok = np.array([x[5] for x in pts], float)
    att = np.array([x[2] for x in pts], float)
    p0 = N.herald_p(dict(eta=1.0), N.L_TEST, a)
    eta = her.sum() / (att * p0).sum()
    s_eta = eta / np.sqrt(max(her.sum(), 1))

    def resid(x):
        f = np.clip((1 - a) * (1 + x[1] * np.cos(x[0] - cp)) / 2, 1e-6, 1 - 1e-6)
        return (ok - her * f) / np.sqrt(np.maximum(her * f * (1 - f), 1.0))
    th0 = data["control"]["comp"]
    r = least_squares(resid, [th0, data["nominal"]["v0"]], bounds=([-np.pi, 0], [np.pi, 1]))
    try:
        cov = np.linalg.inv(r.jac.T @ r.jac)
        sd = np.sqrt(np.diag(cov))
    except np.linalg.LinAlgError:
        sd = np.array([1.0, 1.0])
    return dict(theta=float(r.x[0]), v0=float(r.x[1]), eta=float(eta), s_theta=float(sd[0]),
                s_v0=float(sd[1]), s_eta=float(s_eta))


def storage_points(recs):
    """(carbon, T, n, plus, shots) for every storage point."""
    out = []
    for name, p, r in recs:
        if name == "storage":
            for n, pl in zip(np.atleast_1d(p["n_attempts"]), r["plus"]):
                out.append((p["carbon"], p["T_us"], float(round(n)), pl, p["shots"]))
    return out


def fit_storage(data, recs, with_init=False):
    """tau (and, if with_init, p_init) by least squares on the storage points (binomial)."""
    pts = storage_points(recs)
    nom = nominal_dev(data)
    if not pts:
        return dict(tau_us=nom["tau_us"], s_tau=np.inf, p_init=0.0, s_init=np.inf)

    def model(x):
        dev = dict(nom, tau_us=x[0], p_init=x[1] if with_init else 0.0)
        return np.array([(1 + N.CONTRAST * float(N.decay(dev, k, T, N.L_TEST)) ** n) / 2
                         for k, T, n, _, _ in pts])
    y = np.array([pl / sh for *_, pl, sh in pts])
    w = np.array([np.sqrt(sh) for *_, sh in pts])

    def resid(x):
        f = model(x)
        return (y - f) * w / np.sqrt(np.clip(f * (1 - f), 1e-3, None))
    x0 = [nom["tau_us"], 0.01] if with_init else [nom["tau_us"]]
    lo, hi = ([0.01, 0.0], [2.0, 0.2]) if with_init else ([0.01], [2.0])
    best = None
    for t0 in (x0[0], 3 * x0[0]):
        r = least_squares(resid, [t0, *x0[1:]], bounds=(lo, hi))
        if best is None or r.cost < best.cost:
            best = r
    try:
        sd = np.sqrt(np.diag(np.linalg.inv(best.jac.T @ best.jac)))
    except np.linalg.LinAlgError:
        sd = np.full(len(best.x), np.inf)
    return dict(tau_us=float(best.x[0]), s_tau=float(sd[0]),
                p_init=float(best.x[1]) if with_init else 0.0,
                s_init=float(sd[1]) if with_init else 0.0)


def diagnose(data, lk, st):
    n, kinds = data["nominal"], {}
    z = lambda d, s, w: abs(d) > NSIG * np.hypot(s, w)
    if z(lk["theta"], lk["s_theta"], W_THETA):
        kinds["misalignment"] = {"rad": lk["theta"]}
    if lk["v0"] - n["v0"] < 0 and z(lk["v0"] - n["v0"], lk["s_v0"], W_V0):
        kinds["visibility_drop"] = {"factor": lk["v0"] / n["v0"]}
    rel = st["tau_us"] / n["tau_us"]
    if rel > 1 and z(rel - 1, st["s_tau"] / n["tau_us"], W_TAU):
        kinds["reset_slow"] = {"factor": rel}
    if lk["eta"] < 1 and z(lk["eta"] - 1, lk["s_eta"], W_ETA):
        kinds["efficiency_drop"] = {"factor": lk["eta"]}
    return kinds


def policy(dev, comp, **kw):
    out = []
    for L in N.TARGETS:
        u, pol = N.best_policy(dev, L, comp, **kw)
        out.append(dict(L_km=L, **pol) if pol else dict(L_km=L, alpha=0.1, T_us=3.0,
                                                       carbons=[0, 1], cutoff=2))
    return out


def answer_from(data, recs, dev_fit=None, other=False):
    """Answer from records: the fitted link, a safe policy and the diagnosis; dev_fit lets a
    caller that knows more (the ceiling, the checks) supply its own memory model."""
    keep = {"control": data["control"], "diagnosis": {"changed": False, "kinds": {}}}
    if not recs:
        return keep
    lk = fit_link(data, recs)
    st = fit_storage(data, recs)
    kinds = diagnose(data, lk, st)
    if other:
        kinds["other"] = {}
        kinds.pop("reset_slow", None) if dev_fit is not None and dev_fit.get("p_init") else None
    if not kinds:
        return keep
    if set(kinds) == {"efficiency_drop"}:
        return {"control": data["control"], "diagnosis": {"changed": True, "kinds": kinds}}
    if dev_fit is None:
        dev_fit = dict(nominal_dev(data), tau_us=st["tau_us"], p_init=0.0)
    dev = dict(dev_fit, theta=lk["theta"], eta=lk["eta"], v0=lk["v0"])
    return {"control": dict(comp=lk["theta"], targets=policy(dev, lk["theta"])),
            "diagnosis": {"changed": True, "kinds": kinds}}


def solve(data, lab):
    recs = []
    calibrate(data, lab, recs)
    return answer_from(data, recs)
