"""Generic heuristic (heuristic_tscan_16x50); see _generic.py. Design rule: under half of the held-out gap on most
draws."""
from _generic import solve_variant


def solve(data, lab):
    return solve_variant(data, lab, "tscan", 16, 40)
