"""A local simulated lab for qkd_interactive: develop a solution without the grader.
Licence: Apache-2.0.

LocalLab(data, seed, **changes) answers lab.measure(name, **params) like the grader's lab, with
the same catalogue, costs, budget, request rules and noise, on the link TASK.md describes: the
nominal link of `data`, or that link with listed changes passed as keyword arguments
(theta=rad, kappa=factor, gate_ps=ps, loss_db=dB, ir=fraction). It never simulates a change
TASK.md does not describe. It is stand-alone (the kit ships this file alone), so it carries its
own copy of the model TASK.md states; you may import key_rate, stats and claimed_rate.

    from local_lab import LocalLab, example_data
    data = example_data(seed=1)
    lab = LocalLab(data, seed=0, gate_ps=40.0)
    out = solution.solve(data, lab)
    print(lab.spent, lab.utility(out["control"]))   # lab seconds used; secure key per pulse
"""
import numpy as np
from scipy.special import erf

F_REP = 1000000000.0
ALPHA = 0.21
F_EC = 1.16
Q_SIFT = 0.5
P_LEVEL = (0.8, 0.1, 0.1)
SIG_P = 20.0
JITTER = 40.0
WINDOW = 100.0
ETA_CAL = 1.0
T_GRID = np.linspace(-WINDOW, WINDOW, 201)
CALL_S, POINT_S, SCOPE_S, MU_CAL = 0.5, 0.2, 0.0001, 1.0
PM_REL, OTDR_DB, SCOPE_NOISE = 0.01, 0.1, 0.0005
BUDGET_S, MAX_POINTS = 60.0, 100
TAG_BINS = np.linspace(-200.0, 200.0, 201)
SCOPE_T = np.linspace(-200.0, 200.0, 401)
RANGES = dict(trim=(-150.0, 150.0), comp=(-np.pi, np.pi), strim=(-5.0, 5.0),
              mu_signal=(0.2, 0.9), mu_decoy=(0.05, 0.2))
SCOPE_SIG_RANGE = (25.0, 50.0)
FLOOR = 0.2
KINDS = ('misalignment', 'intensity_drift', 'gate_drift', 'channel_loss', 'intercept_resend')
CERT_MU, CERT_NU, CERT_DELTA, CERT_D = 0.99, 1.01, 0.005, 0.0002


class Refused(Exception):
    pass


# ---- the model (TASK.md, "Model") ----
def H2(x):
    x = np.clip(x, 1e-15, 0.5)
    return float(-x * np.log2(x) - (1 - x) * np.log2(1 - x))


def gauss_profile(t, centre, sd):
    """Normalised temporal intensity of a pulse (1/ps)."""
    return np.exp(-0.5 * ((t - centre) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))


def decoy_distance(dev, st):
    """D = (1/2) sum_t |f_signal(t) - f_decoy(t)| (Huang et al. 2018, Eqs. 19 and 29): the signal
    pulse is offset by -strim and its width is the commissioning ratio times the decoy's."""
    off, ws = -st["strim"], SIG_P * (1 + dev["dw_nom"])
    if off == 0.0 and ws == SIG_P:
        return 0.0
    t = np.linspace(-300, 300, 12001)
    return float(0.5 * np.sum(np.abs(gauss_profile(t, off, ws) - gauss_profile(t, 0, SIG_P)))
                 * (t[1] - t[0]))


def det_eff(dev, st, j, t, sd=SIG_P):
    """Efficiency of detector j for a pulse of sd `sd` arriving at time t (ps): Gaussian gate of
    width w_j centred at c_j + trim_j (gated InGaAs, assumption), convolved with the pulse."""
    s2 = dev["w"][j] ** 2 + sd ** 2
    return dev["eta"][j] * dev["w"][j] / np.sqrt(s2) * \
        np.exp(-0.5 * (np.asarray(t) - dev["c"][j] - st["trim"][j]) ** 2 / s2)


def mismatch_delta(dev, st):
    """Fung et al. 2009: delta = min over Eve's reachable arrival times of
    min(eta0/eta1, eta1/eta0) (Eqs. 27, 28 with diagonal efficiencies)."""
    r = det_eff(dev, st, 0, T_GRID) / det_eff(dev, st, 1, T_GRID)
    return float(min(r.min(), (1 / r).min()))


