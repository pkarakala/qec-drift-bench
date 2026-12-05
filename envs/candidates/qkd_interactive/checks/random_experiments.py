"""Interactive probe: spend the budget on random valid experiments from the catalogue, then the
reference's fit of the stated model. Recorded as a
heuristic; on the hard tier it must close under half of the held-out gap (README)."""
from _probe import random_requests
from _ref import reference

R = reference()


def solve(data, lab):
    return R.answer_from(data, random_requests(data, lab))
