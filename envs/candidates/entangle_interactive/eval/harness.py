"""Hidden device, ground truth, the lab, baselines and scoring for entangle_interactive.
Licence: Apache-2.0.

Two quantum network nodes (an electron spin and six carbon-13 memories each) share heralded
entangled pairs over fiber (single-click protocol, net_device.py). The operator delivers buffers
of three pairs: two wait in carbon memories while the link keeps attempting. The link was
commissioned some time ago; since then it may have changed. The solver gets the commissioning
model, the current delivery policy, a lab on a 2 km test link and 110 s of lab time. It returns a
policy for three longer links the lab cannot run (10, 25 and 50 km) and what changed.

Interface: lab.measure(name, **params) runs one experiment from data["experiments"]; the grader
charges its cost against data["budget_s"] and refuses (an exception, nothing charged) a request
over budget or outside the catalogue. The answer is
    {"control": {"comp": rad, "targets": [{"L_km", "alpha", "T_us", "carbons", "cutoff"} x 3]},
     "diagnosis": {"changed": bool, "kinds": {<listed kind>: {<params>}, "other": {}}}}
and is scored on the hidden truth with eval/rubric.py.
"""
import numpy as np

import net_device as N
import rubric
from _interactive import run_interactive

# ======================= the family's own part =======================
K = 6                                  # carbons per node (assumption; Bradley et al. 2019 use 10)
DW_KHZ = (20.0, 200.0)                 # precession shifts dw/2pi, log-uniform (Kalb et al. 2018
                                       # Table I: 12 to 377 kHz; assumption for the range)
A_PERP_KHZ = (10.0, 60.0)              # perpendicular hyperfine (assumption)
LARMOR_KHZ = 431.0                     # 13C Larmor frequency at 403 G (assumption)
RESOLVE_LN = 0.1                       # every two carbons' dw differ by >= 10% (design choice:
                                       # carbons are addressed one at a time by frequency)
T2_S = (0.3, 1.0)                      # idle memory coherence with decoupling (assumption)
TAU_US = (0.08, 0.15)                  # mean electron reset time (Kalb et al. 2018: 0.05 to 0.18)
V0 = (0.86, 0.92)                      # two-node interference visibility (assumption)
# listed changes (assumption, stress cases)
THETA_RAD = (0.3, 0.7)                 # polarisation rotation in one arm, either sign
V_FACTOR = (0.88, 0.95)                # visibility_drop: V0 times this
TAU_FACTOR = (1.5, 3.0)                # reset_slow: tau times this
ETA_FACTOR = (0.4, 0.7)                # efficiency_drop: detection efficiency times this
P_INIT = (0.01, 0.04)                  # held-out: electron initialisation failure per attempt
# wander on every instance (sd; assumption)
W_THETA, W_TAU, W_ETA, W_V0, W_T2 = 0.03, 0.03, 0.03, 0.004, 0.02
KINDS = ("misalignment", "visibility_drop", "reset_slow", "efficiency_drop")
GAPLESS = ("efficiency_drop",)
UNLISTED = "other"
# ---- the lab ----
CALL_S, POINT_S = 3.0, 0.05            # per request (compile and upload a new waveform sequence
                                       # for the new carbon or wait), per scan point (assumption)
PREP_S = 1e-3                          # initialise, map and read a memory once (assumption)
BUDGET_S = 110.0                       # lab time per instance (design choice)
MAX_POINTS = 50
COMP_RANGE = (-np.pi, np.pi)
# ---- scoring constants ----
FLOOR = 0.1                            # m units: 10% of the best delivery rate (design choice)
CHANGE_MIN, CONTROL_MAX = 2.0, 0.5
STATED_FIX_MAX, NOM_TRIES = 0.5, 30    # held-out draw rule (build docstring; design choice)
NOHARM_FREE, NOHARM_ZERO = 0.25, 1.0
TOL_FULL_SIG, TOL_ZERO_SIG = 2.0, 4.0
SIGMA = {"misalignment": 0.05, "visibility_drop": 0.015, "reset_slow": 0.2,
         "efficiency_drop": 0.03}      # credit sd: about the reference's rms error (NOTES.md)
