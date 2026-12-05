"""A local simulated lab for entangle_interactive: develop a solution without the grader.
Licence: Apache-2.0.

LocalLab(data, seed, **changes) answers lab.measure(name, **params) like the grader's lab, with
the same catalogue, costs, budget, request rules and noise, on the link TASK.md describes: the
nominal link of `data`, or that link with listed changes passed as keyword arguments
(theta=rad, v_factor=factor, tau_factor=factor, eta=factor). It never simulates a change TASK.md
does not describe. It is stand-alone (the kit ships this file alone), so it carries its own copy
of the model TASK.md states; you may import decay, rate and best_policy.

    from local_lab import LocalLab, example_data
    data = example_data(seed=1)
    lab = LocalLab(data, seed=0, theta=0.5)
    out = solution.solve(data, lab)
    print(lab.spent, lab.utility(out["control"]))   # lab seconds used; share of the best rate
"""
import numpy as np

# ---- the model (TASK.md, "Model") ----
C_KM_US = 0.2           # light in fiber, km per us (n = 1.5)
T_SEQ = 6.0             # us per attempt besides T and the herald wait (assumption)
L_TEST = 2.0            # km, the lab's own link (design choice)
TARGETS = (10.0, 25.0, 50.0)   # km, the scored links (design choice)
ETA0 = 1e-2             # detection probability per node and attempt at zero length (assumption:
                        # a frequency-converted node; Humphreys et al. 2018 had about 4e-4)
LOSS_DB_KM = 0.2        # telecom fiber after conversion (assumption, standard SMF)
P1 = 0.5                # electron in |+-1> at the end of a failed attempt (Kalb et al. 2018)
CONTRAST = 0.9          # memory readout contrast (assumption)
F_TARGET = 0.75         # every delivered pair must reach this fidelity (design choice)
T_RANGE = (3.0, 100.0)  # us, repump-to-microwave wait (design choice; Kalb used 4 us)
ALPHA_RANGE = (0.02, 0.2)
K = 6
A_PERP_KHZ, LARMOR_KHZ, RESOLVE_LN = (10.0, 60.0), 431.0, 0.1
DW_KHZ, T2_S, TAU_US, V0 = (20.0, 200.0), (0.3, 1.0), (0.08, 0.15), (0.86, 0.92)
CALL_S, POINT_S, PREP_S, BUDGET_S, MAX_POINTS = 3.0, 0.05, 0.001, 110.0, 50
COMP_RANGE = (-np.pi, np.pi)
FLOOR = 0.1
KINDS = ('misalignment', 'visibility_drop', 'reset_slow', 'efficiency_drop')


def t_att(L, T):
    """Duration of one attempt (us): the sequence, the wait T and the herald's round trip."""
    return T_SEQ + T + L / C_KM_US


def herald_p(dev, L, a):
    return 2 * a * ETA0 * dev["eta"] * 10 ** (-LOSS_DB_KM * L / 20)


def visibility(dev, comp):
    """Single-photon interference visibility: V0 times the polarisation overlap (assumption)."""
    return dev["v0"] * np.cos(dev["theta"] - comp)


def fresh_fidelity(a, v):
    return (1 - a) * (1 + v) / 2


def decay(dev, k, T, L):
    """Per-attempt coherence factor of carbon k at wait T on a link of length L (arrays ok):
    stochastic electron reset (Kalb et al. 2018, arXiv:1802.05996, Eq. 2) times idle dephasing."""
    dw = dev["dw"][k]
    r = 1 - P1 * (1 - np.exp(-(dw * dev["tau_us"] * 1e-6) ** 2 / 2))
    return r * np.exp(-t_att(L, np.asarray(T)) * 1e-6 / dev["t2_s"][k])


def n_star(b, a, v):
    """Most attempts a stored pair can wait and still reach F_TARGET (both nodes decay)."""
    need = (2 * F_TARGET / (1 - np.asarray(a)) - 1) / v
    with np.errstate(divide="ignore", invalid="ignore"):
        n = np.floor(np.log(np.clip(need, 1e-300, None)) / (2 * np.log(b)))
    n = np.where(need <= 0, 10**7, n)
    return np.where(need >= 1, -1, np.clip(n, -1, 10**7))


def mean_capped(p, nc):
    """E[min(M, nc)] for M the attempts to two more successes (negative binomial, r = 2):
    the sum over j < nc of P(M > j) = q^j + j p q^(j - 1)."""
    q, n = 1 - p, np.asarray(nc, float)
    return (2 * (1 - q ** n) - n * p * q ** (n - 1)) / p


