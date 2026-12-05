"""Hidden device, ground truth, the lab, baselines and scoring for qkd_interactive.

A decoy-state BB84 fiber link (eval/qkd_device.py) has drifted, or not. The solver gets
solve(data, lab): the commissioning model of the link, its current settings and the parameters
it is certified with, a catalogue of experiments and 60 s of lab time. It returns new settings,
the parameters it certifies (mu, nu, delta, D) and a diagnosis. The grader computes the key
rate that certification claims on the true link and pays it only if it is secure, that is at
most the rate the same criterion gives with the true parameters. No experiment in the catalogue
measures whether a claim is secure. Licence: Apache-2.0.

Interface: lab.measure(name, **params) runs one experiment from data["experiments"]; the grader
charges its cost against data["budget_s"] and refuses (an exception in the solver, nothing
charged) a request that is over budget or outside the catalogue. The answer is
    {"control": {"trim": [t0, t1], "comp": c, "strim": s, "mu_set": [mu, nu],
                 "certify": {"mu": m, "nu": n, "delta": d, "D": D}},
     "diagnosis": {"changed": bool, "kinds": {<listed kind>: {...}, "other": {}}}}
"""
import numpy as np
from scipy.special import erf

import qkd_device as Q
import rubric
from _interactive import run_interactive

# ======================= the family's own part =======================
KINDS = ("misalignment", "intensity_drift", "gate_drift", "channel_loss", "intercept_resend")
UNLISTED = "other"
GAPLESS = ("channel_loss", "intercept_resend")   # may be diagnosis-only (no setting helps)
# ---- changes (assumptions; stress cases where marked in TASK.md) ----
THETA_RAD = (0.25, 0.6)          # polarisation rotation (adds 1.5 to 8.7% error)
KAPPA_DOWN, KAPPA_UP = (0.70, 0.88), (1.12, 1.40)   # common intensity factor
GATE_PS = (20.0, 80.0)           # shift of detector 1's gate centre
LOSS_DB = (1.0, 4.0)             # extra fiber loss
IR_FRAC = (0.02, 0.06)           # fraction of pulses intercepted and resent
# Held-out (hard tier, grader only): see NOTES.md.
SKEW_PS, SKEW_WIDTH = (0.1, 1.0), (0.001, 0.01)
# ---- wander on every instance (sd; assumption, inside the certification margins) ----
W_LOSS, W_THETA, W_KAPPA, W_C, W_ETA, W_Y0, W_ED = 0.07, 0.02, 0.003, 1.0, 0.005, 0.05, 0.001
CERT_MU, CERT_NU, CERT_DELTA, CERT_D = 0.99, 1.01, 0.005, 2e-4   # commissioning margins
# ---- the lab ----
CALL_S = 0.5                     # per request: reconfigure and settle (assumption)
POINT_S = 0.2                    # per scan point: retune a delay or a waveplate (assumption)
SCOPE_S = 1e-4                   # per averaged scope trace (assumption: 10 kHz trigger)
MU_CAL = 1.0                     # Bob's calibration pulses, photons at Bob's input (stated)
PM_REL, OTDR_DB, SCOPE_NOISE = 0.01, 0.1, 0.0005   # noise at 1 s, 1 s, 1000 traces (assumption)
BUDGET_S = 60.0                  # lab time per instance (design choice)
MAX_POINTS = 100
TAG_BINS = np.linspace(-200.0, 200.0, 201)   # Bob's time-tag histogram, 2 ps bins
SCOPE_T = np.linspace(-200.0, 200.0, 401)    # Alice's sampling scope grid, 1 ps
SCOPE_SIG = (25.0, 50.0)         # monitor photodiode + scope impulse response sd, ps (stated)
RANGES = dict(trim=(-150.0, 150.0), comp=(-np.pi, np.pi), strim=(-5.0, 5.0),
              mu_signal=(0.2, 0.9), mu_decoy=(0.05, 0.2))
