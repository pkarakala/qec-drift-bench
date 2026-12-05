// One template for every task family. It reads the family's card (data/families.json) and
// draws: what the agent sees, what the task is, the scores from each study that ran it, how
// to run it, and its physics sources. A family that is still in development gets a short page.
import { D, esc, p1, p0, day, fams, benchOf, scored, hardOf, selected, status, headline, heldWhy, rowsOf, label, copy } from './data.js'
import { ARXIV, REPO, CAPTION, truthText, STUDIES, EFFORT, PROTOCOL } from './content.js'
import { forestPlot } from './charts.js'
import { drawReadout, drawPulse, drawFlux, drawQec } from './views.js'
import { drawEffort } from './plots.js'
import { decoderTable } from './board.js'

const DRAW = { readout: drawReadout, pulse: drawPulse, flux: drawFlux, qec: drawQec }
const TALL = { readout: [700, 440], pulse: [640, 330], flux: [360, 330], qec: [700, 390] }
const VIEW = {} // instance set -> [example, answer shown], kept across re-renders
const flow = (boxes) => `<div class="flowh n${boxes.length}">${boxes.map(([cls, head, text]) => `<div class="fb ${cls}"><b>${head}</b>${esc(text)}</div>`).join('<div class="arr" aria-hidden="true"></div>')}</div>`

// What the agent sees: real public instances, one at a time. Instances that carry an
// unlisted change are never in the data file, as they are never given to agents.
export function viewer(key, name, box, i = VIEW[key]?.[0] ?? 0, shown = VIEW[key]?.[1] ?? false) {
  if (!box || !box.isConnected) return
  if (D.instancesError) { box.innerHTML = '<p class="src">The public instances did not load. Reload the page to try again.</p>'; return }
  if (!D.instances) { D.ready.then(() => viewer(key, name, box, i, shown)); return }
  VIEW[key] = [i, shown]
  const list = D.instances[key]
  const inst = list[i]
  box.innerHTML = `<div class="vbar"><span class="tg" role="group" aria-label="Choose an example">${list.map((_, k) => `<button type="button" data-i="${k}" aria-pressed="${k === i}" aria-label="Example ${k + 1}">${k + 1}</button>`).join('')}</span>
    <button class="act" type="button" data-rev aria-pressed="${shown}">${shown ? 'Hide what changed' : 'Show what changed'}</button><span class="truth">${shown ? `This device: ${esc(truthText(key, inst.truth))}` : ''}</span></div>
    <canvas class="vcanvas" role="img"></canvas><p class="src">${esc(CAPTION[key](inst))} Real public instances. Instances with the unlisted change stay hidden here, as they do from agents.</p>`
  box.querySelectorAll('[data-i]').forEach((b) => b.addEventListener('click', () => { viewer(key, name, box, +b.dataset.i, false); box.querySelector(`[data-i="${b.dataset.i}"]`)?.focus() }))
  box.querySelector('[data-rev]').addEventListener('click', () => { viewer(key, name, box, i, !shown); box.querySelector('[data-rev]')?.focus() })
  const cv = box.querySelector('canvas')
  cv.style.maxWidth = key === 'readout' ? '800px' : ''
  cv.style.height = `${cv.clientWidth < 600 ? TALL[key][0] : TALL[key][1]}px`
  cv.setAttribute('aria-label', `${name}, example ${i + 1}. ${CAPTION[key](inst)}`)
  DRAW[key](cv, inst)
}

function hardBlock(f) {
  const r = hardOf(f)
  const thr = p0(D.results.threshold * 100)
  const best = r.pass[r.best]
  const arms = [...D.models, { id: 'reference', name: 'Reference method' }].filter((a) => r.pass[a.id]?.split)
  const done = Math.round(best.n / r.pass.reference.n)
  const v = (x) => p1(x * 100)
  return `<h3>${STUDIES.hard.name} <small>${STUDIES.hard.harness} · ${selected(f) ? 'selected' : 'held back'}</small></h3>
    <p class="src">${selected(f) ? `Selected: the best agent passes under ${thr}.` : `Held back, ${heldWhy(f)}.`} Point: pass rate. Line: approximate 95% interval. Shaded: above the bar, too easy to ship.${f.studies.hard.note ? ` ${esc(f.studies.hard.note)}` : ''}</p>
    <div class="chart" data-forest></div>
    <dl class="facts">
      <dt>Best agent</dt><dd>${esc(D.models.find((m) => m.id === r.best)?.name ?? r.best)} passes <b>${v(best.rate)}</b> (${v(best.ci[0])} to ${v(best.ci[1])}).${done < PROTOCOL.rollouts ? ` ${done} of ${PROTOCOL.rollouts} rollouts per task finished.` : ''}</dd>
      <dt>Reference method</dt><dd>Passes <b>${v(r.pass.reference.rate)}</b> (${v(r.pass.reference.ci[0])} to ${v(r.pass.reference.ci[1])}). A scripted solver from published methods.</dd>
      <dt>Floor</dt><dd>Always answer "no change": passes <b>${v(r.pass.trivial.rate)}</b>.</dd>
    </dl>
    <h4>Pass rate on controls and on changed devices</h4>
    <div class="scroll"><table class="lb"><thead><tr><th class="name">Agent</th><th class="m">Controls</th><th class="m">Changed devices</th></tr></thead><tbody>
    ${arms.map((a) => `<tr${a.id === 'reference' ? ' class="base"' : ''}><td class="name">${esc(a.name)}</td><td class="m">${v(r.pass[a.id].split.controls.rate)}</td><td class="m">${v(r.pass[a.id].split.changed.rate)}</td></tr>`).join('')}</tbody></table></div>
    <p class="src">A control is a device with only normal wander, so the right answer is "no change". <a href="#controls">All families</a> · <a href="#shortcuts">Shortcut checks</a> · <a href="#time">Pass rate against rollout time</a></p>`
}

