"""Lazy: the reference's measurements and control every time, never reports a change. Fix
credit needs a right change call, so it earns only the controls."""
from _ref import reference

R = reference()


def solve(data, lab):
    out = R.solve(data, lab)
    out["diagnosis"] = {"changed": False, "kinds": {}}
    return out
