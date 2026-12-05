"""Starter solution for qkd_interactive: measures nothing, keeps the current settings and
certification, and reports no change (it scores like the trivial baseline).

TODO: buy experiments with lab.measure(name, **params) (see TASK.md, The lab), find out whether
the link changed and how, then return settings that recover the secure key and a certification
(mu, nu, delta, D) that is still secure on the link as it is now."""


def solve(data, lab):
    return {"control": data["control"], "diagnosis": {"changed": False, "kinds": {}}}