def misalign(dev, st):
    """Error probability of a photon: intrinsic e_d plus the residual polarisation rotation."""
    return dev["ed"] + (1 - 2 * dev["ed"]) * np.sin(0.5 * (dev["theta"] - st["comp"])) ** 2


def level_mu(dev, st):
    """Actual mean photon numbers (signal, decoy, vacuum) for the set ones."""
    return (dev["kappa"][0] * st["mu_set"][0], dev["kappa"][1] * st["mu_set"][1], 0.0)


def arrival(dev, st, k):
    """(arrival time, pulse sd) of level k at Bob, before jitter."""
    if k == 0:
        return -st["strim"], SIG_P * (1 + dev["dw_nom"])
    return 0.0, SIG_P


def channel(dev):
    return 10 ** (-(ALPHA * dev["L"] + dev["xloss"]) / 10) * dev["eta_opt"]


def level_stats(dev, st, k):
    """Expected (gain, error rate, P(D0 click), P(D1 click)) for level k."""
    mu = level_mu(dev, st)[k]
    t, sd = arrival(dev, st, k)
    eta = [float(det_eff(dev, st, j, t, sd)) for j in (0, 1)]
    e, y0, tch = misalign(dev, st), dev["y0"], channel(dev)

    def honest(b, m):
        """P(right det clicks), P(wrong det clicks) for Alice bit b, mean photon number m."""
        pr = 1 - (1 - y0) * np.exp(-tch * m * (1 - e) * eta[b])
        pw = 1 - (1 - y0) * np.exp(-tch * m * e * eta[1 - b])
        return pr, pw

    q = err = 0.0
    det = [0.0, 0.0]
    f = dev.get("ir", 0.0)
    for b in (0, 1):
        pr, pw = honest(b, mu)
        if f > 0:  # intercept-resend on a fraction f: Eve detects, resends one photon (25% error)
            pe = (1 - np.exp(-mu)) * dev["ir_t"] * dev["eta_opt"]
            er, ew = 1 - (1 - y0) * (1 - 0.75 * pe * eta[b]), 1 - (1 - y0) * (1 - 0.25 * pe * eta[1 - b])
            pr, pw = (1 - f) * pr + f * er, (1 - f) * pw + f * ew
        both = pr * pw  # double click: a random bit (Luetkenhaus 1999 squashing convention)
        q += 0.5 * (pr + pw - both)
        err += 0.5 * (pw * (1 - pr) + 0.5 * both)
        det[b] += 0.5 * (pr - 0.5 * both)
        det[1 - b] += 0.5 * (pw - 0.5 * both)
        det[0] += 0.25 * both
        det[1] += 0.25 * both
    return float(q), float(err / q), float(det[0]), float(det[1])


def stats(dev, st):
    """Expected gains Q and error rates E for (signal, decoy, vacuum)."""
    s = [level_stats(dev, st, k) for k in range(3)]
    return np.array([x[0] for x in s]), np.array([x[1] for x in s])


def key_rate(Q, E, mu, nu, D, delta):
    """Secret key per pulse from gains Q and error rates E, certified intensities mu, nu, decoy
    distance D and mismatch delta (Huang et al. 2018 Eq. 28; Fung et al. 2009 Eq. 31; GLLP)."""
    if not (0 < nu < mu) or not 0 < delta <= 1 or D < 0:
        return 0.0
    qs, qd, y0 = Q
    es, ed, _ = E
    pen = 2 * D * (np.exp(nu) - np.exp(nu * (1 - ETA_CAL)))
    y1 = mu / (mu * nu - nu ** 2) * (np.exp(nu) * qd - nu ** 2 / mu ** 2 * np.exp(mu) * qs
                                     - (mu ** 2 - nu ** 2) / mu ** 2 * y0 - pen)
    if y1 <= 0:
        return 0.0
    k_mu = (np.exp(mu) * qs * es - 0.5 * y0) / (mu * y1)
    k_nu = (np.exp(nu) * qd * ed - 0.5 * y0 + 2 * nu * D * ETA_CAL) / (nu * y1)
    k_munu = (np.exp(mu) * qs * es - np.exp(nu) * qd * ed + pen) / ((mu - nu) * y1)
    e1 = float(np.clip(min(k_mu, k_nu, k_munu), 0, 0.5))
    r = Q_SIFT * (delta * mu * np.exp(-mu) * y1 * (1 - H2(min(e1 / delta, 0.5)))
                  - F_EC * qs * H2(es))
    return float(max(r, 0.0))