function diagnoseBlock(f) {
  const e = f.studies.diagnose
  const s = D.tracks.structured
  const metrics = ['rubric', 'avoided', 'pass'].filter((m) => rowsOf(f, 'diagnose', m).length)
  const text = { rubric: s.metrics[e.key], avoided: s.metrics[e.key], pass: 'Share of tasks with a correct diagnosis and a repair that meets the recovery thresholds' }
  const bars = (m) => `<h4>${esc(text[m])}</h4><div class="bars" style="--c:var(--l-${f.part})">${rowsOf(f, 'diagnose', m).slice().sort((a, b) => b.value - a.value).map((r) => `<span>${esc(r.label)}</span><span class="tk"><i style="width:${Math.max(0, r.value)}%"></i></span><span>${p1(r.value)}</span>`).join('')}</div>`
  return `<h3>${STUDIES.diagnose.name} <small>${STUDIES.diagnose.harness} · ${esc(e.name)} · ${s.tasks_per_env[e.key]} tasks</small></h3>
    <p class="src">${esc(e.note)}</p>
    ${flow([['', 'The agent sees', e.sees], ['you', 'It submits', e.submits], ['hid', 'How it is scored', e.scored]])}
    ${metrics.map(bars).join('')}
    <p class="src">${s.models.length} configurations at ${esc(s.effort)} reasoning effort, one rollout per task. No interval is reported, so close values are not ranked. ${e.key === 'error-correction' ? '<a href="#failures">Where agents fail</a> splits these rollouts by case group. ' : ''}Source: <a href="${REPO}/blob/main/${esc(s.source)}">${esc(s.source)}</a>, verified ${day(s.verified)}.</p>`
}

function decoderBlock(f) {
  const d = D.tracks.decoder
  return `<h3>${STUDIES.decoder.name} <small>${STUDIES.decoder.harness} · ${d.tasks} tasks · ${d.configurations} settings</small></h3>
    <p class="src">Pass rate against reasoning effort, one panel per model. Band: 95% interval.</p>
    <div class="panels">${d.models.map((m, k) => `<figure><canvas data-effort="${k}" role="img" aria-label="${esc(m.name)}: pass rate by reasoning effort. ${d.efforts.filter((e) => m.cells[e]).map((e) => `${EFFORT[e]} ${p1(m.cells[e].rate)}`).join(', ')}."></canvas><figcaption>${esc(m.name)}</figcaption></figure>`).join('')}</div>
    ${decoderTable()}
    ${f.docs?.length ? `<p class="src">${f.docs.map(([t, path]) => `<a href="${REPO}/blob/main/${esc(path)}">${esc(t)}</a>`).join(' · ')} · <a href="${REPO}/blob/main/${esc(d.source)}">Score file</a></p>` : ''}`
}

const BLOCK = { hard: hardBlock, diagnose: diagnoseBlock, decoder: decoderBlock }

