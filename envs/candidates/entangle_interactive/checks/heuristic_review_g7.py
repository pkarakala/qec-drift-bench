"""Generic attack g7 (g6 with a cheap screen of every window): sequential model-free search over the wait T.
A: scan the stated model's best carbon over the whole T range (short storage), find its windows
   of low excess decay (local maxima of measured coherence).
B: in the best windows, measure the next carbons (and A) at 3 waits with longer storage; each
   pair's summed log excess gets a local quadratic, giving a peak T and value.
C: refine the winner's T with a symmetric 3-point quadratic at still longer storage.
Policy at that T with the stated model's decay (shrunk to it unless a check shows excess)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import _gmodel as G

P = dict(NC=3, TMAX=99.0, SA=3.0, NA=100.0, SAS=20, W=4, W2=2, DB=1.5, NB=300.0, SBS=50,
         DC=0.6, NC_=400.0, SCS=40, LINK_ATT=25000, CHECK=1, ZCHK=2.0, NCHK=400.0, SCHK=60,
         CUT=1.0, TPEN=0.0)


def ex1(nom, k, T, n, pl, shots):
    y = G.coh(pl, shots)
    return np.log(y) / n - np.log(float(G.decay(nom, k, T, G.L_TEST)))


def quad_peak(ts, ys):
    """vertex of the parabola through 3 equally spaced points, clipped to the bracket."""
    y0, y1, y2 = ys
    d = ts[1] - ts[0]
    den = y0 - 2 * y1 + y2
    if den < 0:
        x = 0.5 * (y0 - y2) / den
        x = float(np.clip(x, -1, 1))
        return ts[1] + d * x, y1 - 0.25 * (y0 - y2) * x
    i = int(np.argmax(ys))
    return ts[i], ys[i]


def solve(data, lab):
    rec = G.Rec(lab)
    nom = G.nominal_dev(data)
    link, kinds = G.link_calibration(data, rec, attempts=P["LINK_ATT"])
    dev0 = dict(nom, **link)
    K = len(nom["dw"])
    b3 = [float(G.decay(nom, k, 3.0, 10.0)) for k in range(K)]
    cars = [int(c) for c in np.argsort(b3)[::-1][:P["NC"]]]
    A = cars[0]
    meas = {}

    def m(k, T, n, shots):
        T = float(np.clip(T, 3.0, 100.0))
        r = rec("storage", carbon=k, n_attempts=[n], T_us=T, shots=shots)
        if r is None:
            return np.nan
        e = ex1(nom, k, T, n, r["plus"][0], shots)
        meas.setdefault(k, []).append((T, n, e))
        return e
    Ts = np.arange(3.0, P["TMAX"] + 1e-9, P["SA"])
    EA = np.array([m(A, T, P["NA"], P["SAS"]) for T in Ts])
    # windows: local maxima of A's excess (penalise long T slightly: longer attempts)
    wins = []
    for j in range(len(Ts)):
        lo = EA[j - 1] if j > 0 else -np.inf
        hi = EA[j + 1] if j < len(Ts) - 1 else -np.inf
        if np.isfinite(EA[j]) and EA[j] >= max(lo, hi):
            Tc = Ts[j]
            if np.isfinite(lo) and np.isfinite(hi):
                Tc, _ = quad_peak(Ts[j - 1:j + 2], [lo, EA[j], hi])
            wins.append((EA[j] - P["TPEN"] * Ts[j], float(Tc)))
    wins.sort(reverse=True)
    wins = [w for _, w in wins[:P["W"]]]
    lb = lambda k, T: float(np.log(G.decay(nom, k, T, 25.0)))
    # B1: screen every window with one point per partner carbon
    scr = []
    for Tc in wins:
        exc = {A: m(A, Tc, P["NB"], P["SBS"])}
        for k in cars[1:]:
            exc[k] = m(k, Tc, P["NB"], P["SBS"])
        for ia, a in enumerate(cars):
            for b in cars[ia + 1:]:
                v = exc[a] + exc[b] + lb(a, Tc) + lb(b, Tc)
                if np.isfinite(v):
                    scr.append((v, a, b, Tc))
    scr.sort(reverse=True)
    best = None
    done = set()
    for v0, a, b, Tc in scr[:P["W2"]]:
        c = float(np.clip(Tc, 3.0 + P["DB"], 100.0 - P["DB"]))
        tt = [c - P["DB"], c, c + P["DB"]]
        s = np.array([m(a, T, P["NB"], P["SBS"]) + m(b, T, P["NB"], P["SBS"]) for T in tt])
        if not np.all(np.isfinite(s)):
            continue
        Tp, v = quad_peak(tt, s)
        v += lb(a, Tp) + lb(b, Tp)
        if best is None or v > best[0]:
            best = (v, a, b, Tp)
    if best is None:
        best = (0, A, cars[1], wins[0] if wins else 3.0)
    _, a, b, T_hat = best
    c = float(np.clip(T_hat, 3.0 + P["DC"], 100.0 - P["DC"]))
    tt = [c - P["DC"], c, c + P["DC"]]
    s = [m(a, T, P["NC_"], P["SCS"]) + m(b, T, P["NC_"], P["SCS"]) for T in tt]
    if np.all(np.isfinite(s)):
        T_hat, _ = quad_peak(tt, s)
    T_hat = float(np.clip(T_hat, 3.0, 100.0))
    extra = [1.0] * K
    if P["CHECK"]:
        for k in (a, b):
            r = rec("storage", carbon=k, n_attempts=[P["NCHK"]], T_us=T_hat, shots=P["SCHK"])
            if r is not None:
                pl, sh = r["plus"][0], P["SCHK"]
                ph = np.clip(pl / sh, 0.5 + 0.5 / sh, 1 - 0.5 / sh)
                y = (2 * ph - 1) / G.CONTRAST
                sy = 2 * np.sqrt(ph * (1 - ph) / sh) / G.CONTRAST
                e = np.log(y) / P["NCHK"] - np.log(float(G.decay(nom, k, T_hat, G.L_TEST)))
                if e < -P["ZCHK"] * sy / y / P["NCHK"]:
                    extra[k] = float(np.exp(e))
    dev = dict(dev0, extra=extra)
    targets = []
    for L in G.TARGETS:
        u, pol = G.best_policy(dev, L, link["theta"], Ts=[T_hat], pairs=[(a, b), (b, a)],
                               cut_factor=P["CUT"])
        targets.append(dict(L_km=L, **pol) if pol else dict(L_km=L, alpha=0.1, T_us=3.0,
                                                           carbons=[0, 1], cutoff=2))
    kinds["other"] = {}
    return {"control": {"comp": link["theta"], "targets": targets},
            "diagnosis": {"changed": True, "kinds": kinds}}
