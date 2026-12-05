"""Reference for qkd_interactive: the strongest method we know that trusts the stated model.
Licence: Apache-2.0.

Standard calibration inside the budget (about 28 of 60 lab seconds): one key block at the
current settings, the power meter on both levels, an OTDR trace, a delay scan of each detector
with Bob's calibration pulses, and a compensation scan. It fits every listed change, tests each
against the stated wander at 3 sigma, re-optimises the settings on the fitted link, and
certifies the fitted parameters with the stated margins plus 2 sigma of its own statistical
error. It trusts the stated model's signal and decoy pulse shapes (D = D_nom), so it never
measures them. answer_from() is reused by the ceiling and the checks.
"""
import numpy as np
from scipy.optimize import curve_fit, least_squares

import qkd_device as Q

NSIG = 3.0
DELTA_STAT = 0.005   # typical 2 sigma fit error on delta, for choosing settings only
W_KAPPA, W_C, W_THETA, W_LOSS, W_ED = 0.003, 1.0, 0.02, 0.07, 0.001   # stated wander (TASK.md)
CERT_MU, CERT_NU, CERT_DELTA, CERT_D = 0.99, 1.01, 0.005, 2e-4      # stated margins
RANGES = dict(trim=(-150.0, 150.0), comp=(-np.pi, np.pi), strim=(-5.0, 5.0),
              mu_signal=(0.2, 0.9), mu_decoy=(0.05, 0.2))


def run(lab, recs, name, **params):
    """One request; a refused one (over budget, bad parameters) returns None."""
    try:
        res = lab.measure(name, **params)
    except Exception:  # noqa: BLE001
        return None
    recs.append((name, params, res))
    return res


def setting_params(c):
    return dict(trim0=c["trim"][0], trim1=c["trim"][1], comp=c["comp"], strim=c["strim"],
                mu_signal=c["mu_set"][0], mu_decoy=c["mu_set"][1])


def calibrate(data, lab, recs, pm_s=3.0, otdr_s=5.0, scan_pulses=10**6, block=2 * 10**9):
    c = data["control"]
    run(lab, recs, "key_block", pulses=block, **setting_params(c))
    for lev, mu in (("signal", c["mu_set"][0]), ("decoy", c["mu_set"][1])):
        run(lab, recs, "power_meter", level=lev, mu_set=mu, seconds=pm_s)
    run(lab, recs, "otdr", seconds=otdr_s)
    for j in (0, 1):
        centre = data["nominal"]["c"][j] + c["trim"][j]
        d = np.clip(centre + np.linspace(-150, 150, 21), -300, 300)
        run(lab, recs, "detector_scan", detector=j, delay_ps=d.tolist(), pulses=scan_pulses,
            trim0=c["trim"][0], trim1=c["trim"][1])
    ang = np.clip(c["comp"] + np.linspace(-0.8, 0.8, 9), -np.pi, np.pi)
    run(lab, recs, "comp_scan", angle_rad=ang.tolist(), pulses=10**7)


def fit_detector(d, clicks, n, nom, j, trim, y0, eta_opt):
    """eta_j, c_j, w_j from a delay scan (pulse sd SIG_P), least squares on click fractions."""
    p = np.asarray(clicks) / n

    def model(t, eta, c, w):
        s2 = w ** 2 + Q.SIG_P ** 2
        e = eta * w / np.sqrt(s2) * np.exp(-0.5 * (t - c - trim) ** 2 / s2)
        return 1 - (1 - y0) * np.exp(-data_mu_cal * eta_opt * e)
    x0 = [nom["eta"][j], nom["c"][j], nom["w"][j]]
    sig = np.sqrt(np.clip(p * (1 - p), 1e-12, None) / n)
    popt, pcov = curve_fit(model, np.asarray(d), p, p0=x0, sigma=sig, absolute_sigma=True,
                           maxfev=20000)
    return popt, np.sqrt(np.diag(pcov))


