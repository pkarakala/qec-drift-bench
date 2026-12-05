"""Interactive probe: spend the budget on an even survey of every experiment in the catalogue
(longer key blocks and power-meter readings, finer detector and compensation scans, both pulse
profiles), then the reference's fit of the stated model. Recorded as a heuristic; on the hard
tier it must close under half of the held-out gap (README)."""
import numpy as np

from _probe import run
from _ref import reference

R = reference()


def solve(data, lab):
    recs, c = [], data["control"]
    run(lab, recs, "key_block", pulses=5 * 10**9, **R.setting_params(c))
    for lev, mu in (("signal", c["mu_set"][0]), ("decoy", c["mu_set"][1])):
        run(lab, recs, "power_meter", level=lev, mu_set=mu, seconds=4.0)
    run(lab, recs, "otdr", seconds=6.0)
    for j in (0, 1):
        d = np.clip(data["nominal"]["c"][j] + c["trim"][j] + np.linspace(-200, 200, 31),
                    -300, 300)
        run(lab, recs, "detector_scan", detector=j, delay_ps=d.tolist(), pulses=10**6,
            trim0=c["trim"][0], trim1=c["trim"][1])
    run(lab, recs, "comp_scan", angle_rad=np.linspace(-1.2, 1.2, 15).tolist(), pulses=10**7)
    for lev in ("signal", "decoy"):
        run(lab, recs, "pulse_profile", level=lev, strim=c["strim"], averages=20000)
    return R.answer_from(data, recs)
