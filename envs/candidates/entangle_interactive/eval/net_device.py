"""The two-node link of entangle_interactive: memory decay, delivery rate and the oracle policy.
Licence: Apache-2.0.

Two identical nodes (an electron spin as the communication qubit, a register of carbon-13
memories) share a heralded entangled pair per success of the single-click protocol (Humphreys et
al. 2018, arXiv:1712.07567): each attempt succeeds with probability 2 alpha eta, and a fresh pair
has fidelity (1 - alpha)(1 + V)/2. A delivery is a buffer of three pairs: the first two are moved
into carbons a and b of both nodes and wait while the link keeps attempting; the third is fresh.

Per attempt a stored carbon's coherence shrinks by
    r_k = 1 - P1 (1 - exp(-(dw_k tau)^2 / 2))      stochastic electron reset (Kalb et al. 2018,
                                                     arXiv:1802.05996, Eq. 2; Blok et al. 2015)
    exp(-t_att / T2_k)                              idle dephasing with decoupling (assumption)
and, on the hidden device only, by
    h_k = 1 - p_init (1 - cos(dw_k T))              electron initialisation failures (Kalb et al.
                                                     2018, Eq. 4, the +1 and -1 phases equal)
where dw_k is the carbon's precession shift when the electron leaves |0> and T the wait between
the repump and the next microwave pulse. With p_init = 0 the stated model is the special case.
"""
import numpy as np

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


def decay(dev, k, T, L, hidden=True):
    """Per-attempt coherence factor of carbon k at wait T on a link of length L (arrays ok)."""
    dw = dev["dw"][k]
    r = 1 - P1 * (1 - np.exp(-(dw * dev["tau_us"] * 1e-6) ** 2 / 2))
    h = 1.0
    if hidden:   # equal odds of |-1> (shift dw) and |+1> (shift dwp, if given) after a failure
        T6, p = np.asarray(T) * 1e-6, dev.get("p_init", 0.0)
        wp = dev["dwp"][k] if "dwp" in dev else dw
        h = 1 - 0.5 * p * (2 - np.cos(dw * T6) - np.cos(wp * T6))
    x = dev["extra"][k] if "extra" in dev else 1.0   # a solver's own per-carbon factor (checks)
    return r * h * x * np.exp(-t_att(L, np.asarray(T)) * 1e-6 / dev["t2_s"][k])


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


def best_policy(dev, L, comp, hidden=True, Ts=None, pairs=None, alphas=None):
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
    ns = {k: n_star(decay(dev, k, TT, L, hidden), A, v) for k in range(K)}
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
        nsT = [n_star(decay(dev, k, T, L, hidden), alphas, v) for k in (i, j)]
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
