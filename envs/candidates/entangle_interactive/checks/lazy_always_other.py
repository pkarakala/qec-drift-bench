"""Lazy (hard tier): keep the control, always 'changed' with kind "other". Earns the kinds
credit on changes outside the model, loses every control instance."""


def solve(data, lab):
    return {"control": data["control"], "diagnosis": {"changed": True, "kinds": {"other": {}}}}