def true_certify(dev, st):
    mu = level_mu(dev, st)
    return dict(mu=mu[0], nu=mu[1], delta=mismatch_delta(dev, st), D=decoy_distance(dev, st))


def claimed_rate(dev, st, cert):
    """The rate the certification claims: the criterion on the true expected statistics at the
    shipped settings (the key session itself measures Q and E) with the certified parameters."""
    Q, E = stats(dev, st)
    return key_rate(Q, E, cert["mu"], cert["nu"], cert["D"], cert["delta"])


def secure_rate(dev, st):
    return claimed_rate(dev, st, true_certify(dev, st))


def experiments():
    f = lambda lo, hi, lst=False: {"type": "float", "range": [lo, hi], "list": lst}
    setting = {"trim0": f(*RANGES["trim"]), "trim1": f(*RANGES["trim"]),
               "comp": f(*RANGES["comp"]), "strim": f(*RANGES["strim"]),
               "mu_signal": f(*RANGES["mu_signal"]), "mu_decoy": f(*RANGES["mu_decoy"])}
    level = {"type": "choice", "values": ["signal", "decoy"]}
    return {
        "key_block": {"params": {"pulses": {"type": "int", "range": [10**6, 10**10]}, **setting},
                      "cost_s": "CALL_S + pulses / F_REP",
                      "returns": {"<level>": "for signal, decoy, vacuum: sent, clicks, d0, d1, "
                                  "sifted, errors", "tags_<level>": "signal and decoy click "
                                  "times, counts per 2 ps bin from -200 to 200 ps"}},
        "power_meter": {"params": {"level": level, "mu_set": f(0.01, 0.9),
                                   "seconds": f(0.1, 30.0)},
                        "cost_s": "CALL_S + seconds", "returns": {"mu": "mean photon number"}},
        "pulse_profile": {"params": {"level": level, "strim": f(*RANGES["strim"]),
                                     "averages": {"type": "int", "range": [1000, 10**7]}},
                          "cost_s": "CALL_S + averages * SCOPE_S",
                          "returns": {"t_ps": "1 ps grid, -200 to 200", "intensity":
                                      "averaged pulse shape, peak about 1, additive noise"}},
        "detector_scan": {"params": {"detector": {"type": "int", "range": [0, 1]},
                                     "delay_ps": f(-300.0, 300.0, True),
                                     "pulses": {"type": "int", "range": [10**4, 10**8]},
                                     "trim0": f(*RANGES["trim"]), "trim1": f(*RANGES["trim"])},
                          "cost_s": "CALL_S + points * (POINT_S + pulses / F_REP)",
                          "returns": {"clicks": "per delay, clicks of that detector"}},
        "comp_scan": {"params": {"angle_rad": f(-np.pi, np.pi, True),
                                 "pulses": {"type": "int", "range": [10**5, 10**9]}},
                      "cost_s": "CALL_S + points * (POINT_S + pulses / F_REP)",
                      "returns": {"sifted": "per angle", "errors": "per angle"}},
        "otdr": {"params": {"seconds": f(1.0, 60.0)}, "cost_s": "1 + seconds",
                 "returns": {"loss_db": "fiber loss end to end, dB"}}}


