# Quantum Agent Bench site

The public site and leaderboard. Plain static files: no build step, no framework.

The site shows the benchmark the way a lab shows a quantum processor. The home page has the 3D
chip, the leaderboard (Ranking, Matrix and Device map views, filtered by sub-bench) and a wall
with one card per task family. Each family, study and section has its own link, such as
`#readout`, `#hard-tier` or `#limits`.

- `index.html`: the shell. `site.css` styles the home page, `page.css` the other pages.
- `app.js`: loads the data, draws the hero and the device panel, and routes the links.
- `data.js`: the data store and shared helpers. `content.js`: fixed text that is not about one
  family, such as model names and study descriptions.
- `board.js`: the leaderboard and its three views. `wall.js` and `plots.js`: the family cards and
  their thumbnail plots.
- `family.js`: the one template every family page uses. `pages.js`: the study pages, the network
  plan, the method and the citation.
- `views.js` draws what an agent sees, `charts.js` draws the results, `chip*.js` draw the 3D chip
  (three.js 0.160.0 from jsDelivr, pinned in the import map).
- `cards/`: one JSON card per task family, and `_site.json` for the sub-benches, the device parts
  and the staging count. `build_registry.py` checks the cards and writes `data/families.json`
  and `data/scores.json`.
- `data/results.json`: hard-tier numbers. `data/tracks.json`: the decoder study and the
  three-environment follow-up. `data/instances.json`: the public instances the plots use.
- `build_data.py` rebuilds `results.json` and `instances.json` from a mismatch-envs checkout.
  `build_tracks.py` rebuilds `tracks.json` from score files already in this repository.

## Add a task family

1. Copy a card in `cards/` to `<family id>.json` and fill it in. `bench` is `chip`, `qec` or
   `network`. `part` is the device part it belongs to. `state` is `public` or `development`.
2. Pick a `plot.type` that exists in `plots.js` (`iq`, `sweep`, `step`, `lattice`, `effort`). Add a
   new type there only when no existing plot fits the measurement.
3. Name the studies that scored it under `studies`. A family with no study shows as in
   development and gets no numbers.
4. Run `uv run python site/build_registry.py` and commit the card with the two generated files.

The card must never name or describe the family's unlisted change. The wall, the matrix, the
device map and the family page all read the card, so no page code changes for a new family.

## Preview

```
uv run python -m http.server 8000 --directory site
```

Then open http://localhost:8000. Opening `index.html` as a file does not work, because the page
fetches its data.

## Rebuild the data

```
uv run python site/build_data.py --envs ../mismatch-envs
```

Run it in the mismatch-envs environment (numpy, scipy, stim, pymatching). It reads the scored
results that the benchmark already wrote and does not run any agent. Commit both JSON files.

```
uv run python site/build_tracks.py
```

This one needs only the standard library. It copies the numbers in
`paper/workshop-20261111/evidence/model-pass-rates.json` and
`data/audits/three-environment-results.json`. Rerun it when either file changes.

```
uv run python site/build_registry.py
```

This one also needs only the standard library. It reads `cards/`, `data/results.json` and
`data/tracks.json`, so run it last.

## Deploy

Cloudflare Pages uses Direct Upload. Deploy the static files in `site/` to the existing project
after testing the merged commit. No build command is needed.

## Rules for this folder

- Read benchmark results from the generated data.
- Never show, plot or name a task's unlisted change. The data viewer only gets instances whose
  change fits the task's own model, as agents do.
- Keep the canary string in `index.html` and in every task file.
- Keep source files under 600 lines (AGENTS.md rule 7). Generated data is exempt.