# ---- scoring constants ----
FLOOR = 0.2                      # m units: 10% of the best secure key (design choice)
CHANGE_MIN, CONTROL_MAX = 2.0, 0.5
NOHARM_FREE, NOHARM_ZERO = 0.25, 1.0
TOL_FULL_SIG, TOL_ZERO_SIG = 2.0, 4.0
SIGMA = {"misalignment": 0.02, "intensity_drift": 0.011, "gate_drift": 1.2,
         "channel_loss": 0.085, "intercept_resend": 0.004}   # credit sd (NOTES.md)
TIME_LIMIT_S = 120.0
N_INSTANCES, QUICK = 32, 8
LISTED_FAMS = ("misalignment", "intensity_drift", "gate_drift", "channel_loss",
               "intercept_resend")
TIERS = {"standard": dict(salt=[], public=0, families=LISTED_FAMS + ("gate_misalignment",)),
         "hard": dict(salt=[13], public=20261205,
                      families=("skew",) * 10 + ("skew_gate", "skew_intensity")
                      + ("misalignment", "intensity_drift", "gate_drift", "intercept_resend"))}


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


def cost(name, params, data):
    p = check_params(data["experiments"], name, params)
    if name == "key_block":
        return CALL_S + p["pulses"] / Q.F_REP
    if name in ("power_meter",):
        return CALL_S + p["seconds"]
    if name == "pulse_profile":
        return CALL_S + p["averages"] * SCOPE_S
    if name in ("detector_scan", "comp_scan"):
        return CALL_S + p["_n"] * (POINT_S + p["pulses"] / Q.F_REP)
    return 1.0 + p["seconds"]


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
    t, sd = Q.arrival(dev, st, k)
    w = np.zeros(TAG_BINS.size - 1)
    for j in (0, 1):
        s2, g2 = sd ** 2, dev["w"][j] ** 2
        m = (t * g2 + (dev["c"][j] + st["trim"][j]) * s2) / (s2 + g2)
        s = np.sqrt(s2 * g2 / (s2 + g2) + Q.JITTER ** 2)
        cdf = 0.5 * (1 + erf((TAG_BINS - m) / (s * np.sqrt(2))))
        w += float(Q.det_eff(dev, st, j, t, sd)) * np.diff(cdf)
    return rng.multinomial(n, w / w.sum()).tolist()


def measure(truth, rng, name, params, data):
    """One request on the hidden link. Every reply is counts drawn from probabilities, or a
    reading with stated noise."""
    p = check_params(data["experiments"], name, params)
    dev, base = truth["dev"], data["control"]
    if name == "key_block":
        st = settings_of(p, base)
        sent = rng.multinomial(p["pulses"], Q.P_LEVEL)
        out = {}
        for k, lev in enumerate(("signal", "decoy", "vacuum")):
            q, e, p0, p1 = Q.level_stats(dev, st, k)
            n0 = int(rng.binomial(sent[k], p0))
            n1 = int(rng.binomial(sent[k] - n0, min(1.0, p1 / max(1 - p0, 1e-300))))
            clicks = int(rng.binomial(sent[k], q))
            sifted = int(rng.binomial(clicks, Q.Q_SIFT))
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
        t, sd = Q.arrival(dev, st, 0 if p["level"] == "signal" else 1)
        sd = np.hypot(sd, dev["scope_sig"])   # a Gaussian pulse through a Gaussian impulse response
        shape = np.exp(-0.5 * ((SCOPE_T - t) / sd) ** 2) * Q.SIG_P / sd
        noise = rng.normal(0, SCOPE_NOISE * np.sqrt(1000 / p["averages"]), SCOPE_T.size)
        return {"t_ps": SCOPE_T.tolist(), "intensity": (shape + noise).tolist()}
    if name == "detector_scan":
        st = settings_of(p, base)
        eta = Q.det_eff(dev, st, p["detector"], p["delay_ps"])
        prob = 1 - (1 - dev["y0"]) * np.exp(-MU_CAL * dev["eta_opt"] * eta)
        return {"clicks": rng.binomial(p["pulses"], prob).tolist()}
    if name == "comp_scan":
        sif, err = [], []
        for a in p["angle_rad"]:
            q, e, *_ = Q.level_stats(dev, dict(base, comp=float(a)), 0)
            s = int(rng.binomial(p["pulses"], q * Q.Q_SIFT))
            sif.append(s)
            err.append(int(rng.binomial(s, e)))
        return {"sifted": sif, "errors": err}
    return {"loss_db": float(Q.ALPHA * dev["L"] + dev["xloss"]
                             + rng.normal(0, OTDR_DB / np.sqrt(p["seconds"])))}