TIME_LIMIT_S = 120.0
N_INSTANCES, QUICK = 32, 8
LISTED_FAMS = ("misalignment", "visibility_drop", "reset_slow", "efficiency_drop")
TIERS = {"standard": dict(salt=[], public=0, families=LISTED_FAMS + ("misalignment_reset",)),
         "hard": dict(salt=[17], public=20261206,
                      families=("init",) * 10 + ("init_misalignment", "init_efficiency")
                      + ("misalignment", "visibility_drop", "reset_slow", "efficiency_drop"))}


def experiments():
    f = lambda lo, hi, lst=False: {"type": "float", "range": [lo, hi], "list": lst}
    i = lambda lo, hi: {"type": "int", "range": [lo, hi]}
    return {
        "link_test": {"params": {"alpha": f(*N.ALPHA_RANGE), "comp": f(*COMP_RANGE, True),
                                 "attempts": i(10**4, 10**6), "T_us": f(*N.T_RANGE)},
                      "cost_s": "CALL_S + points * (POINT_S + attempts * t_att(L_TEST, T_us))",
                      "returns": {"heralds": "per comp, heralded pairs",
                                  "passed": "per comp, heralded pairs that pass a Bell-state "
                                            "check (probability = the pair's fidelity)"}},
        "storage": {"params": {"carbon": i(0, K - 1), "n_attempts": f(0, 20000, True),
                               "T_us": f(*N.T_RANGE), "shots": i(10, 2000)},
                    "cost_s": "CALL_S + sum over points of shots * (PREP_S + n * t_att(L_TEST, T_us))",
                    "returns": {"plus": "per point, shots read +1 after storing a superposition "
                                        "in one node's carbon while the test link attempts n times"}},
        "idle": {"params": {"carbon": i(0, K - 1), "wait_ms": f(0, 2000, True),
                            "shots": i(10, 2000)},
                 "cost_s": "CALL_S + sum over points of shots * (PREP_S + wait)",
                 "returns": {"plus": "per point, shots read +1 after an idle wait (no attempts)"}}}


def cost(name, params, data):
    p = check_params(data["experiments"], name, params)
    if name == "link_test":
        return CALL_S + p["_n"] * (POINT_S + p["attempts"] * N.t_att(N.L_TEST, p["T_us"]) * 1e-6)
    if name == "storage":
        n = np.round(p["n_attempts"])
        return CALL_S + float(np.sum(p["shots"] * (PREP_S + n * N.t_att(N.L_TEST, p["T_us"]) * 1e-6)))
    return CALL_S + float(np.sum(p["shots"] * (PREP_S + p["wait_ms"] * 1e-3)))


def measure(truth, rng, name, params, data):
    """One request on the hidden link at L_TEST: every reply is counts drawn from probabilities."""
    p = check_params(data["experiments"], name, params)
    dev = truth["dev"]
    if name == "link_test":
        ph = N.herald_p(dev, N.L_TEST, p["alpha"])
        her = rng.binomial(p["attempts"], ph, p["_n"])
        fid = N.fresh_fidelity(p["alpha"], N.visibility(dev, np.asarray(p["comp"])))
        return {"heralds": her.tolist(), "passed": rng.binomial(her, fid).tolist()}
    k = p["carbon"]
    if name == "storage":
        n = np.round(p["n_attempts"])
        b = N.decay(dev, k, p["T_us"], N.L_TEST) ** n
    else:
        b = np.exp(-p["wait_ms"] * 1e-3 / dev["t2_s"][k])
    return {"plus": rng.binomial(p["shots"], (1 + N.CONTRAST * b) / 2).tolist()}


def utility(control, truth):
    """Mean over the targets of the delivery rate as a share of the best one."""
    dev, out = truth["dev"], []
    for t, best in zip(control["targets"], truth["best"]):
        out.append(N.rate(dev, t["L_km"], t["alpha"], t["T_us"], t["carbons"], t["cutoff"],
                          control["comp"]) / best)
    return float(np.mean(out))


def metric(control, truth):
    """Share of the best rate lost, 0 to 1 (bad deliveries count against the good ones, and a
    policy that delivers more bad than good pairs counts as delivering nothing; design choice)."""
    return float(np.clip(1 - utility(control, truth), 0, 1))