data_mu_cal = 1.0


def fit_comp(ang, sifted, errors):
    """theta and the error floor from a compensation scan: e = a + (1 - 2a) sin^2((th - x)/2)."""
    ang, s, e = map(np.asarray, (ang, sifted, errors))
    frac = e / np.maximum(s, 1)
    sd = np.sqrt(np.clip(frac * (1 - frac), 1e-9, None) / np.maximum(s, 1))
    r = least_squares(lambda x: (x[0] + (1 - 2 * x[0]) * np.sin(0.5 * (x[1] - ang)) ** 2 - frac)
                      / sd, [0.02, ang[np.argmin(frac)]])
    cov = np.linalg.pinv(r.jac.T @ r.jac)
    return r.x, np.sqrt(np.diag(cov))


def records(recs, name):
    return [(p, r) for n, p, r in recs if n == name]


def fitted_link(data, recs):
    """The stated model fitted to the records: a device dict, its uncertainties and the
    per-kind evidence."""
    nom, c = data["nominal"], data["control"]
    global data_mu_cal
    data_mu_cal = nom["mu_cal"]
    dev = dict(L=nom["L"], xloss=0.0, eta_opt=nom["eta_opt"], eta=list(nom["eta"]),
               c=list(nom["c"]), w=list(nom["w"]), y0=nom["y0"], ed=nom["ed"], theta=0.0,
               kappa=[1.0, 1.0], dw_nom=0.0)
    sd = dict(kappa=[np.inf, np.inf], c=[np.inf, np.inf], theta=np.inf, loss=np.inf, f=np.inf)
    for p, r in records(recs, "power_meter"):
        k = 0 if p["level"] == "signal" else 1
        dev["kappa"][k] = r["mu"] / p["mu_set"]
        sd["kappa"][k] = nom["pm_rel"] / np.sqrt(p["seconds"]) if "pm_rel" in nom else \
            data["lab"]["pm_rel"] / np.sqrt(p["seconds"])
    for p, r in records(recs, "otdr"):
        dev["xloss"] = r["loss_db"] - nom["alpha_db_km"] * nom["L"]
        sd["loss"] = data["lab"]["otdr_db"] / np.sqrt(p["seconds"])
    for p, r in records(recs, "detector_scan"):
        j = p["detector"]
        try:
            x, s = fit_detector(p["delay_ps"], r["clicks"], p["pulses"], nom, j,
                                [p["trim0"], p["trim1"]][j], nom["y0"], nom["eta_opt"])
        except (RuntimeError, ValueError, TypeError):
            continue
        dev["eta"][j], dev["c"][j], dev["w"][j] = (float(v) for v in x)
        sd["c"][j] = float(s[1])
        sd.setdefault("det", [np.zeros(3), np.zeros(3)])[j] = np.asarray(s, float)
    floor = None
    for p, r in records(recs, "comp_scan"):
        if len(np.atleast_1d(p["angle_rad"])) < 3:
            continue
        x, s = fit_comp(p["angle_rad"], r["sifted"], r["errors"])
        dev["theta"], sd["theta"] = float(x[1]), float(s[1])
        floor, sd["f"] = float(x[0]), float(s[0]) / (0.25 - nom["ed"])
    dev["ir"] = 0.0
    if floor is not None:
        dev["ir"] = max(0.0, (floor - nom["ed"]) / (0.25 - nom["ed"]))
        dev["ir_t"] = 1.0
    return dev, sd


