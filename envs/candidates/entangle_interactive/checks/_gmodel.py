"""Stated model of TASK.md (copied from the kit's local_lab.py) plus helpers for generic solvers.
Solvers import nothing from the grader."""
import numpy as np
from scipy.optimize import least_squares

C_KM_US, T_SEQ, L_TEST, TARGETS = 0.2, 6.0, 2.0, (10.0, 25.0, 50.0)
ETA0, LOSS_DB_KM, P1, CONTRAST, F_TARGET = 1e-2, 0.2, 0.5, 0.9, 0.75
T_RANGE = (3.0, 100.0)
CALL_S = 3.0                     # reconfiguration cost per request (TASK.md)
W_THETA, W_TAU, W_ETA, W_V0 = 0.03, 0.03, 0.03, 0.004


def t_att(L, T):
    return T_SEQ + T + L / C_KM_US


def herald_p(dev, L, a):
    return 2 * a * ETA0 * dev["eta"] * 10 ** (-LOSS_DB_KM * L / 20)


def visibility(dev, comp):
    return dev["v0"] * np.cos(dev["theta"] - comp)


def fresh_fidelity(a, v):
    return (1 - a) * (1 + v) / 2


def decay(dev, k, T, L):
    """stated model times an optional free per-carbon per-attempt factor dev['extra'][k]
    (a scalar, or a callable of T)."""
    dw = dev["dw"][k]
    r = 1 - P1 * (1 - np.exp(-(dw * dev["tau_us"] * 1e-6) ** 2 / 2))
    x = 1.0
    if "extra" in dev:
        e = dev["extra"][k]
        x = e(np.asarray(T)) if callable(e) else e
    return r * x * np.exp(-t_att(L, np.asarray(T)) * 1e-6 / dev["t2_s"][k])


def n_star(b, a, v):
    need = (2 * F_TARGET / (1 - np.asarray(a)) - 1) / v
    with np.errstate(divide="ignore", invalid="ignore"):
        n = np.floor(np.log(np.clip(need, 1e-300, None)) / (2 * np.log(b)))
    n = np.where(need <= 0, 10**7, n)
    return np.where(need >= 1, -1, np.clip(n, -1, 10**7))


def mean_capped(p, nc):
    q, n = 1 - p, np.asarray(nc, float)
    return (2 * (1 - q ** n) - n * p * q ** (n - 1)) / p


def p_within(p, nc):
    q, n = 1 - p, np.asarray(nc, float)
    return np.where(n >= 2, 1 - q ** n - n * p * q ** (n - 1), 0.0)


def best_policy(dev, L, comp, Ts=None, pairs=None, alphas=None, cut_factor=1.0):
    K = len(dev["dw"])
    Ts = np.arange(T_RANGE[0], T_RANGE[1] + 1e-9, 0.05) if Ts is None else np.asarray(Ts, float)
    alphas = np.linspace(0.02, 0.2, 37) if alphas is None else np.asarray(alphas, float)
    pairs = [(i, j) for i in range(K) for j in range(K) if i != j] if pairs is None else pairs
    v = visibility(dev, comp)
    A, TT = np.meshgrid(alphas, Ts)
    p = herald_p(dev, L, A)
    ks = sorted({k for pr in pairs for k in pr})
    ns = {k: n_star(decay(dev, k, TT, L), A, v) for k in ks}
    ok_f = fresh_fidelity(A, v) >= F_TARGET
    best = (0.0, None)
    for i, j in pairs:
        nc = np.floor(np.minimum(ns[i], ns[j] + 1) * cut_factor)
        u = np.where(ok_f & (nc >= 2),
                     1e6 * p_within(p, nc) / ((1 / p + mean_capped(p, nc)) * t_att(L, TT)), 0.0)
        x = np.unravel_index(np.argmax(u), u.shape)
        if u[x] > best[0]:
            best = (float(u[x]), dict(alpha=float(A[x]), T_us=float(TT[x]), carbons=[int(i), int(j)],
                                      cutoff=int(nc[x])))
    return best


def nominal_dev(data):
    n = data["nominal"]
    return dict(dw=[2 * np.pi * 1e3 * w for w in n["dw_khz"]], t2_s=list(n["t2_s"]),
                tau_us=n["tau_us"], v0=n["v0"], eta=1.0, theta=0.0)


class Rec:
    def __init__(self, lab):
        self.lab, self.recs = lab, []

    def __call__(self, name, **params):
        try:
            r = self.lab.measure(name, **params)
        except Exception:  # noqa: BLE001
            return None
        self.recs.append((name, params, r))
        return r


def storage_cost(n, T, shots):
    return CALL_S + shots * (1e-3 + n * t_att(L_TEST, T) * 1e-6)


def fit_link(data, recs):
    pts = []
    for name, p, r in recs:
        if name == "link_test":
            for cp, h, s in zip(np.atleast_1d(p["comp"]), r["heralds"], r["passed"]):
                pts.append((p["alpha"], float(cp), p["attempts"], h, s))
    a, cp, att, her, ok = (np.array([x[i] for x in pts], float) for i in range(5))
    p0 = herald_p(dict(eta=1.0), L_TEST, a)
    eta = her.sum() / (att * p0).sum()
    s_eta = eta / np.sqrt(max(her.sum(), 1))

    def resid(x):
        f = np.clip((1 - a) * (1 + x[1] * np.cos(x[0] - cp)) / 2, 1e-6, 1 - 1e-6)
        return (ok - her * f) / np.sqrt(np.maximum(her * f * (1 - f), 1.0))
    r = least_squares(resid, [0.0, data["nominal"]["v0"]], bounds=([-np.pi, 0], [np.pi, 1]))
    try:
        sd = np.sqrt(np.diag(np.linalg.inv(r.jac.T @ r.jac)))
    except np.linalg.LinAlgError:
        sd = np.array([1.0, 1.0])
    return dict(theta=float(r.x[0]), v0=float(r.x[1]), eta=float(eta), s_theta=float(sd[0]),
                s_v0=float(sd[1]), s_eta=float(s_eta))


def link_calibration(data, rec, comps=None, attempts=40000, longatt=0):
    comps = np.linspace(-1.0, 1.0, 5) if comps is None else comps
    rec("link_test", alpha=0.2, comp=list(map(float, comps)), attempts=attempts, T_us=3.0)
    lk = fit_link(data, rec.recs)
    if longatt:
        rec("link_test", alpha=0.2, comp=[lk["theta"]], attempts=longatt, T_us=3.0)
        lk = fit_link(data, rec.recs)
    n, kinds = data["nominal"], {}
    z = lambda d, s, w: abs(d) > 3 * np.hypot(s, w)
    theta, v0, eta = 0.0, n["v0"], 1.0     # shrink to commissioning unless the test says changed
    if z(lk["theta"], lk["s_theta"], W_THETA):
        kinds["misalignment"] = {"rad": lk["theta"]}
    theta = lk["theta"]
    if lk["v0"] < n["v0"] and z(lk["v0"] - n["v0"], lk["s_v0"], W_V0):
        kinds["visibility_drop"] = {"factor": lk["v0"] / n["v0"]}
        v0 = lk["v0"]
    if lk["eta"] < 1 and z(lk["eta"] - 1, lk["s_eta"], W_ETA):
        kinds["efficiency_drop"] = {"factor": lk["eta"]}
        eta = lk["eta"]
    return dict(theta=theta, v0=v0, eta=eta), kinds


def coh(pl, shots):
    return float(np.clip((2 * pl / shots - 1) / CONTRAST, 1e-3, 1.0))
