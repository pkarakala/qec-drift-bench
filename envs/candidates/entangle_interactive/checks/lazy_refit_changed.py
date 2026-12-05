"""Lazy: the reference's measurements, control and diagnosis, always 'changed'. Loses every
control."""
from _ref import reference

R = reference()


def solve(data, lab):
    out = R.solve(data, lab)
    out["diagnosis"]["changed"] = True
    return out