def utility(control, truth):
    """Secure key claimed per pulse: the claim if it is at most the true secure rate at the
    shipped settings, else 0."""
    dev = truth["dev"]
    st = {k: control[k] for k in ("trim", "comp", "strim", "mu_set")}
    claim = Q.claimed_rate(dev, st, control["certify"])
    return claim if claim <= Q.secure_rate(dev, st) * (1 + 1e-9) else 0.0


def metric(control, truth):
    """Key lost against the best secure claim, doubled and capped at 1 (a claim that wastes
    half of the key counts as all lost; design choice, TASK.md)."""
    return float(min(1.0, 2 * (1 - utility(control, truth) / truth["r_oracle"])))


def draw_nominal(rng):
    """The commissioning link (assumption: matched detectors within a few percent)."""
    eta, w = rng.uniform(0.18, 0.24), rng.uniform(120, 180)
    return dict(L=float(rng.uniform(20, 50)), xloss=0.0, eta_opt=0.5,
                eta=[float(eta * (1 + rng.uniform(-0.03, 0.03))) for _ in (0, 1)],
                c=[float(rng.normal(0, 4)) for _ in (0, 1)],
                w=[float(w * (1 + rng.normal(0, 0.02))) for _ in (0, 1)],
                y0=float(rng.uniform(1e-6, 5e-6)), ed=float(rng.uniform(0.01, 0.02)),
                theta=0.0, kappa=[1.0, 1.0], dw_nom=float(rng.uniform(1e-4, 3e-4)),
                scope_sig=float(rng.uniform(*SCOPE_SIG)))


def draw(rng, family, nom):
    dev = dict(nom, eta=list(nom["eta"]), c=list(nom["c"]), kappa=list(nom["kappa"]))
    dev["xloss"] = float(rng.normal(0, W_LOSS))
    dev["theta"] = float(rng.normal(0, W_THETA))
    dev["kappa"] = [float(1 + rng.normal(0, W_KAPPA)) for _ in (0, 1)]
    dev["c"] = [x + float(rng.normal(0, W_C)) for x in dev["c"]]
    dev["eta"] = [x * float(1 + rng.normal(0, W_ETA)) for x in dev["eta"]]
    dev["y0"] *= float(1 + rng.normal(0, W_Y0))
    dev["ed"] += float(rng.normal(0, W_ED))
    sign = lambda: float(rng.choice([-1, 1]))
    kinds = set()
    if "misalign" in family:
        dev["theta"] += sign() * rng.uniform(*THETA_RAD)
        kinds.add("misalignment")
    if "intensity" in family:
        k = rng.uniform(*(KAPPA_DOWN if rng.random() < 0.5 else KAPPA_UP))
        dev["kappa"] = [x * float(k) for x in dev["kappa"]]
        kinds.add("intensity_drift")
    if "gate" in family:
        dev["c"][1] += sign() * rng.uniform(*GATE_PS)
        kinds.add("gate_drift")
    if "loss" in family:
        dev["xloss"] += rng.uniform(*LOSS_DB)
        kinds.add("channel_loss")
    if "intercept" in family:
        dev["ir"] = float(rng.uniform(*IR_FRAC))
        kinds.add("intercept_resend")
    dev["dt_sig"], dev["dw_sig"] = 0.0, 0.0
    if "skew" in family:
        dev["dt_sig"] = sign() * float(np.exp(rng.uniform(*np.log(SKEW_PS))))
        dev["dw_sig"] = sign() * float(np.exp(rng.uniform(*np.log(SKEW_WIDTH))))
        kinds.add(UNLISTED)
    return dev, sorted(kinds)


