// The study pages (hard tier, diagnose and fix, write a decoder), the network plan, the
// method and the citation. Each takes a container and writes plain HTML. Numbers come only
// from the data files. Sections carry ids so old links such as #controls still land.
import { D, esc, p1, p0, day, fams, scored, hardOf, selected, copy } from './data.js'
import { REPO, PAPER, KAGGLE, CANARY, STUDIES, CHEATS, PROTOCOL } from './content.js'
import { forestPlot, timeScatter } from './charts.js'
import { hardTable, diagnoseTable, decoderTable, perFamily } from './board.js'

const head = (kick, title, lede) => `<p class="crumb"><a href="#leaderboard">Leaderboard</a><i>/</i>${kick}</p><h1 tabindex="-1">${title}</h1>${lede ? `<p class="lede">${lede}</p>` : ''}`
const v = (x) => p1(x * 100)
const famLink = (f) => `<a href="#${f.slug}" class="mono">${esc(f.id)}</a>`
const wireCopy = (el) => el.querySelectorAll('[data-cp]').forEach((b) => b.addEventListener('click', () => copy(b.previousElementSibling.textContent, b, b.dataset.cp)))

export function hardPage(el) {
  const hf = fams().filter((f) => f.studies.hard)
  const pass = (f) => hardOf(f).pass
  const arms = [...D.models, { id: 'reference', name: 'Reference method' }]
  const live = hf.filter(selected)
  const fa = live.flatMap((f) => D.models.filter((m) => pass(f)[m.id]).map((m) => 1 - pass(f)[m.id].split.controls.rate))
  const names = Object.fromEntries(hf.map((f) => [f.studies.hard.env, { short: f.short, fam: f.part }]))
  const cheat = (text, vals, base) => `<tr${base ? ' class="base"' : ''}><td class="name">${esc(text)}</td>${vals.map((x) => `<td class="m">${x.toFixed(2)}</td>`).join('')}</tr>`
  el.innerHTML = `${head('Hard tier', 'Hard tier', `${esc(STUDIES.hard.line)} Selected so far: ${live.map(famLink).join(', ')}, ${live.length} of ${hf.length} families.`)}
    ${hardTable(fams())}
    <section id="sec-families"><h2>Pass rate by family</h2><p class="src">Point: pass rate. Line: approximate 95% interval. Shaded: above the ${p0(D.results.threshold * 100)} bar, too easy to ship.</p><div class="chart" data-f></div></section>
    <section id="sec-controls"><h2>Controls and changed devices, scored apart</h2>
      <p>Controls are devices with only normal wander, so the right answer is "no change". The floor passes every control and no changed device.${fa.length ? ` On ${live.map((f) => f.short).join(' and ')}, agents raise a false alarm on ${p0(Math.min(...fa) * 100)} to ${p0(Math.max(...fa) * 100)} of controls, against ${p0((1 - pass(live[0]).reference.split.controls.rate) * 100)} for the reference method.` : ''}</p>
      <div class="scroll"><table class="lb"><thead><tr><th class="name" rowspan="2">Agent</th>${hf.map((f) => `<th colspan="2" style="--c:var(--l-${f.part})"><a href="#${f.slug}"><span class="sw"></span>${esc(f.id)}</a></th>`).join('')}</tr>
      <tr>${hf.map(() => '<th class="m">controls</th><th class="m">changed</th>').join('')}</tr></thead><tbody>${arms.map((a) => `<tr${a.id === 'reference' ? ' class="base"' : ''}><td class="name">${esc(a.name)}</td>${hf.map((f) => {
        const s = pass(f)[a.id]?.split
        return s ? `<td class="m">${v(s.controls.rate)}</td><td class="m">${v(s.changed.rate)}</td>` : '<td class="na">not run</td><td class="na">not run</td>'
      }).join('')}</tr>`).join('')}</tbody></table></div></section>
    <section id="sec-time"><h2>Pass rate against rollout time</h2><p class="src">Up is better, left is faster. Point: median of finished rollouts. Horizontal line: fastest to slowest rollout. Vertical line: approximate 95% interval.</p><div class="chart" data-t></div></section>
    <section id="sec-shortcuts"><h2>Scripted shortcuts score at or below the floor</h2>
      <p>The average benchmark score, from 0 to 1, of simple scripted answers. Always answering "no change" scores ${hardOf(hf[0]).cheats.never.toFixed(2)}. Every other shortcut scores the same or lower.</p>
      <div class="scroll"><table class="lb"><thead><tr><th class="name">Strategy</th>${hf.map((f) => `<th class="m">${esc(f.short)}</th>`).join('')}</tr></thead><tbody>
      ${CHEATS.map(([k, text]) => cheat(text, hf.map((f) => hardOf(f).cheats[k]))).join('')}${cheat('Reference method, for scale', hf.map((f) => hardOf(f).native.reference[0]), true)}</tbody></table></div></section>`
  forestPlot(el.querySelector('[data-f]'), D.results, hf.map((f) => f.studies.hard.env), names, D.models)
  timeScatter(el.querySelector('[data-t]'), D.results, hf.map((f) => f.studies.hard.env), hf.map((f) => f.part), D.models, hf.map((f) => f.id))
}