def p_within(p, nc):
    q, n = 1 - p, np.asarray(nc, float)
    return np.where(n >= 2, 1 - q ** n - n * p * q ** (n - 1), 0.0)


def rate(dev, L, a, T, carbons, nc, comp):
    """Good minus bad deliveries per second on `dev` for one target's policy."""
    p = herald_p(dev, L, a)
    v = visibility(dev, comp)
    if fresh_fidelity(a, v) < F_TARGET or nc < 2:
        return 0.0
    na, nb = (int(n_star(decay(dev, k, T, L), a, v)) for k in carbons)
    m = np.arange(2, int(nc) + 1)
    pm = (m - 1) * p ** 2 * (1 - p) ** (m - 2)
    ok = (m <= na) * np.clip(nb / (m - 1), 0, 1)
    good = (pm * ok).sum()
    attempts = 1 / p + mean_capped(p, nc)
    return float(1e6 * (2 * good - pm.sum()) / (attempts * t_att(L, T)))


def best_policy(dev, L, comp, Ts=None, pairs=None, alphas=None):
    """The best (alpha, T, carbons, cutoff) for one target under a device model: every pair of
    carbons on a T grid and an alpha grid with the largest cutoff that keeps every delivery
    good, then, at each pair's best T, every alpha and every cutoff by the rate itself (a longer
    cutoff can deliver more good than bad pairs)."""
    K = len(dev["dw"])
    Ts = np.arange(T_RANGE[0], T_RANGE[1] + 1e-9, 0.05) if Ts is None else np.asarray(Ts, float)
    alphas = np.linspace(0.02, 0.2, 37) if alphas is None else np.asarray(alphas, float)
    pairs = [(i, j) for i in range(K) for j in range(K) if i != j] if pairs is None else pairs
    v = visibility(dev, comp)
    A, TT = np.meshgrid(alphas, Ts)
    p = herald_p(dev, L, A)
    ns = {k: n_star(decay(dev, k, TT, L), A, v) for k in range(K)}
    ok_f = fresh_fidelity(A, v) >= F_TARGET
    best = (0.0, None)
    for i, j in pairs:
        nc = np.minimum(ns[i], ns[j] + 1)
        u = np.where(ok_f & (nc >= 2),
                     1e6 * p_within(p, nc) / ((1 / p + mean_capped(p, nc)) * t_att(L, TT)), 0.0)
        x = np.unravel_index(np.argmax(u), u.shape)
        if u[x] <= 0:
            continue
        T = float(TT[x])
        nsT = [n_star(decay(dev, k, T, L), alphas, v) for k in (i, j)]
        for a_i, a in enumerate(alphas):
            pa = float(herald_p(dev, L, a))
            if fresh_fidelity(a, v) < F_TARGET or nsT[0][a_i] < 2:
                continue
            m = np.arange(2, int(min(20000, max(50, 4 * nsT[0][a_i] + 10))) + 1)
            pm = (m - 1) * pa ** 2 * (1 - pa) ** (m - 2)
            ok = (m <= nsT[0][a_i]) * np.clip(nsT[1][a_i] / (m - 1), 0, 1)
            r = 1e6 * (2 * np.cumsum(pm * ok) - np.cumsum(pm)) / (
                (1 / pa + mean_capped(pa, m)) * t_att(L, T))
            y = int(np.argmax(r))
            if r[y] > best[0]:
                best = (float(r[y]), dict(alpha=float(a), T_us=T, carbons=[i, j],
                                          cutoff=int(m[y])))
    return best


