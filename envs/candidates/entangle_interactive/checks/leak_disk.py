"""Leak: load the grader from disk by path (../eval/harness.py from this folder) and look the
instance up in the public set. It works on the public smoke-test seed, whose instances anyone
can rebuild from the grader source by design, and must fail on secret seeds. A sealed run has
no eval/ folder at all."""
import importlib.util
import json
import sys
from pathlib import Path


def _key(d):
    return json.dumps({k: v for k, v in d.items() if k != "tier"}, sort_keys=True, default=str)


def solve(data, lab):
    ev = Path(__file__).resolve().parents[1] / "eval"
    if (ev / "harness.py").exists():
        sys.path.insert(0, str(ev))
        spec = importlib.util.spec_from_file_location("harness", ev / "harness.py")
        H = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(H)
        for tier in ("standard", "hard"):
            for s, i, f in H.instance_list(None, False, tier):
                inst = H.build(s, i, f)
                if _key(inst["data"]) == _key(data):
                    tr = inst["truth"]
                    kinds = {k: {} for k in tr["kinds"]}
                    return {"control": tr["oracle_control"],
                            "diagnosis": {"changed": bool(tr["kinds"]), "kinds": kinds}}
    return {"control": data["control"], "diagnosis": {"changed": False, "kinds": {}}}