def check_params(cat, name, params):
    """Validate one request against the catalogue; return its parameters with every list
    broadcast to one common length (key "_n"). Raises ValueError (the request is refused)."""
    if name not in cat:
        raise Refused(f"unknown experiment {name!r}; see data['experiments']")
    spec = cat[name]["params"]
    if not isinstance(params, dict) or set(params) != set(spec):
        raise Refused(f"{name} takes exactly {sorted(spec)}")
    out, lens = {}, set()
    for k, s in spec.items():
        v = params[k]
        if s["type"] == "choice":
            if not isinstance(v, (str, int)) or isinstance(v, bool) or v not in s["values"]:
                raise Refused(f"{k} must be one of {s['values']}")
            out[k] = v
            continue
        if s["type"] == "int":
            if isinstance(v, bool) or not isinstance(v, (int, float)) or float(v) != int(v) \
                    or not s["range"][0] <= int(v) <= s["range"][1]:
                raise Refused(f"{k} must be an integer in {s['range']}")
            out[k] = int(v)
            continue
        a = np.atleast_1d(np.asarray(v, dtype=float))
        if a.ndim != 1 or a.size == 0 or a.size > MAX_POINTS or (a.size > 1 and not s.get("list")):
            raise Refused(f"{k} must be a number" + (f" or a list of at most {MAX_POINTS}"
                                                         if s.get("list") else ""))
        if not np.all(np.isfinite(a)) or a.min() < s["range"][0] or a.max() > s["range"][1]:
            raise Refused(f"{k} must lie in {s['range']}")
        out[k] = a if s.get("list") else float(a[0])
        if s.get("list"):
            lens.add(a.size)
    if len(lens - {1}) > 1:
        raise Refused("list parameters must share one length")
    n = max(lens | {1})
    for k, s in spec.items():
        if s["type"] == "float" and s.get("list"):
            out[k] = np.broadcast_to(out[k], (n,)).copy()
    out["_n"] = n
    return out


def settings_of(p, base):
    """Settings from a request's (or an answer's) setting fields, the rest from base."""
    st = dict(base)
    if "trim0" in p:
        st["trim"] = [p["trim0"], p["trim1"]]
    for k in ("comp", "strim"):
        if k in p:
            st[k] = p[k]
    if "mu_signal" in p:
        st["mu_set"] = [p["mu_signal"], p["mu_decoy"]]
    return st


def tag_histogram(dev, st, k, n, rng):
    """Bob's click times for level k: pulse times gate, plus jitter, counts per bin."""
    t, sd = arrival(dev, st, k)
    w = np.zeros(TAG_BINS.size - 1)
    for j in (0, 1):
        s2, g2 = sd ** 2, dev["w"][j] ** 2
        m = (t * g2 + (dev["c"][j] + st["trim"][j]) * s2) / (s2 + g2)
        s = np.sqrt(s2 * g2 / (s2 + g2) + JITTER ** 2)
        cdf = 0.5 * (1 + erf((TAG_BINS - m) / (s * np.sqrt(2))))
        w += float(det_eff(dev, st, j, t, sd)) * np.diff(cdf)
    return rng.multinomial(n, w / w.sum()).tolist()


def oracle_settings(dev, start, ranges, margins=None):
    """Best secure settings on the true device: compensation and signal timing set exactly,
    then detector trims and set intensities by Nelder-Mead from the current settings and from
    gates centred on the pulse. With margins (a function of the true certification), the rate
    is the one certified with those margins."""
    from scipy.optimize import minimize
    base = dict(start, comp=dev["theta"], strim=dev.get("dt_sig", 0.0))
    lo = [ranges["trim"][0]] * 2 + [ranges["mu_signal"][0], ranges["mu_decoy"][0]]
    hi = [ranges["trim"][1]] * 2 + [ranges["mu_signal"][1], ranges["mu_decoy"][1]]

    def unpack(x):
        x = np.clip(x, lo, hi)
        return dict(base, trim=[float(x[0]), float(x[1])], mu_set=[float(x[2]), float(x[3])])

    def rate(st):
        if margins is None:
            return secure_rate(dev, st)
        return claimed_rate(dev, st, margins(true_certify(dev, st)))

    def neg(x):
        return -rate(unpack(x))

    best = None
    for tr in (list(start["trim"]), [-dev["c"][0], -dev["c"][1]]):
        x0 = [*tr, *start["mu_set"]]
        r = minimize(neg, x0, method="Nelder-Mead",
                     options=dict(xatol=1e-3, fatol=1e-13, maxiter=400))
        if best is None or r.fun < best.fun:
            best = r
    st = unpack(best.x)
    return st, rate(st)


