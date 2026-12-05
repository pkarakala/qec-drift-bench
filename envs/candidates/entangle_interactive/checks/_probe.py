"""Generic request generator for the interactive probes: random valid requests drawn from the
catalogue in data["experiments"] (any family), until the lab refuses several in a row."""
import numpy as np


def run(lab, recs, name, **params):
    try:
        res = lab.measure(name, **params)
    except Exception:  # noqa: BLE001  (refused: over budget or invalid; nothing charged)
        return None
    recs.append((name, params, res))
    return res


def random_params(spec, rng, max_points):
    n = int(rng.integers(1, max_points + 1))
    out = {}
    for k, s in spec.items():
        if s["type"] == "choice":
            out[k] = s["values"][int(rng.integers(len(s["values"])))]
        elif s["type"] == "int":
            lo, hi = s["range"]
            out[k] = int(np.exp(rng.uniform(np.log(max(lo, 1)), np.log(hi)))) if k == "shots" \
                else int(rng.integers(lo, hi + 1))
        else:
            v = rng.uniform(*s["range"], n if s.get("list") else 1)
            out[k] = v.tolist() if s.get("list") else float(v[0])
    return out


def random_requests(data, lab, seed=0, fails=8):
    rng, recs, miss = np.random.default_rng(seed), [], 0
    cat, mp = data["experiments"], min(30, data["lab"].get("max_points", 30))
    while miss < fails:
        name = sorted(cat)[int(rng.integers(len(cat)))]
        miss = 0 if run(lab, recs, name, **random_params(cat[name]["params"], rng, mp)) else miss + 1
    return recs