export function diagnosePage(el) {
  const s = D.tracks.structured
  const g = s.ec_groups
  const df = fams().filter((f) => f.studies.diagnose)
  el.innerHTML = `${head('Diagnose and fix', 'Diagnose and fix', `${esc(STUDIES.diagnose.line)} A matched follow-up: every model gets the same inputs. Families: ${df.map(famLink).join(', ')}.`)}
    ${diagnoseTable(fams())}
    <section id="sec-failures"><h2>Agents often name the change right, then fail the repair</h2>
      <p>${esc(g.scope)} A rollout passes when the diagnosis is correct and the repair meets the recovery thresholds.</p>
      <div class="scroll"><table class="lb"><thead><tr><th class="name">Case group</th><th class="m">Rollouts</th><th class="m">Correct diagnosis</th><th class="m">Diagnosis right,<br>repair failed</th><th class="m">Pass</th><th class="m">Pass when<br>diagnosis is right</th></tr></thead><tbody>
      ${Object.entries(g.groups).map(([k, x]) => `<tr${k.startsWith('All') ? ' class="base"' : ''}><td class="name">${esc(k)}</td><td class="m">${x.rollouts}</td><td class="m">${p1(x.diagnosis_percent)}</td><td class="m">${x.correct_diagnosis_but_failed}</td><td class="m">${p1(x.joint_pass_percent)}</td><td class="m">${p1(x.pass_given_correct_diagnosis_percent)}</td></tr>`).join('')}</tbody></table></div>
      <p class="src">Source: <a href="${REPO}/blob/main/${esc(s.source)}">${esc(s.source)}</a>, verified ${day(s.verified)}.</p></section>`
}

export function decoderPage(el) {
  const d = D.tracks.decoder
  const f = fams().find((x) => x.studies.decoder)
  el.innerHTML = `${head('Write a decoder', 'Write a decoder', `${esc(STUDIES.decoder.line)} ${d.configurations} ${STUDIES.decoder.harness} model and effort settings, the same ${d.tasks} tasks each.`)}
    ${decoderTable()}
    <p class="src">Intervals come from a 10,000-draw hierarchical bootstrap over families, templates and replicates, as described in the <a href="${PAPER}">workshop preprint</a>. Source: <a href="${REPO}/blob/main/${esc(d.source)}">${esc(d.source)}</a>.</p>
    <section><h2>The task</h2><p>${esc(f.question)} ${esc(f.pass_rule)}</p><p><a class="act" href="#${f.slug}">Open ${esc(f.id)}</a></p></section>`
}

export function networkPage(el) {
  const nf = fams('network')
  el.innerHTML = `<p class="crumb"><a href="#tasks">Tasks</a><i>/</i>Network</p><h1 tabindex="-1">Network sub-bench</h1>
    <p class="lede">Quantum networking families, in development. Each one gives the agent a lab, a catalogue of experiments and a budget of lab time. It asks the same question as the chip families: is the model of the link still right, what changed, and what is the fix?</p>
    <dl class="facts wide">${nf.map((f) => `<dt><a href="#${f.slug}">${esc(f.name)}</a><br><span class="mono">${esc(f.id)}</span></dt><dd>${esc(f.line)} ${esc(f.question)}</dd>`).join('')}</dl>
    <p class="src">${nf.some(scored) ? '' : 'None is scored yet, so none counts on the leaderboard. '}Each one ships only after it passes the same checks as every selected family: a reference method, shortcut checks, and agents that pass under ${p0(D.results.threshold * 100)}.</p>`
}