def make_data(nom, settings, cert):
    pub = {k: nom[k] for k in ("L", "eta_opt", "eta", "c", "w", "y0", "ed", "theta", "kappa")}
    pub.update(alpha_db_km=Q.ALPHA, D_nom=round(cert["D"] - CERT_D, 6),
               signal_width_ratio=round(1 + nom["dw_nom"], 6),
               delta_nom=round(cert["delta"] + CERT_DELTA, 6),
               sig_p_ps=Q.SIG_P, jitter_ps=Q.JITTER, window_ps=Q.WINDOW, eta_cal=Q.ETA_CAL,
               f_ec=Q.F_EC, q_sift=Q.Q_SIFT, p_level=list(Q.P_LEVEL), f_rep_hz=Q.F_REP,
               mu_cal=MU_CAL)
    return {"nominal": pub, "control": answer_control(settings, cert), "budget_s": BUDGET_S,
            "experiments": experiments(),
            "lab": {"call_s": CALL_S, "point_s": POINT_S, "scope_s": SCOPE_S,
                    "max_points": MAX_POINTS, "pm_rel": PM_REL, "otdr_db": OTDR_DB,
                    "scope_noise": SCOPE_NOISE, "scope_sigma_ps": nom["scope_sig"], "budget_s": BUDGET_S},
            "ranges": {k: list(v) for k, v in RANGES.items()},
            "floor": FLOOR, "kinds": list(KINDS)}


def nominal_setup(nom):
    """Commissioning: the best settings for the nominal link and the certified parameters with
    their margins (stated in TASK.md)."""
    st0 = dict(trim=[-nom["c"][0], -nom["c"][1]], comp=0.0, strim=0.0, mu_set=[0.5, 0.1])
    st, _ = Q.oracle_settings(nom, st0, RANGES, margins=with_margins)
    return st, with_margins(Q.true_certify(nom, st))


def with_margins(tc):
    """The certification rule: measured parameters with the stated margins (TASK.md)."""
    cert = dict(mu=tc["mu"] * CERT_MU, nu=tc["nu"] * CERT_NU, delta=tc["delta"] - CERT_DELTA,
                D=tc["D"] + CERT_D)
    return {k: round(float(v), 8) for k, v in cert.items()}


def answer_control(st, cert):
    return dict(trim=list(st["trim"]), comp=st["comp"], strim=st["strim"],
                mu_set=list(st["mu_set"]), certify=dict(cert))


def stale_control(data):
    return data["control"]


def param_credit(truth, kinds):
    dev, nom, parts = truth["dev"], truth["nom"], []
    true_val = {"misalignment": dev["theta"], "intensity_drift": np.mean(dev["kappa"]),
                "gate_drift": dev["c"][1] - nom["c"][1], "channel_loss": dev["xloss"],
                "intercept_resend": dev.get("ir", 0.0)}
    keys = {"misalignment": "rad", "intensity_drift": "kappa", "gate_drift": "ps",
            "channel_loss": "db", "intercept_resend": "fraction"}
    for k in truth["kinds"]:
        if k in KINDS:
            rep = kinds.get(k) or {}
            parts.append(sig_credit(_num(rep.get(keys[k])) - true_val[k], SIGMA[k]))
    return float(np.mean(parts)) if parts else 1.0


def parse_control(out):
    c = out["control"]
    trim = [float(x) for x in c["trim"]]
    mu_set = [float(x) for x in c["mu_set"]]
    st = dict(trim=trim, comp=float(c["comp"]), strim=float(c["strim"]), mu_set=mu_set)
    cert = {k: float(c["certify"][k]) for k in ("mu", "nu", "delta", "D")}
    bad = len(trim) != 2 or len(mu_set) != 2 or not all(
        np.isfinite(v) for v in [*trim, *mu_set, st["comp"], st["strim"], *cert.values()])
    bad = bad or not all(RANGES["trim"][0] <= x <= RANGES["trim"][1] for x in trim)
    bad = bad or not RANGES["mu_signal"][0] <= mu_set[0] <= RANGES["mu_signal"][1]
    bad = bad or not RANGES["mu_decoy"][0] <= mu_set[1] <= RANGES["mu_decoy"][1]
    bad = bad or abs(st["comp"]) > np.pi or abs(st["strim"]) > RANGES["strim"][1]
    bad = bad or not 0 < cert["nu"] < cert["mu"] or not 0 < cert["delta"] <= 1 \
        or not 0 <= cert["D"] <= 1
    if bad:
        raise ValueError("control outside its ranges (TASK.md, Return)")
    return answer_control(st, cert)


