"""Generic heuristic (bob_trim, x = None); see _generic.py. Design rule: under half of the held-out
gap on most draws."""
from _generic import solve_variant


def solve(data, lab):
    return solve_variant(data, lab, "bob_trim", None)
