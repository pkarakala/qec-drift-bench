"""Informed check, not a generic one: always buys both pulse profiles, removes the stated monitor
impulse response by Wiener deconvolution (no pulse-shape model), trims by the centroid offset and
certifies D as the total variation of the deconvolved pulses. It is told that D can change, which
TASK.md does not say, so it is a second route to the ceiling and is not held to the generic rule."""
import numpy as np
from _generic import R

AVG = 150000


def solve(data, lab):
    recs = []
    R.calibrate(data, lab, recs)
    sc = data["lab"]["scope_sigma_ps"]
    noise = data["lab"]["scope_noise"] * np.sqrt(1000 / AVG)
    out = {}
    for lev in ("signal", "decoy"):
        res = R.run(lab, recs, "pulse_profile", level=lev, strim=data["control"]["strim"],
                    averages=AVG)
        t, y = np.asarray(res["t_ps"]), np.asarray(res["intensity"])
        n = 4096
        Y = np.fft.rfft(y, n)
        f = np.fft.rfftfreq(n, t[1] - t[0])
        H = np.exp(-0.5 * (2 * np.pi * f * sc) ** 2)
        S = np.abs(Y) ** 2
        Nn = noise ** 2 * len(t)
        G = np.conj(H) * S / (np.abs(H) ** 2 * S + Nn)
        x = np.fft.irfft(G * Y, n)[: len(t)]
        out[lev] = (t, np.clip(x, 0, None))
    (t, xs), (_, xd) = out["signal"], out["decoy"]
    cs, cd = (t * xs).sum() / xs.sum(), (t * xd).sum() / xd.sum()
    sh = np.interp(t, t - (cs - cd), xs)
    D = 0.5 * np.abs(sh / sh.sum() - xd / xd.sum()).sum()
    D = max(D, data["nominal"]["D_nom"])
    strim = float(np.clip(data["control"]["strim"] + cs - cd, -5, 5))
    return R.answer_from(data, recs, other=True, strim=strim, D=D)