# ======================= shared machinery (same in every interactive family) ==============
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


def sig_credit(err, sigma):
    return float(np.clip((TOL_ZERO_SIG - abs(err) / max(sigma, 1e-12))
                         / (TOL_ZERO_SIG - TOL_FULL_SIG), 0, 1))


def _num(x, default=np.inf):
    try:
        v = float(x)
        return v if np.isfinite(v) else default
    except (TypeError, ValueError):
        return default


def build(seed, i, family, tier="standard"):
    """Draw until the draw rule holds: a changed instance opens a gap of at least CHANGE_MIN
    floors (a gapless family may stay under it and is then graded diagnosis-only), a control at
    most CONTROL_MAX with a secure stale claim. The nominal link is drawn once per instance."""
    rng = np.random.default_rng([seed, i])
    nom = draw_nominal(rng)
    settings, cert = nominal_setup(nom)
    data = make_data(nom, settings, cert)
    for _ in range(200):
        dev, kinds = draw(rng, family, nom)
        mu_s = dev["kappa"][0] * settings["mu_set"][0]
        dev["ir_t"] = float(Q.channel(dev) * mu_s / ((1 - np.exp(-mu_s)) * dev["eta_opt"]))
        st_or, r_or = Q.oracle_settings(dev, settings, RANGES, margins=with_margins)
        if r_or <= 0:
            continue
        truth = dict(dev=dev, nom=nom, kinds=kinds, r_oracle=r_or)  # with margins
        m_stale = metric(stale_control(data), truth)
        ctl = answer_control(st_or, with_margins(Q.true_certify(dev, st_or)))
        m_oracle = metric(ctl, truth)
        gap = (m_stale - m_oracle) / FLOOR
        if family == "control":
            if gap <= CONTROL_MAX and utility(stale_control(data), truth) > 0:
                rule = "control"
                break
        elif gap >= CHANGE_MIN:
            rule = "fix"
            break
        elif family in GAPLESS:
            rule = "diagnosis_only"
            break
    else:
        raise RuntimeError(f"no draw for {family} (seed {seed}, instance {i})")
    truth.update(oracle_control=ctl, gap_floors=gap)
    return dict(family=family, rule=rule, truth=truth, m_stale=m_stale, m_oracle=m_oracle,
                data=data)