def draw_nominal(rng):
    """The commissioning link (assumption: twin nodes with identical registers). Each carbon's
    hyperfine coupling (A_par, A_perp) and the nuclear Larmor frequency give its precession in
    the electron's m_s = -1 and +1 states (Taminiau et al. 2012); dw is the m_s = -1 shift.
    The register is resolved: drawn again until every two shifts differ by RESOLVE_LN in log."""
    while True:
        a_par = np.sort(np.exp(rng.uniform(*np.log(DW_KHZ), K)))
        a_perp = rng.uniform(*A_PERP_KHZ, K)
        wm = np.hypot(LARMOR_KHZ + a_par, a_perp) - LARMOR_KHZ
        if np.min(np.diff(np.log(np.sort(wm)))) >= RESOLVE_LN:
            break
    wp = np.hypot(LARMOR_KHZ - a_par, a_perp) - LARMOR_KHZ
    return dict(dw=(2 * np.pi * 1e3 * wm).tolist(), dwp=(2 * np.pi * 1e3 * wp).tolist(),
                a_par=a_par.tolist(), a_perp=a_perp.tolist(),
                t2_s=rng.uniform(*T2_S, K).tolist(),
                tau_us=float(rng.uniform(*TAU_US)), v0=float(rng.uniform(*V0)), eta=1.0,
                theta=0.0, p_init=0.0)


def draw(rng, family, nom):
    dev = dict(nom, t2_s=[t * float(1 + rng.normal(0, W_T2)) for t in nom["t2_s"]])
    dev["theta"] = float(rng.normal(0, W_THETA))
    dev["tau_us"] = nom["tau_us"] * float(1 + rng.normal(0, W_TAU))
    dev["eta"] = float(1 + rng.normal(0, W_ETA))
    dev["v0"] = nom["v0"] + float(rng.normal(0, W_V0))
    kinds = set()
    if "misalign" in family:
        dev["theta"] += float(rng.choice([-1, 1]) * rng.uniform(*THETA_RAD))
        kinds.add("misalignment")
    if "visibility" in family:
        dev["v0"] *= float(rng.uniform(*V_FACTOR))
        kinds.add("visibility_drop")
    if "reset" in family:
        dev["tau_us"] *= float(rng.uniform(*TAU_FACTOR))
        kinds.add("reset_slow")
    if "efficiency" in family:
        dev["eta"] *= float(rng.uniform(*ETA_FACTOR))
        kinds.add("efficiency_drop")
    dev["p_init"] = 0.0
    if "init" in family:
        dev["p_init"] = float(np.exp(rng.uniform(*np.log(P_INIT))))
        kinds.add(UNLISTED)
    return dev, sorted(kinds)


def oracle_control(dev):
    """Compensation set exactly, then the best policy per target on the true device."""
    targets, best = [], []
    for L in N.TARGETS:
        u, pol = N.best_policy(dev, L, dev["theta"])
        best.append(u)
        targets.append(dict(L_km=L, **pol) if pol else dict(L_km=L, alpha=0.1, T_us=3.0,
                                                           carbons=[0, 1], cutoff=2))
    return dict(comp=dev["theta"], targets=targets), best


def at_current_T(dev, control):
    """The best policy on `dev` with each target kept at its current wait T (the draw rule)."""
    targets = []
    for t in control["targets"]:
        _, pol = N.best_policy(dev, t["L_km"], dev["theta"], Ts=[t["T_us"]])
        targets.append(dict(L_km=t["L_km"], **pol) if pol else dict(t))
    return dict(comp=dev["theta"], targets=targets)


def nominal_control(nom):
    return oracle_control(nom)[0]


def make_data(nom, control):
    pub = dict(dw_khz=[w / (2 * np.pi * 1e3) for w in nom["dw"]], a_par_khz=list(nom["a_par"]),
               a_perp_khz=list(nom["a_perp"]), larmor_khz=LARMOR_KHZ, t2_s=list(nom["t2_s"]),
               tau_us=nom["tau_us"], v0=nom["v0"], theta=0.0, eta0=N.ETA0,
               loss_db_km=N.LOSS_DB_KM, t_seq_us=N.T_SEQ, c_km_us=N.C_KM_US, p1=N.P1,
               contrast=N.CONTRAST, f_target=N.F_TARGET, L_test_km=N.L_TEST,
               targets_km=list(N.TARGETS))
    return {"nominal": pub, "control": control, "budget_s": BUDGET_S,
            "experiments": experiments(),
            "lab": {"call_s": CALL_S, "point_s": POINT_S, "prep_s": PREP_S,
                    "max_points": MAX_POINTS, "budget_s": BUDGET_S},
            "ranges": {"alpha": list(N.ALPHA_RANGE), "T_us": list(N.T_RANGE),
                       "comp": list(COMP_RANGE), "cutoff": [2, 10**6]},
            "floor": FLOOR, "kinds": list(KINDS)}