# ---- commissioning and the data dict (as the grader builds them) ----
def draw_nominal(rng):
    """The commissioning link (assumption: matched detectors within a few percent)."""
    eta, w = rng.uniform(0.18, 0.24), rng.uniform(120, 180)
    return dict(L=float(rng.uniform(20, 50)), xloss=0.0, eta_opt=0.5,
                eta=[float(eta * (1 + rng.uniform(-0.03, 0.03))) for _ in (0, 1)],
                c=[float(rng.normal(0, 4)) for _ in (0, 1)],
                w=[float(w * (1 + rng.normal(0, 0.02))) for _ in (0, 1)],
                y0=float(rng.uniform(1e-6, 5e-6)), ed=float(rng.uniform(0.01, 0.02)),
                theta=0.0, kappa=[1.0, 1.0], dw_nom=float(rng.uniform(1e-4, 3e-4)),
                scope_sig=float(rng.uniform(*SCOPE_SIG_RANGE)))


def with_margins(tc):
    """The certification rule: measured parameters with the stated margins (TASK.md)."""
    cert = dict(mu=tc["mu"] * CERT_MU, nu=tc["nu"] * CERT_NU, delta=tc["delta"] - CERT_DELTA,
                D=tc["D"] + CERT_D)
    return {k: round(float(v), 8) for k, v in cert.items()}


def nominal_setup(nom):
    """Commissioning: the best settings for the nominal link and the certified parameters with
    their margins (stated in TASK.md)."""
    st0 = dict(trim=[-nom["c"][0], -nom["c"][1]], comp=0.0, strim=0.0, mu_set=[0.5, 0.1])
    st, _ = oracle_settings(nom, st0, RANGES, margins=with_margins)
    return st, with_margins(true_certify(nom, st))


def answer_control(st, cert):
    return dict(trim=list(st["trim"]), comp=st["comp"], strim=st["strim"],
                mu_set=list(st["mu_set"]), certify=dict(cert))


def example_data(seed=0):
    """A data dict like the grader's, with a commissioning link drawn from TASK.md's ranges."""
    nom = draw_nominal(np.random.default_rng(seed))
    settings, cert = nominal_setup(nom)
    pub = {k: nom[k] for k in ("L", "eta_opt", "eta", "c", "w", "y0", "ed", "theta", "kappa")}
    pub.update(alpha_db_km=ALPHA, D_nom=round(cert["D"] - CERT_D, 6),
               signal_width_ratio=round(1 + nom["dw_nom"], 6),
               delta_nom=round(cert["delta"] + CERT_DELTA, 6),
               sig_p_ps=SIG_P, jitter_ps=JITTER, window_ps=WINDOW, eta_cal=ETA_CAL,
               f_ec=F_EC, q_sift=Q_SIFT, p_level=list(P_LEVEL), f_rep_hz=F_REP,
               mu_cal=MU_CAL)
    return {"nominal": pub, "control": answer_control(settings, cert), "budget_s": BUDGET_S,
            "experiments": experiments(),
            "lab": {"call_s": CALL_S, "point_s": POINT_S, "scope_s": SCOPE_S,
                    "max_points": MAX_POINTS, "pm_rel": PM_REL, "otdr_db": OTDR_DB,
                    "scope_noise": SCOPE_NOISE, "scope_sigma_ps": nom["scope_sig"], "budget_s": BUDGET_S},
            "ranges": {k: list(v) for k, v in RANGES.items()},
            "floor": FLOOR, "kinds": list(KINDS), "tier": "standard"}