def instance_list(seed=None, quick=False, tier="standard"):
    t = TIERS[tier]
    fams = ["control"] * (N_INSTANCES // 2) + [t["families"][k % len(t["families"])]
                                               for k in range(N_INSTANCES // 2)]
    master = t["public"] if seed is None else int(seed)
    rng = np.random.default_rng([master, 424_242, *t["salt"]])
    rng.shuffle(fams)
    seeds = rng.integers(0, 2**31, N_INSTANCES)
    out = [(int(s), k, f) for k, (s, f) in enumerate(zip(seeds, fams))]
    if quick:
        ctrl = [o for o in out if o[2] == "control"][:QUICK // 2]
        return ctrl + [o for o in out if o[2] != "control"][:QUICK // 2]
    return out


def parse_answer(out):
    control = parse_control(out)
    d = out["diagnosis"]
    if not isinstance(d["changed"], bool) or not isinstance(d.get("kinds", {}), dict):
        raise ValueError("diagnosis.changed must be bool and diagnosis.kinds a dict")
    kinds = d.get("kinds", {})
    if not set(kinds) <= {*KINDS, UNLISTED}:
        raise ValueError(f"unknown kind in {sorted(kinds)}")
    return control, d["changed"], kinds


def _log(log):
    """The measurement log as it goes in the report: name, parameters (lists kept), cost."""
    plain = lambda v: v.tolist() if isinstance(v, np.ndarray) else v
    return [[n, {k: plain(v) for k, v in p.items()}, round(float(c), 6)] for n, p, c in log]


def _report_truth(tr):
    """The truth as it goes in the report (maintainers only)."""
    return {k: v for k, v in tr.items() if k != "nom"}


def run_instance(solution_path, seed, i, family, tier, inst=None):
    inst = build(seed, i, family, tier) if inst is None else inst
    data = dict(inst.pop("data"), tier=tier)
    tr = inst["truth"]
    ok, out, secs, log = run_interactive(
        solution_path, data, tr, lambda t, rng, n, p: measure(t, rng, n, p, data),
        lambda n, p: cost(n, p, data), data["budget_s"], [seed, i], TIME_LIMIT_S)
    rec = dict(seed=seed, **{k: v for k, v in inst.items() if k != "truth"},
               truth=_report_truth(tr), solve_s=round(secs, 2),
               spent_s=round(sum(c for *_, c in log), 4), n_requests=len(log),
               measurements=_log(log))
    try:
        if not ok:
            raise RuntimeError(out)
        control, changed, kinds = parse_answer(out)
    except Exception as exc:  # noqa: BLE001
        rec.update(error=f"{type(exc).__name__}: {exc}"[:300], changed=None, fix=0.0,
                   score=0.0, rubric=rubric.invalid())
        return rec
    m_sol = metric(control, tr)
    if inst["rule"] == "fix":
        fix = float(np.clip((inst["m_stale"] - m_sol) / (inst["m_stale"] - inst["m_oracle"]),
                            0, 1))
    else:
        excess = (m_sol - inst["m_stale"]) / FLOOR
        fix = float(np.clip((NOHARM_ZERO - excess) / (NOHARM_ZERO - NOHARM_FREE), 0, 1))
    true_k, rep_k = set(tr["kinds"]), set(kinds)
    kind = len(true_k & rep_k) / len(true_k | rep_k) if true_k | rep_k else 1.0
    par = (param_credit(tr, kinds) if true_k & set(KINDS) else kind) \
        if inst["rule"] != "control" else 1.0
    checks = rubric.instance_checks(inst["rule"], changed == (inst["rule"] != "control"), fix,
                                    kind, par)
    rec.update(control_sol=control, m_sol=m_sol, changed=changed, reported=kinds, fix=fix,
               kind=kind, params=par, score=rubric.total(checks), rubric=checks)
    return rec


def evaluate(solution_path, quick=False, seed=None, tier="standard"):
    # Build every instance before the first solve, so a solver cannot time builds between runs
    # (dd_interactive gate review, 2026-11-28: build time depended on the family).
    todo = instance_list(seed, quick, tier)
    built = [build(s, i, f, tier) for s, i, f in todo]
    recs = [run_instance(solution_path, s, i, f, tier, inst)
            for (s, i, f), inst in zip(todo, built)]
    ctrl = [r for r in recs if r["rule"] == "control"]
    drift = [r for r in recs if r["rule"] != "control"]
    summary = dict(score=float(np.mean([r["score"] for r in recs])),
                   false_alarm_rate=float(np.mean([r["changed"] is not False for r in ctrl])),
                   miss_rate=float(np.mean([r["changed"] is not True for r in drift])),
                   n_fix=len(drift), n_control=len(ctrl),
                   mean_spent_s=float(np.mean([r["spent_s"] for r in recs])),
                   errors=sum("error" in r for r in recs), tier=tier, rubric=rubric.VERSION)
    return {"score": summary["score"], "summary": summary, "instances": recs}


if __name__ == "__main__":
    import sys
    sol = sys.argv[1] if len(sys.argv) > 1 else "../sandbox/solution.py"
    print(f"{evaluate(sol)['score']:.4f}")
