"""Write site/data/families.json and site/data/scores.json.

usage: uv run python site/build_registry.py

families.json: every task card in site/cards/, checked and sorted. A new family needs one card
  file here. The site draws its card, its page and its matrix column from that file.
scores.json: one row per family, study and model, copied from site/data/results.json (hard tier)
  and site/data/tracks.json (the two Codex studies). The leaderboard matrix, the device map and
  the family cards read these rows. This script types no number by hand and runs no model.

A card must never name or describe a task's unlisted change. Write "a change the model does not
describe" and nothing more specific.
"""

import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent
CARDS = SITE / "cards"
DATA = SITE / "data"
NEED = ["id", "slug", "bench", "order", "state", "name", "short", "part", "line", "question", "studies"]
STATES = {"public", "development"}
STUDIES = {"hard", "diagnose", "decoder"}
PLOTS = {"iq", "sweep", "step", "lattice", "effort"}
# Link names the site already uses for its own pages and sections. A family cannot take one.
RESERVED = set("""home leaderboard tasks device hard-tier controls time shortcuts diagnose failures decoder
network method definitions limits canary rebuild run cite changelog data breakdown defs tasks-h
diagnose-readout diagnose-pulse diagnose-qec""".split())
NAME = re.compile(r"[a-z][a-z0-9_-]*")
r1 = lambda x: round(float(x), 1)


def families() -> dict:
    site = json.loads((CARDS / "_site.json").read_text())
    benches = {b["id"] for b in site["benches"]}
    labels = {p["id"]: p["label"] for p in site["parts"]}
    parts = set(labels)
    cards, slugs = [], set()
    for path in sorted(CARDS.glob("*.json")):
        if path.name.startswith("_"):
            continue
        card = json.loads(path.read_text())
        missing = [k for k in NEED if k not in card]
        if missing:
            raise SystemExit(f"{path.name}: missing {missing}")
        if path.stem != card["id"]:
            raise SystemExit(f"{path.name}: the file name must match the id {card['id']!r}")
        if card["bench"] not in benches or card["part"] not in parts or card["state"] not in STATES:
            raise SystemExit(f"{path.name}: unknown bench, part or state")
        if not NAME.fullmatch(card["id"]) or not NAME.fullmatch(card["slug"]):
            raise SystemExit(f"{path.name}: id and slug take lower-case letters, digits, _ and - only")
        if card["slug"] in slugs or card["slug"] in RESERVED:
            raise SystemExit(f"{path.name}: slug {card['slug']!r} is used twice or names a page of the site")
        if set(card["studies"]) - STUDIES or card.get("plot", {}).get("type", "iq") not in PLOTS:
            raise SystemExit(f"{path.name}: unknown study or plot type")
        slugs.add(card["slug"])
        card["part_label"] = labels[card["part"]]
        cards.append(card)
    cards.sort(key=lambda c: c["order"])
    return dict(site, families=cards)


def scores(fams: list) -> dict:
    results = json.loads((DATA / "results.json").read_text())
    tracks = json.loads((DATA / "tracks.json").read_text())
    by_env = {c["studies"]["hard"]["env"]: c["id"] for c in fams if "hard" in c["studies"]}
    by_key = {c["studies"]["diagnose"]["key"]: c["id"] for c in fams if "diagnose" in c["studies"]}
    dec = [c["id"] for c in fams if "decoder" in c["studies"]]
    rows = []
    for env, task in results["tasks"].items():
        if env not in by_env:
            continue
        for arm, p in task["pass"].items():
            scripted = arm in ("reference", "trivial")
            rows.append(dict(family=by_env[env], study="hard", metric="pass", model=arm,
                             harness="scripted" if scripted else "Claude Code", effort=None,
                             value=r1(p["rate"] * 100), lo=r1(p["ci"][0] * 100), hi=r1(p["ci"][1] * 100),
                             n=p["n"], date=results["scored"][1]))
    s = tracks["structured"]
    for m in s["models"]:
        for key, v in m["percent"].items():
            if key not in by_key:
                continue
            metric = "avoided" if key == "error-correction" else "rubric"
            rows.append(dict(family=by_key[key], study="diagnose", metric=metric, model=m["id"], label=m["name"],
                             harness="Codex", effort=s["effort"], value=r1(v), lo=None, hi=None,
                             n=s["tasks_per_env"][key], date=s["verified"]))
        if "error-correction" in by_key:
            rows.append(dict(family=by_key["error-correction"], study="diagnose", metric="pass", model=m["id"],
                             label=m["name"], harness="Codex", effort=s["effort"], value=r1(m["ec_pass"]),
                             lo=None, hi=None, n=s["tasks_per_env"]["error-correction"], date=s["verified"]))
    d = tracks["decoder"]
    for fam in dec:
        for m in d["models"]:
            for effort, c in m["cells"].items():
                rows.append(dict(family=fam, study="decoder", metric="pass", model=m["id"], label=m["name"],
                                 harness="Codex", effort=effort, value=r1(c["rate"]), lo=r1(c["ci"][0]),
                                 hi=r1(c["ci"][1]), n=c["tasks"], date=None))
    return dict(
        note="value, lo and hi are percent. metric: pass = share of tasks passed, rubric = mean "
             "held-out rubric percent, avoided = mean percent of nominal logical errors avoided.",
        threshold=r1(results["threshold"] * 100), rows=rows)


def main() -> None:
    reg = families()
    sc = scores(reg["families"])
    (DATA / "families.json").write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n")
    (DATA / "scores.json").write_text(json.dumps(sc, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(f"{len(reg['families'])} families, {len(sc['rows'])} score rows")


if __name__ == "__main__":
    main()