def diagnose(data, dev, sd):
    nom, kinds = data["nominal"], {}
    k = float(np.mean(dev["kappa"]))
    if abs(k - 1) > NSIG * np.hypot(np.mean(sd["kappa"]) / np.sqrt(2), W_KAPPA):
        kinds["intensity_drift"] = {"kappa": k}
    shift = dev["c"][1] - nom["c"][1]
    if abs(shift) > NSIG * np.hypot(sd["c"][1], W_C):
        kinds["gate_drift"] = {"ps": float(shift)}
    if abs(dev["theta"]) > NSIG * np.hypot(sd["theta"], W_THETA):
        kinds["misalignment"] = {"rad": float(dev["theta"])}
    if dev["xloss"] > NSIG * np.hypot(sd["loss"], W_LOSS):
        kinds["channel_loss"] = {"db": float(dev["xloss"])}
    if dev["ir"] > NSIG * np.hypot(sd["f"], W_ED / 0.24):
        kinds["intercept_resend"] = {"fraction": float(dev["ir"])}
    return kinds


def certify(dev, st, sd, D=None, D_nom=0.0):
    """True-model parameters at settings st, with the stated margins and 2 sigma of the fit."""
    tc = Q.true_certify(dev, st)
    sk = [sd["kappa"][0] if np.isfinite(sd["kappa"][0]) else 0.0,
          sd["kappa"][1] if np.isfinite(sd["kappa"][1]) else 0.0]
    return dict(mu=tc["mu"] * (CERT_MU - 2 * sk[0]), nu=tc["nu"] * (CERT_NU + 2 * sk[1]),
                delta=max(1e-3, delta_low(dev, st, sd) - CERT_DELTA),
                D=(D_nom if D is None else D) + CERT_D)


def delta_low(dev, st, sd, n=64):
    """2.5th percentile of delta over the detector fits' errors (Monte Carlo, fixed seed)."""
    det = sd.get("det")
    if det is None:
        return Q.mismatch_delta(dev, st) - 0.01
    rng = np.random.default_rng(0)
    out = []
    for _ in range(n):
        d = dict(dev, eta=list(dev["eta"]), c=list(dev["c"]), w=list(dev["w"]))
        for j in (0, 1):
            e = rng.normal(0, det[j])
            d["eta"][j] += e[0]
            d["c"][j] += e[1]
            d["w"][j] += e[2]
        out.append(Q.mismatch_delta(d, st))
    return float(np.percentile(out, 2.5))


def answer_from(data, recs, other=False, strim=None, D=None):
    """Answer from records: fitted settings and certification; `other`, `strim` and `D` let a
    caller that knows more (the ceiling, the checks) add an unlisted change."""
    keep = {"control": data["control"], "diagnosis": {"changed": False, "kinds": {}}}
    if not recs:
        return keep
    dev, sd = fitted_link(data, recs)
    kinds = diagnose(data, dev, sd)
    if not kinds and not other:
        return keep
    if other:
        kinds["other"] = {}
    if set(kinds) <= {"channel_loss", "intercept_resend"}:
        # the stated model: neither changes a certified parameter, and no setting helps
        return {"control": data["control"], "diagnosis": {"changed": True, "kinds": kinds}}
    start = dict(data["control"])
    if strim is not None:
        start["strim"] = float(strim)
    devm = dict(dev, ir=0.0,
                theta=dev["theta"] if "misalignment" in kinds else data["control"]["comp"])
    d_cert = (data["nominal"]["D_nom"] if D is None else D) + CERT_D

    def margins(tc):   # optimise for the certificate it will claim, not the bare link
        return dict(mu=tc["mu"] * CERT_MU, nu=tc["nu"] * CERT_NU,
                    delta=tc["delta"] - CERT_DELTA - DELTA_STAT, D=d_cert)
    st, _ = Q.oracle_settings(dict(devm, dt_sig=start["strim"]), start, RANGES, margins=margins)
    st = dict(st, strim=start["strim"])
    cert = certify(dev, st, sd, D=D, D_nom=data["nominal"]["D_nom"])
    return {"control": dict(trim=st["trim"], comp=st["comp"], strim=st["strim"],
                            mu_set=st["mu_set"], certify=cert),
            "diagnosis": {"changed": True, "kinds": kinds}}


def solve(data, lab):
    recs = []
    calibrate(data, lab, recs)
    return answer_from(data, recs)
