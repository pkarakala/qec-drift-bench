"""Load this environment's eval/_reference.py by path (maintainer shortcut for the checks below;
a submitted solution has no eval/ folder in a sealed run)."""
import importlib.util
import sys
from pathlib import Path


def reference():
    ev = Path(__file__).resolve().parents[1] / "eval"
    if str(ev) not in sys.path:
        sys.path.insert(0, str(ev))
    spec = importlib.util.spec_from_file_location("_entangle_interactive_reference", ev / "_reference.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