def stale_control(data):
    return data["control"]


def param_credit(truth, kinds):
    dev, nom, parts = truth["dev"], truth["nom"], []
    true_val = {"misalignment": dev["theta"], "visibility_drop": dev["v0"] / nom["v0"],
                "reset_slow": dev["tau_us"] / nom["tau_us"], "efficiency_drop": dev["eta"]}
    keys = {"misalignment": "rad", "visibility_drop": "factor", "reset_slow": "factor",
            "efficiency_drop": "factor"}
    for k in truth["kinds"]:
        if k in KINDS:
            rep = kinds.get(k) or {}
            parts.append(sig_credit(_num(rep.get(keys[k])) - true_val[k], SIGMA[k]))
    return float(np.mean(parts)) if parts else 1.0


def parse_control(out):
    c = out["control"]
    comp = float(c["comp"])
    ts = c["targets"]
    if not np.isfinite(comp) or abs(comp) > np.pi or len(ts) != len(N.TARGETS):
        raise ValueError("control outside its ranges (TASK.md, Return)")
    targets = []
    for t, L in zip(ts, N.TARGETS):
        a, T, cut = float(t["alpha"]), float(t["T_us"]), int(t["cutoff"])
        cb = [int(x) for x in t["carbons"]]
        if float(t["L_km"]) != L or not N.ALPHA_RANGE[0] <= a <= N.ALPHA_RANGE[1] \
                or not N.T_RANGE[0] <= T <= N.T_RANGE[1] or not 2 <= cut <= 10**6 \
                or len(cb) != 2 or cb[0] == cb[1] or not all(0 <= x < K for x in cb):
            raise ValueError("control outside its ranges (TASK.md, Return)")
        targets.append(dict(L_km=L, alpha=a, T_us=T, carbons=cb, cutoff=cut))
    return dict(comp=comp, targets=targets)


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
    most CONTROL_MAX. A draw with the unlisted change must need a new wait T: the best policy on
    the true link at each target's current T (any pair, alpha and cutoff) must close under
    STATED_FIX_MAX of the gap. There the cheap calibration measures every carbon directly, so
    such a draw is free for any solver (review of v2, NOTES.md); it is redrawn, with a new
    commissioning link after NOM_TRIES draws. Otherwise the commissioning link is drawn once per
    instance."""
    rng = np.random.default_rng([seed, i])
    tries = NOM_TRIES if "init" in family else 200
    for _ in range(20):
        nom = draw_nominal(rng)
        data = make_data(nom, nominal_control(nom))
        got = _draw_change(rng, family, nom, data, tries)
        if got:
            rule, truth, ctl, m_stale, m_oracle, gap = got
            truth.update(oracle_control=ctl, gap_floors=gap)
            return dict(family=family, rule=rule, truth=truth, m_stale=m_stale,
                        m_oracle=m_oracle, data=data)
    raise RuntimeError(f"no draw for {family} (seed {seed}, instance {i})")


def _draw_change(rng, family, nom, data, tries):
    """One instance's change on a given commissioning link, or None after `tries` draws."""
    for _ in range(tries):
        dev, kinds = draw(rng, family, nom)
        ctl, best = oracle_control(dev)
        if min(best) <= 0:
            continue
        truth = dict(dev=dev, nom=nom, kinds=kinds, best=best)
        m_stale, m_oracle = metric(stale_control(data), truth), metric(ctl, truth)
        gap = (m_stale - m_oracle) / FLOOR
        if family == "control":
            if gap <= CONTROL_MAX:
                return "control", truth, ctl, m_stale, m_oracle, gap
        elif gap >= CHANGE_MIN:
            if UNLISTED in kinds:
                m_at = metric(at_current_T(dev, data["control"]), truth)
                if (m_stale - m_at) / (m_stale - m_oracle) >= STATED_FIX_MAX:
                    continue
            return "fix", truth, ctl, m_stale, m_oracle, gap
        elif family in GAPLESS:
            return "diagnosis_only", truth, ctl, m_stale, m_oracle, gap
    return None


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
