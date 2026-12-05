"""Generic heuristic (heuristic_tscan_5x200); see _generic.py. Design rule: under half of the held-out gap on most
draws."""
from _generic import solve_variant


def solve(data, lab):
    return solve_variant(data, lab, "tscan", 5, 200)