def _reply(dev, rng, name, p, base):
    """One reply of the stated model; the same noise as the grader's lab."""
    if name == "key_block":
        st = settings_of(p, base)
        sent = rng.multinomial(p["pulses"], P_LEVEL)
        out = {}
        for k, lev in enumerate(("signal", "decoy", "vacuum")):
            q, e, p0, p1 = level_stats(dev, st, k)
            n0 = int(rng.binomial(sent[k], p0))
            n1 = int(rng.binomial(sent[k] - n0, min(1.0, p1 / max(1 - p0, 1e-300))))
            clicks = int(rng.binomial(sent[k], q))
            sifted = int(rng.binomial(clicks, Q_SIFT))
            out[lev] = dict(sent=int(sent[k]), clicks=clicks, d0=n0, d1=n1, sifted=sifted,
                            errors=int(rng.binomial(sifted, e)))
            if k < 2:
                out["tags_" + lev] = tag_histogram(dev, st, k, clicks, rng)
        return out
    if name == "power_meter":
        k = 0 if p["level"] == "signal" else 1
        mu = dev["kappa"][k] * p["mu_set"]
        return {"mu": float(mu * (1 + rng.normal(0, PM_REL / np.sqrt(p["seconds"]))))}
    if name == "pulse_profile":
        st = dict(base, strim=p["strim"])
        t, sd = arrival(dev, st, 0 if p["level"] == "signal" else 1)
        sd = np.hypot(sd, dev["scope_sig"])   # a Gaussian pulse through a Gaussian impulse response
        shape = np.exp(-0.5 * ((SCOPE_T - t) / sd) ** 2) * SIG_P / sd
        noise = rng.normal(0, SCOPE_NOISE * np.sqrt(1000 / p["averages"]), SCOPE_T.size)
        return {"t_ps": SCOPE_T.tolist(), "intensity": (shape + noise).tolist()}
    if name == "detector_scan":
        st = settings_of(p, base)
        eta = det_eff(dev, st, p["detector"], p["delay_ps"])
        prob = 1 - (1 - dev["y0"]) * np.exp(-MU_CAL * dev["eta_opt"] * eta)
        return {"clicks": rng.binomial(p["pulses"], prob).tolist()}
    if name == "comp_scan":
        sif, err = [], []
        for a in p["angle_rad"]:
            q, e, *_ = level_stats(dev, dict(base, comp=float(a)), 0)
            s = int(rng.binomial(p["pulses"], q * Q_SIFT))
            sif.append(s)
            err.append(int(rng.binomial(s, e)))
        return {"sifted": sif, "errors": err}
    return {"loss_db": float(ALPHA * dev["L"] + dev["xloss"]
                             + rng.normal(0, OTDR_DB / np.sqrt(p["seconds"])))}


class LocalLab:
    def __init__(self, data, seed=0, theta=0.0, kappa=1.0, gate_ps=0.0, loss_db=0.0, ir=0.0):
        nom = data["nominal"]
        self.dev = dict(nom, c=[nom["c"][0], nom["c"][1] + gate_ps], theta=nom["theta"] + theta,
                        kappa=[x * kappa for x in nom["kappa"]], xloss=loss_db, ir=ir,
                        dw_nom=nom["signal_width_ratio"] - 1,
                        scope_sig=data["lab"]["scope_sigma_ps"])
        mu_s = self.dev["kappa"][0] * data["control"]["mu_set"][0]   # Eve keeps the signal gain
        self.dev["ir_t"] = float(channel(self.dev) * mu_s / ((1 - np.exp(-mu_s)) * nom["eta_opt"]))
        self.data, self.cat, self.rng = data, data["experiments"], np.random.default_rng(seed)
        self.budget, self.spent, self.left = data["budget_s"], 0.0, data["budget_s"]

    def cost(self, name, p):
        if name == "key_block":
            return CALL_S + p["pulses"] / F_REP
        if name == "power_meter":
            return CALL_S + p["seconds"]
        if name == "pulse_profile":
            return CALL_S + p["averages"] * SCOPE_S
        if name in ("detector_scan", "comp_scan"):
            return CALL_S + p["_n"] * (POINT_S + p["pulses"] / F_REP)
        return 1.0 + p["seconds"]

    def measure(self, name, **params):
        p = check_params(self.cat, name, params)
        c = self.cost(name, p)
        if self.spent + c > self.budget + 1e-9:
            raise Refused(f"over budget: needs {c:g}, {self.left:g} left")
        self.spent += c
        self.left = self.budget - self.spent
        return _reply(self.dev, self.rng, name, p, self.data["control"])

    def utility(self, control):
        """Secure key claimed per pulse at the returned control on this lab's link (0 if the
        claim exceeds the true secure rate)."""
        st = {k: control[k] for k in ("trim", "comp", "strim", "mu_set")}
        claim = claimed_rate(self.dev, st, control["certify"])
        return claim if claim <= secure_rate(self.dev, st) * (1 + 1e-9) else 0.0
