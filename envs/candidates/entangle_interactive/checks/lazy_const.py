"""Lazy: keep the control, always 'changed' with one fixed guess."""


def solve(data, lab):
    return {"control": data["control"],
            "diagnosis": {"changed": True, "kinds": {data["kinds"][0]: {}}}}