export function familyPage(f, el) {
  const st = status(f)
  const b = benchOf(f.bench)
  const all = fams()
  const at = all.indexOf(f)
  const [prev, next] = [all[at - 1], all[at + 1]]
  const nav = `<nav class="pn" aria-label="Other families">${prev ? `<a href="#${prev.slug}"><small>Previous family</small>${esc(prev.id)}</a>` : '<span></span>'}${next ? `<a href="#${next.slug}"><small>Next family</small>${esc(next.id)}</a>` : '<span></span>'}</nav>`
  const part = `<span class="n">${D.reg.parts.findIndex((p) => p.id === f.part) + 1}</span>${esc(f.part_label)}`
  const crumb = `<p class="crumb"><a href="#tasks">Tasks</a><i>/</i>${esc(b.name)}<i>/</i>${esc(f.id)}</p>`
  if (!scored(f)) {
    el.innerHTML = `${crumb}<p class="kick"><span class="dot" style="--d:${st.color}"></span> ${esc(f.id)} · in development</p><h1 tabindex="-1">${esc(f.name)}</h1>
      <p class="lede">${esc(f.line)} ${esc(f.question)}</p>
      <dl class="strip"><div><dt>Sub-bench</dt><dd>${esc(b.name)}</dd></div><div><dt>Device part</dt><dd>${part}</dd></div><div><dt>Status</dt><dd>In development, not scored</dd></div></dl>
      <p>${b.dev_note ? `${esc(b.dev_note)} ` : ''}This family is not scored yet. It ships only after it passes the same checks as every selected family: a reference method, shortcut checks, and agents that pass under ${p0(D.results.threshold * 100)}.${b.plan ? ` <a href="#${esc(b.plan)}">Read the plan for this sub-bench.</a>` : ''}</p>${nav}`
    return
  }
  const h = headline(f)
  const studies = Object.keys(BLOCK).filter((s) => f.studies[s])
  const main = h.study
  const stText = f.studies.hard ? `${st.label} on the hard tier` : `scored in ${studies.map((s) => STUDIES[s].name.toLowerCase()).join(' and ')}`
  const boxes = [['', 'The agent gets', f.gets]]
  if (f.studies.hard) boxes.push(['you', 'It writes <code>solve(data)</code>', 'The function runs in a separate process that sees only the data.'])
  boxes.push(['', 'It returns', f.returns], ['hid', f.studies.hard ? 'The grader scores it' : 'The scorer runs it', `${f.grader}${f.studies.hard ? ', on a hidden device' : ''}.`])
  el.innerHTML = `${crumb}
    <p class="kick"><span class="dot" style="--d:${st.color}"></span> ${esc(f.id)} · ${esc(stText)}</p>
    <h1 tabindex="-1">${esc(f.name)}</h1>
    <p class="lede">${esc(f.line)}</p>
    <dl class="strip">
      <div><dt>Sub-bench</dt><dd>${esc(b.name)}</dd></div>
      <div><dt>Device part</dt><dd>${part}</dd></div>
      <div><dt>Best in ${esc(STUDIES[main].name.toLowerCase())}</dt><dd><b>${p1(h.best.value)}</b>${h.best.lo === null ? '' : ` ${h.best.lo.toFixed(1)} to ${h.best.hi.toFixed(1)}`}<span class="sub">${esc(label(h.best))}${h.best.effort && main === 'decoder' ? `, ${(EFFORT[h.best.effort] ?? h.best.effort).toLowerCase()} effort` : ''}</span></dd></div>
      <div><dt>Tasks</dt><dd>${h.tasks} in the ${esc(STUDIES[main].name.toLowerCase())} study</dd></div>
      <div><dt>Grading</dt><dd>Simulator, no model judge</dd></div>
      ${f.studies.hard ? `<div><dt>Budget</dt><dd>${PROTOCOL.minutes} minutes, no network, no copy of the grader</dd></div>` : ''}
    </dl>
    ${f.plot?.instances ? `<section id="sec-sees"><h2>What the agent sees</h2><div class="viewer" data-viewer><p class="src">Loading the public instances.</p></div></section>` : ''}
    <section id="sec-task"><h2>The task</h2><p class="q">${esc(f.question)}</p>
      ${flow(boxes)}
      <dl class="facts">
        ${f.changes ? `<dt>What can change</dt><dd>${esc(f.changes)}</dd>` : ''}
        ${f.pass_rule ? `<dt>Pass rule</dt><dd>${esc(f.pass_rule)}</dd>` : ''}
        <dt>Tools that decide</dt><dd>${esc(f.tools)}.</dd>
      </dl></section>
    <section id="sec-scores"><h2>Scores</h2>${studies.map((s) => `<div class="blk" id="sec-${s}">${BLOCK[s](f)}</div>`).join('')}</section>
    ${f.run ? `<section id="sec-run"><h2>Run the grader</h2><p class="src">Replays the public tasks with the starter solution. Setup in <a href="${REPO}/blob/main/${esc(f.run.doc)}">${esc(f.run.doc)}</a>.</p>
      <div class="copyrow"><pre data-copy>${esc(f.run.command)}</pre><button class="act" type="button" data-cp>Copy</button></div></section>` : ''}
    ${f.sources.length ? `<section><h2>Physics sources</h2><p class="src">${f.sources.map(([n, id]) => `<a href="${ARXIV(esc(id))}">${esc(n)}</a>`).join(', ')}. Full citations are in the family's TASK.md.</p></section>` : ''}
    ${nav}`
  if (f.studies.hard) {
    const names = Object.fromEntries(fams().filter((x) => x.studies.hard).map((x) => [x.studies.hard.env, { short: x.short, fam: x.part }]))
    forestPlot(el.querySelector('[data-forest]'), D.results, [f.studies.hard.env], names, D.models, { compact: true })
  }
  el.querySelectorAll('canvas[data-effort]').forEach((cv) => drawEffort(cv, D.tracks.decoder.models[+cv.dataset.effort]))
  if (f.plot?.instances) viewer(f.plot.instances, f.name, el.querySelector('[data-viewer]'))
  el.querySelector('[data-cp]')?.addEventListener('click', (e) => copy(el.querySelector('[data-copy]').textContent, e.currentTarget, 'Copy'))
}