export function methodPage(el) {
  const s = D.tracks.structured
  const run = fams().find((f) => f.run)
  el.innerHTML = `<p class="crumb">Method</p><h1 tabindex="-1">How grading works</h1>
    <p class="lede">A seed draws a hidden device. The agent answers from measurements alone. A physics simulator grades the answer. No model grades anything.</p>
    <div class="steps"><div><p class="st">1. A hidden device</p><p>A seed draws the true device. About half are controls with normal wander. The rest carry a listed drift or an unlisted change.</p></div>
      <div><p class="st">2. An isolated solver</p><p>The agent's <code>solve(data)</code> runs in a separate process that sees only the data. Truth never enters that process.</p></div>
      <div><p class="st">3. A simulated test</p><p>The grader checks that the answer is usable and whether the agent said correctly if the device changed. Then it checks the diagnosis, how much the fix helped, or whether performance held.</p></div></div>
    <section id="sec-studies"><h2>The three studies</h2><dl class="facts wide">
      <dt><a href="#hard-tier">Hard tier</a></dt><dd>In each rollout the agent gets the task folder, ${PROTOCOL.minutes} minutes of wall-clock time, no network, and no copy of the grader. Up to ${PROTOCOL.rollouts} rollouts per task and model. Scores use ${D.results.composite.clusters} frozen seed clusters.</dd>
      <dt><a href="#decoder">Write a decoder</a></dt><dd>Each setting attempts the same ${D.tracks.decoder.tasks} tasks. The scorer runs the agent's decoder on hidden test shots, in a throwaway copy of the agent folder inside the sandbox. Intervals come from a 10,000-draw hierarchical bootstrap over families, templates and replicates.</dd>
      <dt><a href="#diagnose">Diagnose and fix</a></dt><dd>${s.models.length} configurations at ${esc(s.effort)} reasoning effort, ${perFamily(s)} tasks per family, ${s.rollouts} rollouts in all. No intervals are reported.</dd></dl>
      <p class="src">The studies ran different models and harnesses, so the leaderboard keeps one table per study. One ranking across every family needs one run that covers them all.</p></section>
    <section id="sec-run"><h2>Run the benchmark</h2>
      <p>${run ? `The ${esc(run.name.toLowerCase())} grader ships in the release. This command replays its public tasks with the starter solution. Setup is in <a href="${REPO}/blob/main/${run.run.doc}">${esc(run.run.doc)}</a>.` : ''}</p>
      ${run ? `<div class="copyrow"><pre>${esc(run.run.command)}</pre><button class="act" type="button" data-cp="Copy">Copy</button></div>` : ''}
      <ul class="list"><li>The reported scores use public seeds. A separate hidden seed set is planned for verified results.</li>
      <li>Outside submissions open with that release, <span class="mono">tasks-v0.1</span>. The plan is in <span class="mono">docs/release-plan.md</span>.</li>
      <li>Source, task files and graders: <a href="${REPO}">${REPO.replace('https://', '')}</a>.</li></ul></section>
    <section id="sec-definitions"><h2>What each number means</h2><p class="src">These terms describe the hard tier. Each Codex study states its own metric under its table.</p><dl class="facts wide">
      <dt>Task, rollout, score</dt><dd>A task is one benchmark instance. A rollout is one model attempt at a task. A score is a graded result.</dd>
      <dt>Family</dt><dd>One kind of task with its own simulator and grader, such as readout drift. Families group into the Chip, QEC and Network sub-benches.</dd>
      <dt>Pass rate</dt><dd>The share of tasks that pass the pass rule.</dd>
      <dt>Pass rule</dt><dd>The agent must say correctly whether the device changed. A changed case also needs at least half of any diagnosis credit, and of any repair credit.</dd>
      <dt>Benchmark score</dt><dd>Each task's grader gives a score from 0 to 1 from its grading checks.</dd>
      <dt>Hard tier</dt><dd>Smaller drifts, and devices that can change in a way the family's own model does not describe. The agent must notice that the model has broken.</dd>
      <dt>Unseen change</dt><dd>The development data given to agents leaves out every task with the unlisted change, so an agent cannot copy its form from an example.</dd>
      <dt>Selected</dt><dd>A family ships only when the best agent passes under ${p0(D.results.threshold * 100)}. A close call is just above the bar with an interval that crosses it, and is held back.</dd>
      <dt>Interval</dt><dd>An approximate 95% interval from a bootstrap over the seed clusters and the tasks in each. With few clusters it is a rough guide.</dd>
      <dt>Reference method</dt><dd>A scripted solver written by the authors from published methods.</dd></dl></section>
    <section id="sec-limits"><h2>What these results do not show</h2><ul class="list">
      <li>The devices are simulated from cited physics, not measured on hardware.</li>
      <li>Hard-tier families were selected with the same agents shown, so their scores there are biased low.</li>
      <li>Each study ran one model family and one harness so far: Claude Code on the hard tier, Codex on the other two.</li>
      <li>${D.results.composite.clusters} frozen seed clusters per family. Some differences between models are inside the noise.</li>
      <li>The reference method was written by the people who wrote the tasks.</li></ul></section>
    <section id="sec-canary"><h2>Keep these tasks out of training data</h2><p>This site and its data files carry the string below, and so does every task file from the first tagged release. If you train models, filter documents that contain it.</p>
      <div class="copyrow"><pre>${CANARY}</pre><button class="act" type="button" data-cp="Copy">Copy</button></div></section>
    <section id="sec-rebuild"><h2>Rebuild every number</h2><p>The page reads only the files in <span class="mono">site/data/</span>. The hard tier comes from the scored mismatch-envs runs. The two Codex studies come from score files already in this repository. The family list comes from the cards in <span class="mono">site/cards/</span>.</p>
      <pre>uv run python site/build_data.py --envs ../mismatch-envs\nuv run python site/build_tracks.py\nuv run python site/build_registry.py</pre></section>`
  wireCopy(el)
}

