"""Starter solution for entangle_interactive. Edit freely; keep the solve(data, lab) -> dict interface.
As shipped it behaves like the trivial baseline: it measures nothing and keeps the control.

lab.measure(name, **params) runs one experiment from data["experiments"] on the device and
returns its result dict; it raises an exception (and charges nothing) if the request is over
the remaining budget or outside the catalogue. lab.spent and lab.left give the budget used and
left after the last request. For development, local_lab.py in this folder gives a lab on the
nominal device (TASK.md, "Local lab")."""


def solve(data, lab):
    control = data["control"]  # chosen at the last calibration, from data["nominal"]

    # TODO: choose experiments (data["experiments"], data["budget_s"]) and run them with
    #       lab.measure(...); compare the results with what data["nominal"] predicts.
    # TODO: decide whether the device changed, and how (TASK.md), and return the control that
    #       works best on the device as it is now.
    return {"control": control, "diagnosis": {"changed": False, "kinds": {}}}
