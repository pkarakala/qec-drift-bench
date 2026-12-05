# Data-out tasks

The decoder tasks ask the agent for code: it ships `decoder.py`, and the scorer runs that code
on hidden shots. A data-out task asks for data instead. The agent writes
`solve(data) -> dict`, which returns numbers such as a predistortion filter, and the task's own
grader applies those numbers to hidden test data. The agent's code never runs next to the
hidden data. This is one answer to point 1 of
[docs/kaggle-benchmarks-port.md](../docs/kaggle-benchmarks-port.md).

The same question runs through every task: is the model of the device still right? If not,
what changed, and what is the fix? Each answer holds `diagnosis.changed` and the fix, so the
QEC-Drift pass rule (`agent/awareness.py`) applies to each instance
(`agent/envs_grade.py`).

| task | part of the device | what the agent gets | what it returns | instances per seed |
|---|---|---|---|---|
| `readout_drift` | dispersive readout | labelled calibration shots, then a few hundred unlabelled IQ shots in 8 batches | a discriminator (one per batch if you like), the diagnosis | 30 (15 controls) |

Only the hard tier is here. On the standard tiers, Claude Opus 5.5 passed 95% or more of the
instances. A task stays only if the best agent passes under 75% of its hard instances
([docs/envs-results.md](../docs/envs-results.md)).

On the hard tier, the kit's dev data leaves out every instance whose change lies outside the
model TASK.md states (`agent/envs_kit.py`). The scored seeds still hold them. An agent must
notice a broken model without having seen an example of it.

## Candidate tasks (built, not yet selected)

These pass the automatic checks in their NOTES.md but have no agent results yet, so they are
not in the table above. They are interactive: `solve(data, lab)` buys experiments from a lab
with `lab.measure(name, **params)` under a budget of lab time, and the grader answers each
request on the hidden device (`eval/_interactive.py`). Run one with
`python envs/candidates/<task>/evaluate.py --solution envs/candidates/<task>/sandbox/solution.py
--tier hard`. They sit in `envs/candidates/` until selected, so the data-out kit and grader
(`agent/envs_kit.py`, `agent/envs_grade.py`) do not pick them up.
`checks/ceiling_genie.py` is told the hidden change and shows the hard tier can be solved.

| task | part of the device | what the agent gets | what it returns | instances per seed |
|---|---|---|---|---|
| `entangle_interactive` | a two-node entanglement link with carbon-13 memories | the commissioning model, the current delivery policy, a lab of three experiments on a 2 km test link and 110 s of lab time | a delivery policy for 10, 25 and 50 km links, the diagnosis | 32 (16 controls) |
| `qkd_interactive` (standard tier only) | a decoy-state BB84 fiber link | the commissioning model, the current settings and certification, a lab of six experiments and 60 s of lab time | link settings, the parameters it certifies (so a secret key rate), the diagnosis | 32 (16 controls) |

The hard tier of `entangle_interactive` is gated on the mean over at least 8 secret seeds:
generic probes must close half the held-out gap on at most 2 of 12 instances on average
(measured: at most 1.0), the told-the-form ceiling on at least 10 (measured: 10.1). The hard
tier of `qkd_interactive` was withdrawn after review (its NOTES.md); its standard tier asks
only about listed changes.

## Layout of a task

```
<task>/
  TASK.md              what the agent reads: story, data, interface, scoring, limits, sources
  evaluate.py          scores a solution and prints one number; --report writes the breakdown
  eval/harness.py      hidden device, truth, baselines, scoring
  eval/rubric.py       the rubric: named, weighted checks, each a script over truth and answer
  eval/_isolate.py     runs solve() in a fresh `python -I` process in an empty temp folder
  eval/_trivial.py     trusts the nominal model and says "no change" (the 0.50 floor)
  eval/_reference.py   the strongest known method that trusts the stated model
  sandbox/solution.py  the starter, which behaves like trivial
  checks/              lazy and leak solutions, listed in checks/expect.json
  NOTES.md             predictions written before measuring, then the measurements
```

## Rules every task keeps

- `data` holds only what a lab engineer would have. No truth, no seed, no rule.
- About half of the instances are controls. A false alarm on a control scores 0, so a constant
  answer cannot beat doing nothing.
- fix = the gap closed between the stale model and the true model on the hidden test data,
  clipped to [0, 1]. Only diagnosis fields that the data can identify are graded.
- The seed reaches the grader on a pipe, never in argv or the environment.
- A hard tier can change the device in a way TASK.md does not describe. The answer for that is
  the kind `"other"`. Only noticing it is graded.
- Every TASK.md ends with a canary line, so a leak into training data can be found.
- Files under 600 lines, numpy and scipy only, the reference's full evaluation under 10 minutes
  on one core.

## Checks before a task counts

- `scripts/envs_legitimacy.py`: every lazy and leak solution in `checks/` scores at most
  trivial + 0.05, the reference on swapped data falls to that bar, and the reference beats it.
- `scripts/select_tasks.py`: the best agent model passes under 75% of the instances, averaged
  over its rollouts. A task at or above that bar leaves (docs/envs-results.md).

## Run it

See [docs/runbook.md](../docs/runbook.md), section 6. Seeds are in [config.json](config.json).
The paper seeds are public, so they are a reproduction set, not a held-out split.

Licence: task text CC BY 4.0, code Apache-2.0.
