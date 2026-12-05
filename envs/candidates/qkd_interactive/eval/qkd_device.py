"""The QKD link of qkd_interactive: expected statistics, the security criterion and the oracle.
Licence: Apache-2.0.

Decoy-state BB84 with phase-randomised weak coherent pulses at three intensities (signal mu,
decoy nu, vacuum), vacuum plus weak decoy analysis (Lo, Ma and Chen 2005, arXiv:quant-ph/0411004;
Ma, Qi, Zhao and Lo 2005, arXiv:quant-ph/0503005). Bob uses an active basis choice and two gated
detectors, one per bit value. Every quantity is per pulse.

Security criterion (the grader's and the solver's): the GLLP rate (Gottesman, Lo, Luetkenhaus
and Preskill 2004, arXiv:quant-ph/0212066) on the single-photon bounds of Huang et al. 2018
(arXiv:1711.00597, Eqs. 23 and 25, the initial proof; Eq. 28 with eta_Bob = 1), which carry the
trace distance D between signal and decoy pulses, with the detection-efficiency-mismatch bound of
Fung et al. 2009 (arXiv:0802.3788, Eqs. 27, 28, 31): the single-photon term is multiplied by the
worst efficiency ratio delta over the arrival times Eve can reach, and the phase error is
divided by it. With D = 0 and delta = 1 this is the rate of Ma et al. 2005.

A device dict holds the true (or nominal) link; a settings dict holds what the operator sets.
Hidden-change fields (dt_sig, dw_sig) default to 0, so the stated model is the special case.
"""
import numpy as np

F_REP = 1e9            # pulse rate, Hz (1 GHz gated InGaAs, Yuan et al. 2007, arXiv:0707.4307)
ALPHA = 0.21           # fiber loss, dB/km (Gobby, Yuan and Shields 2004; used by Ma et al. 2005)
F_EC = 1.16            # error-correction inefficiency (design choice, practical LDPC 1.1 to 1.2)
Q_SIFT = 0.5           # BB84 sifting factor (Lo, Ma and Chen 2005)
P_LEVEL = (0.8, 0.1, 0.1)   # how often Alice sends signal, decoy, vacuum (design choice)
SIG_P = 20.0           # pulse temporal sd, ps (assumption; 47 ps FWHM)
JITTER = 40.0          # Bob's timing jitter sd, ps (assumption; InGaAs APDs 50 to 100 ps FWHM)
WINDOW = 100.0         # Eve can move a pulse's arrival anywhere within +-WINDOW ps (design choice)
ETA_CAL = 1.0          # Huang Eq. 28 with eta_Bob = 1 is their initial proof (Eqs. 23, 25): no
                       # calibrated-Bob assumption (design choice, the more conservative proof)
T_GRID = np.linspace(-WINDOW, WINDOW, 201)


def H2(x):
    x = np.clip(x, 1e-15, 0.5)
    return float(-x * np.log2(x) - (1 - x) * np.log2(1 - x))


def gauss_profile(t, centre, sd):
    """Normalised temporal intensity of a pulse (1/ps)."""
    return np.exp(-0.5 * ((t - centre) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))


def decoy_distance(dev, st):
    """D = (1/2) sum_t |f_signal(t) - f_decoy(t)| (Huang et al. 2018, Eqs. 19 and 29) for
    Gaussian pulses: the signal is offset by dt_sig - strim and its width scaled by 1 + dw_sig.
    The stated model's own D_nom is the commissioning value (a width mismatch, see TASK.md)."""
    off = dev.get("dt_sig", 0.0) - st["strim"]
    ws = SIG_P * (1 + dev.get("dw_nom", 0.0) + dev.get("dw_sig", 0.0))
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
        return dev.get("dt_sig", 0.0) - st["strim"], \
            SIG_P * (1 + dev.get("dw_nom", 0.0) + dev.get("dw_sig", 0.0))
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
