"""Interactive probe (lazy): answer from the nominal data only, measuring nothing, with the
reference's decision rule. Must not beat trivial."""
from _ref import reference

R = reference()


def solve(data, lab):
    return R.answer_from(data, [])