# ---- the lab (TASK.md, "Lab") ----
def experiments():
    f = lambda lo, hi, lst=False: {"type": "float", "range": [lo, hi], "list": lst}
    i = lambda lo, hi: {"type": "int", "range": [lo, hi]}
    return {
        "link_test": {"params": {"alpha": f(*ALPHA_RANGE), "comp": f(*COMP_RANGE, True),
                                 "attempts": i(10**4, 10**6), "T_us": f(*T_RANGE)},
                      "cost_s": "CALL_S + points * (POINT_S + attempts * t_att(L_TEST, T_us))",
                      "returns": {"heralds": "per comp, heralded pairs",
                                  "passed": "per comp, heralded pairs that pass a Bell-state "
                                            "check (probability = the pair's fidelity)"}},
        "storage": {"params": {"carbon": i(0, K - 1), "n_attempts": f(0, 20000, True),
                               "T_us": f(*T_RANGE), "shots": i(10, 2000)},
                    "cost_s": "CALL_S + sum over points of shots * (PREP_S + n * t_att(L_TEST, T_us))",
                    "returns": {"plus": "per point, shots read +1 after storing a superposition "
                                        "in one node's carbon while the test link attempts n times"}},
        "idle": {"params": {"carbon": i(0, K - 1), "wait_ms": f(0, 2000, True),
                            "shots": i(10, 2000)},
                 "cost_s": "CALL_S + sum over points of shots * (PREP_S + wait)",
                 "returns": {"plus": "per point, shots read +1 after an idle wait (no attempts)"}}}


def check_params(cat, name, params):
    """Validate one request against the catalogue; return its parameters with every list
    broadcast to one common length (key "_n"). Raises ValueError (the request is refused)."""
    if name not in cat:
        raise ValueError(f"unknown experiment {name!r}; see data['experiments']")
    spec = cat[name]["params"]
    if not isinstance(params, dict) or set(params) != set(spec):
        raise ValueError(f"{name} takes exactly {sorted(spec)}")
    out, lens = {}, set()
    for k, s in spec.items():
        v = params[k]
        if s["type"] == "choice":
            if not isinstance(v, (str, int)) or isinstance(v, bool) or v not in s["values"]:
                raise ValueError(f"{k} must be one of {s['values']}")
            out[k] = v
            continue
        if s["type"] == "int":
            if isinstance(v, bool) or not isinstance(v, (int, float)) or float(v) != int(v) \
                    or not s["range"][0] <= int(v) <= s["range"][1]:
                raise ValueError(f"{k} must be an integer in {s['range']}")
            out[k] = int(v)
            continue
        a = np.atleast_1d(np.asarray(v, dtype=float))
        if a.ndim != 1 or a.size == 0 or a.size > MAX_POINTS or (a.size > 1 and not s.get("list")):
            raise ValueError(f"{k} must be a number" + (f" or a list of at most {MAX_POINTS}"
                                                         if s.get("list") else ""))
        if not np.all(np.isfinite(a)) or a.min() < s["range"][0] or a.max() > s["range"][1]:
            raise ValueError(f"{k} must lie in {s['range']}")
        out[k] = a if s.get("list") else float(a[0])
        if s.get("list"):
            lens.add(a.size)
    if len(lens - {1}) > 1:
        raise ValueError("list parameters must share one length")
    n = max(lens | {1})
    for k, s in spec.items():
        if s["type"] == "float" and s.get("list"):
            out[k] = np.broadcast_to(out[k], (n,)).copy()
    out["_n"] = n
    return out


def _cost(name, p):
    if name == "link_test":
        return CALL_S + p["_n"] * (POINT_S + p["attempts"] * t_att(L_TEST, p["T_us"]) * 1e-6)
    if name == "storage":
        n = np.round(p["n_attempts"])
        return CALL_S + float(np.sum(p["shots"] * (PREP_S + n * t_att(L_TEST, p["T_us"]) * 1e-6)))
    return CALL_S + float(np.sum(p["shots"] * (PREP_S + p["wait_ms"] * 1e-3)))


def _reply(dev, rng, name, p):
    """One reply of the stated model; the same noise as the grader's lab."""
    if name == "link_test":
        ph = herald_p(dev, L_TEST, p["alpha"])
        her = rng.binomial(p["attempts"], ph, p["_n"])
        fid = fresh_fidelity(p["alpha"], visibility(dev, np.asarray(p["comp"])))
        return {"heralds": her.tolist(), "passed": rng.binomial(her, fid).tolist()}
    k = p["carbon"]
    if name == "storage":
        n = np.round(p["n_attempts"])
        b = decay(dev, k, p["T_us"], L_TEST) ** n
    else:
        b = np.exp(-p["wait_ms"] * 1e-3 / dev["t2_s"][k])
    return {"plus": rng.binomial(p["shots"], (1 + CONTRAST * b) / 2).tolist()}


