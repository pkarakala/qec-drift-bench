"""Write site/data/tracks.json from the score files already in this repository.

usage: uv run python site/build_tracks.py [--out site/data/tracks.json]

Reads two committed files and copies their numbers. It types no number by hand and runs no model.
- paper/workshop-20261111/evidence/model-pass-rates.json: the executable-decoder study
  (85 error-correction tasks, every supported Codex configuration).
- data/audits/three-environment-results.json: the matched follow-up (15 tasks in each of the
  three environments, 11 Codex configurations at high reasoning effort).
The hard-tier numbers on the site come from site/build_data.py, which reads a mismatch-envs checkout.
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECODER = ROOT / "paper" / "workshop-20261111" / "evidence" / "model-pass-rates.json"
FOLLOW = ROOT / "data" / "audits" / "three-environment-results.json"
EFFORTS = ["low", "medium", "high", "xhigh", "max", "ultra"]
ENVS = ["control-pulses", "readout", "error-correction"]
r1 = lambda x: round(float(x), 1)


def name(model: str) -> str:
    """gpt-6.2-astra -> GPT-6.2 Astra, as the repository README writes it."""
    head, *rest = model.split("-")
    if head != "gpt":
        return model
    if rest and rest[0][:1].isdigit():
        return f"GPT-{rest[0]}" + "".join(f" {w.capitalize()}" for w in rest[1:])
    return "GPT" + "".join(f" {w.capitalize()}" for w in rest)


def decoder() -> dict:
    src = json.loads(DECODER.read_text())
    cells, tasks = {}, set()
    for c in src["configurations"]:
        tasks.add(c["tasks"])
        cells.setdefault(c["model"], {})[c["effort"]] = dict(
            passes=c["passes"], tasks=c["tasks"], rate=r1(c["pass_rate_percent"]),
            ci=[r1(x) for x in c["interval_95_percent"]])
    if len(tasks) != 1:
        raise SystemExit(f"decoder study has mixed task counts: {sorted(tasks)}")
    best = lambda m: max(v["rate"] for v in cells[m].values())
    models = sorted(cells, key=best, reverse=True)
    return dict(source=str(DECODER.relative_to(ROOT)), tasks=tasks.pop(), efforts=EFFORTS,
                configurations=sum(len(v) for v in cells.values()),
                models=[dict(id=m, name=name(m), cells=cells[m]) for m in models])


def follow_up() -> dict:
    src = json.loads(FOLLOW.read_text())
    rows = []
    for m in src["models"]:
        p = {e: r1(m["percent"][e]) for e in ENVS}
        rows.append(dict(id=m["model"], name=name(m["model"]), percent=p,
                         ec_pass=r1(m["error_correction_joint_pass_percent"])))
    rows.sort(key=lambda r: sum(r["percent"].values()), reverse=True)
    ec = src["error_correction_diagnosis_and_repair"]
    return dict(source=str(FOLLOW.relative_to(ROOT)), effort=src["reasoning_effort"],
                rollouts=src["rollouts"], tasks_per_env=src["tasks_per_environment"],
                metrics=src["metrics"], verified=src["verified_utc"][:10], models=rows,
                ec_groups=dict(scope=ec["scope"], groups=ec["groups"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "site" / "data" / "tracks.json")
    a = ap.parse_args()
    out = dict(decoder=decoder(), structured=follow_up())
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {a.out.relative_to(ROOT)}: {out['decoder']['configurations']} decoder settings, "
          f"{len(out['structured']['models'])} follow-up models")


if __name__ == "__main__":
    main()
