"""Generic heuristic (heuristic_lean_20x100): link tests, then a 20-point scan of the wait T on
the current carbons and a check at the best T; see _generic.py. Design rule: under half of the
held-out gap on most draws."""
from _generic import solve_variant


def solve(data, lab):
    return solve_variant(data, lab, "lean", 20, 100)