def draw_nominal(rng):
    """The commissioning link (assumption: twin nodes with identical registers). Each carbon's
    hyperfine coupling (A_par, A_perp) and the nuclear Larmor frequency give its precession
    shift dw in the electron's m_s = -1 state (Taminiau et al. 2012).
    The register is resolved: drawn again until every two shifts differ by RESOLVE_LN in log."""
    while True:
        a_par = np.sort(np.exp(rng.uniform(*np.log(DW_KHZ), K)))
        a_perp = rng.uniform(*A_PERP_KHZ, K)
        wm = np.hypot(LARMOR_KHZ + a_par, a_perp) - LARMOR_KHZ
        if np.min(np.diff(np.log(np.sort(wm)))) >= RESOLVE_LN:
            break
    return dict(dw=(2 * np.pi * 1e3 * wm).tolist(),
                a_par=a_par.tolist(), a_perp=a_perp.tolist(),
                t2_s=rng.uniform(*T2_S, K).tolist(),
                tau_us=float(rng.uniform(*TAU_US)), v0=float(rng.uniform(*V0)), eta=1.0, theta=0.0)


def best_control(dev):
    """Compensation set exactly, then the best policy per target on `dev` (stated model)."""
    targets, best = [], []
    for L in TARGETS:
        u, pol = best_policy(dev, L, dev["theta"])
        best.append(u)
        targets.append(dict(L_km=L, **pol) if pol else dict(L_km=L, alpha=0.1, T_us=3.0,
                                                           carbons=[0, 1], cutoff=2))
    return dict(comp=dev["theta"], targets=targets), best


def _data(nom, control):
    pub = dict(dw_khz=[w / (2 * np.pi * 1e3) for w in nom["dw"]], a_par_khz=list(nom["a_par"]),
               a_perp_khz=list(nom["a_perp"]), larmor_khz=LARMOR_KHZ, t2_s=list(nom["t2_s"]),
               tau_us=nom["tau_us"], v0=nom["v0"], theta=0.0, eta0=ETA0,
               loss_db_km=LOSS_DB_KM, t_seq_us=T_SEQ, c_km_us=C_KM_US, p1=P1,
               contrast=CONTRAST, f_target=F_TARGET, L_test_km=L_TEST,
               targets_km=list(TARGETS))
    return {"nominal": pub, "control": control, "budget_s": BUDGET_S,
            "experiments": experiments(),
            "lab": {"call_s": CALL_S, "point_s": POINT_S, "prep_s": PREP_S,
                    "max_points": MAX_POINTS, "budget_s": BUDGET_S},
            "ranges": {"alpha": list(ALPHA_RANGE), "T_us": list(T_RANGE),
                       "comp": list(COMP_RANGE), "cutoff": [2, 10**6]},
            "floor": FLOOR, "kinds": list(KINDS)}


class Refused(Exception):
    pass


def example_data(seed=0):
    """A data dict like the grader's, with a commissioning link drawn from TASK.md's ranges."""
    nom = draw_nominal(np.random.default_rng(seed))
    return dict(_data(nom, best_control(nom)[0]), tier="standard")


def _nominal_dev(data):
    n = data["nominal"]
    return dict(dw=[2 * np.pi * 1e3 * w for w in n["dw_khz"]], t2_s=list(n["t2_s"]),
                tau_us=n["tau_us"], v0=n["v0"], eta=1.0, theta=n["theta"])


class LocalLab:
    def __init__(self, data, seed=0, theta=0.0, v_factor=1.0, tau_factor=1.0, eta=1.0):
        d = _nominal_dev(data)
        self.dev = dict(d, theta=d["theta"] + theta, v0=d["v0"] * v_factor,
                        tau_us=d["tau_us"] * tau_factor, eta=eta)
        self.data, self.cat, self.rng = data, data["experiments"], np.random.default_rng(seed)
        self.budget, self.spent, self.left = data["budget_s"], 0.0, data["budget_s"]

    def measure(self, name, **params):
        p = check_params(self.cat, name, params)
        c = _cost(name, p)
        if self.spent + c > self.budget + 1e-9:
            raise Refused(f"over budget: needs {c:g}, {self.left:g} left")
        self.spent += c
        self.left = self.budget - self.spent
        return _reply(self.dev, self.rng, name, p)

    def utility(self, control):
        """Mean over the targets of the policy's delivery rate (good minus bad deliveries per
        second) as a share of the best policy's on this lab's link."""
        _, best = best_control(self.dev)
        out = [rate(self.dev, t["L_km"], t["alpha"], t["T_us"], t["carbons"], t["cutoff"],
                    control["comp"]) / b for t, b in zip(control["targets"], best)]
        return float(np.mean(out))