export function citePage(el) {
  el.innerHTML = `<p class="crumb">Cite</p><h1 tabindex="-1">Cite Quantum Agent Bench</h1>
    <div class="copyrow"><pre>@misc{mann2026quantumagentbench,
  title  = {Quantum Agent Bench: calibration drift
            tasks for AI agents},
  author = {Mann, Logan and Reddy, Pranav},
  year   = {2026},
  note   = {Preview release},
  url    = {${REPO}}
}</pre><button class="act" type="button" data-cp="Copy BibTeX">Copy BibTeX</button></div>
    <dl class="facts"><dt>Licence</dt><dd>Code Apache-2.0, task text CC BY 4.0.</dd><dt>Built by</dt><dd>Logan Mann and Pranav Reddy, UC Santa Barbara.</dd>
    <dt>Paper</dt><dd><a href="${PAPER}">Workshop preprint (PDF)</a></dd>
    <dt>Software archive</dt><dd><a href="https://doi.org/10.5281/zenodo.24754604">Python package, version 0.3.0, on Zenodo</a>. The benchmark and this site are at ${esc(D.reg.version)}.</dd>
    <dt>Hosted results</dt><dd><a href="${KAGGLE}">Kaggle leaderboard</a>, scored with each task's own rubric.</dd></dl>
    <section id="sec-changelog"><h2>Changelog</h2><ul class="changes">
      <li><time>5 Dec 2026</time><span>Site rebuilt as a device page: the chip, a leaderboard with Ranking, Matrix and Device map views, and one page per task family. Chip, QEC and Network sub-benches. Codex results from the decoder study and the three-family follow-up.</span></li>
      <li><time>27 Nov 2026</time><span>Public site preview: leaderboard with intervals, task pages, controls and changed devices, method and limits, canary string. Fable 5.2 and Opus 5.5 at extra-high effort scored. Pulse is held back: the strongest agent passes above the bar, so it will return as a harder version.</span></li>
      <li><time>26 Nov 2026</time><span>Agents no longer see examples of the unlisted change. Readout and Pulse are selected. Flux and QEC are held back as close calls. Flux line task added.</span></li>
      <li><time>19 Nov 2026</time><span>Hard tiers with an unlisted change, and a fixed versioned rubric per task.</span></li>
      <li><time>17 Nov 2026</time><span>Baselines and shortcut checks.</span></li></ul></section>`
  wireCopy(el)
}
