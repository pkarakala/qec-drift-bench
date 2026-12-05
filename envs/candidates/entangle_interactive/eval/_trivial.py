"""No-effort baseline: measure nothing, keep the current control, report no change.
Licence: Apache-2.0."""


def solve(data, lab):
    return {"control": data["control"], "diagnosis": {"changed": False, "kinds": {}}}
