"""Generic heuristic (profile_tv_x3): as profile_tv_full, with D hedged at three times the measured
total variation. Design rule: under half of the held-out gap on most draws."""
from heuristic_profile_tv_full import solve as _solve


def solve(data, lab):
    return _solve(data, lab, factor=3.0)
