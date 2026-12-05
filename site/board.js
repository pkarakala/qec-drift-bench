// The leaderboard block: a sub-bench filter, three views (Ranking, Matrix, Device map) and,
// inside Ranking, one table per study. The three studies ran different models, harnesses and
// tasks, so they are never merged into one ranking. Every number comes from the data files.
import { D, S, esc, p1, p0, day, fams, benchOf, scored, hardOf, selected, status, headline, heldWhy, primary, rowsOf, label } from './data.js'
import { STUDIES, STUDY_ORDER, PENDING, EFFORT, REPO, PROTOCOL } from './content.js'
import { benchChips } from './wall.js'

const MAX_COLS = 5 // more family columns than this move to the Matrix view
const VIEWS = [['ranking', 'Ranking'], ['matrix', 'Matrix'], ['map', 'Device map']]
const colour = (f) => `var(--l-${f.part})`
// Rank as on arena leaderboards: 1 plus the number of agents whose interval sits wholly above.
const ranks = (ids, at) => Object.fromEntries(ids.map((a) => [a, 1 + ids.filter((b) => at(b).ci[0] > at(a).ci[1]).length]))
const famHead = (f, text, small) => `<th class="m" style="--c:${colour(f)}"><a href="#${f.slug}"><span class="sw"></span>${esc(text)}</a>${small ? `<small>${esc(small)}</small>` : ''}</th>`
const bar = (v, c) => `<span class="cellbar" style="--c:${c}"><i style="width:${Math.max(0, Math.min(100, v))}%"></i></span>`
const span = (lo, hi) => `<span class="sub">${lo.toFixed(1)} to ${hi.toFixed(1)}</span>`

export const perFamily = (s) => { const n = [...new Set(Object.values(s.tasks_per_env))].sort((a, b) => a - b); return n.length === 1 ? n[0] : `${n[0]} to ${n.at(-1)}` }

function studiesIn(scope) {
  return STUDY_ORDER.filter((s) => scope.some((f) => f.studies[s]))
}
function defaultStudy(scope) {
  const have = studiesIn(scope)
  if (scope.some(selected)) return 'hard'
  return ['decoder', 'diagnose', 'hard'].find((s) => have.includes(s)) ?? null
}

// Hard tier. Agents are ranked on the selected families only. Held-back families are shown
// beside them, without a highlight, and do not count. A sub-bench that holds only part of
// the selected set shows its families unranked, because the interval covers the whole set.
export function hardTable(scope) {
  const R = D.results
  const thr = R.threshold * 100
  const hf = scope.filter((f) => f.studies.hard)
  if (!hf.length) return ''
  const live = hf.filter(selected)
  const held = hf.filter((f) => !selected(f))
  const pass = (f) => hardOf(f).pass
  const whole = live.length === R.composite.tasks.length && live.every((f) => R.composite.tasks.includes(f.id))
  const ranked = live.length === 1 || (live.length > 1 && whole)
  const main = (id) => {
    if (live.length === 1) return pass(live[0])[id]
    return R.composite.arms[id] && { rate: R.composite.arms[id].mean, ci: R.composite.arms[id].ci }
  }
  const shown = ranked && live.length === 1 ? held : hf
  const cols = shown.length <= MAX_COLS ? shown : ranked ? [] : [...live, ...held].slice(0, MAX_COLS)
  const order = ranked ? (id) => main(id)?.rate ?? -1 : (id) => pass(hf[0])[id]?.rate ?? -1
  const ids = D.models.map((m) => m.id).filter((id) => (ranked ? main(id) : hf.some((f) => pass(f)[id]))).sort((a, b) => order(b) - order(a))
  const rk = ranked ? ranks(ids, main) : {}
  const name = Object.fromEntries(D.models.map((m) => [m.id, m.name]))
  const roll = (f, id) => (pass(f)[id] ? Math.round(pass(f)[id].n / pass(f).reference.n) : 0)
  const few = (f, id) => roll(f, id) > 0 && roll(f, id) < PROTOCOL.rollouts
  const mins = (id) => {
    const w = (ranked ? live : hf).flatMap((f) => pass(f)[id]?.wall_min ?? [])
    return w.length ? `${Math.round(Math.min(...w))}${w.length > 1 ? ` to ${Math.round(Math.max(...w))}` : ''}` : ''
  }
  const cell = (f, id, base) => {
    const s = pass(f)[id]
    if (!s) return '<td class="na">not run</td>'
    return `<td class="m">${bar(s.rate * 100, colour(f))}${p1(s.rate * 100)}${!base && few(f, id) ? '<sup>a</sup>' : ''}${span(s.ci[0] * 100, s.ci[1] * 100)}</td>`
  }
  const row = (id, text, base) => {
    const s = ranked ? main(id) : null
    const lead = ranked ? `<td class="m">${base ? '' : rk[id]}</td>` : ''
    const mainCells = ranked ? `<td class="m">${p1(s.rate * 100)}${!base && live.some((f) => few(f, id)) ? '<sup>a</sup>' : ''}${span(s.ci[0] * 100, s.ci[1] * 100)}</td>
      <td class="hs"><div class="iv" role="img" aria-label="${p1(s.rate * 100)}, interval ${p1(s.ci[0] * 100)} to ${p1(s.ci[1] * 100)}"><div class="f" style="width:${s.rate * 100}%"></div><div class="c" style="left:${s.ci[0] * 100}%;width:${(s.ci[1] - s.ci[0]) * 100}%"></div><div class="t" style="left:${thr}%"></div></div></td>` : ''
    return `<tr${base ? ' class="base"' : ''}>${lead}<td class="name">${esc(text)}</td><td class="m hs"><small>${base ? 'scripted' : STUDIES.hard.harness}</small></td>${mainCells}${cols.map((f) => cell(f, id, base)).join('')}<td class="m">${base ? '' : mins(id)}</td></tr>`
  }
  const short = (ranked ? [...live, ...cols.filter((f) => !live.includes(f))] : cols).flatMap((f) => ids.filter((id) => few(f, id)).map((id) => `${name[id]} on ${f.short} (${roll(f, id)} of ${PROTOCOL.rollouts})`))
  const changed = live.flatMap((f) => ids.map((id) => pass(f)[id]?.split?.changed.rate)).filter((x) => x !== undefined)
  const [d0, d1] = R.scored
  const mainHead = live.length === 1 ? `<a href="#${live[0].slug}" style="--c:${colour(live[0])}"><span class="sw"></span>${esc(live[0].id)}</a><small>pass rate, selected</small>` : `Selected families<small>mean pass rate over ${live.length}</small>`
  const heldText = held.length > MAX_COLS ? `${held.length} families are held back.` : held.map((f) => `${f.short} is held back, ${heldWhy(f)}.`).join(' ')
  let lede = `No family in this sub-bench is selected on the hard tier yet, so agents are not ranked here. ${heldText}`
  if (ranked) lede = `On ${live.length > 3 ? `the ${live.length} selected families` : `${live.map((f) => f.short).join(' and ')}, the selected ${live.length === 1 ? 'family' : 'families'}`}, the best agent passes ${p1(main(ids[0]).rate * 100)} against ${p1(main('reference').rate * 100)} for the reference method. ${changed.length ? `On devices that really changed, agents pass only ${p0(Math.min(...changed) * 100)} to ${p0(Math.max(...changed) * 100)} of tasks.` : ''} These scores were used to select families, so new models will test how well they generalize.`
  else if (live.length) lede = `This sub-bench holds ${live.length} of the ${R.composite.tasks.length} selected families. Agents are ranked on all of them together, in the All view. ${heldText}`
  const notes = hf.filter((f) => f.studies.hard.note).map((f) => `${f.short}: ${f.studies.hard.note[0].toLowerCase()}${f.studies.hard.note.slice(1)}`)
  return `<p class="foot lede">${lede}</p>
    <div class="scroll"><table class="lb"><thead><tr>${ranked ? '<th class="m">#</th>' : ''}<th class="name">Agent</th><th class="m hs">Harness</th>
    ${ranked ? `<th class="m">${mainHead}</th><th class="hs">0 to 100%<small>dashed line: ${p0(thr)} bar</small></th>` : ''}
    ${cols.map((f) => famHead(f, f.id, `pass rate, ${status(f).label}`)).join('')}<th class="m">Minutes</th></tr></thead><tbody>
    ${ids.map((id) => row(id, name[id])).join('')}
    <tr class="pending"><td colspan="${(ranked ? 6 : 3) + cols.length}">${esc(PENDING.join(', '))} <span class="stamp">pending</span> Not run on the hard tier yet.</td></tr>
    ${row('reference', 'Reference method', true)}${row('trivial', 'Floor: always answer "no change"', true)}</tbody></table></div>
    <p class="foot">Pass rate: the share of tasks that pass the pass rule, with an approximate 95% interval from a bootstrap over ${R.composite.clusters} seed clusters.${ranked ? ' Rank: 1 plus the number of agents whose interval sits wholly above. Held-back families do not count.' : ''} ${ranked ? heldText : ''}${shown.length > cols.length ? ` ${cols.length ? `Columns: ${cols.length} of ${shown.length} families. ` : ''}Each family has its own column in the Matrix view.` : ''}</p>
    ${short.length ? `<p class="foot"><sup>a</sup>Fewer than ${PROTOCOL.rollouts} rollouts finished: ${esc(short.join(', '))}.</p>` : ''}
    <p class="foot">All agents ran in ${STUDIES.hard.harness}, headless, with no network and the grader out of reach, ${d0 === d1 ? `on ${day(d0)}` : `from ${day(d0)} to ${day(d1)}`}. Minutes: shortest to longest rollout. ${esc(notes.join(' '))}</p>`
}

// The matched follow-up. One rollout per task and no interval, so nothing is ranked.
export function diagnoseTable(scope) {
  const s = D.tracks.structured
  const cols = scope.filter((f) => f.studies.diagnose).flatMap((f) => ['rubric', 'avoided', 'pass'].filter((m) => rowsOf(f, 'diagnose', m).length).map((m) => [f, m]))
  if (!cols.length) return ''
  const text = { rubric: 'rubric score', avoided: 'logical errors avoided', pass: 'pass rate' }
  const val = (f, m, id) => rowsOf(f, 'diagnose', m).find((r) => r.model === id)?.value
  return `<div class="scroll"><table class="lb"><thead><tr><th class="name">Model</th><th class="m hs">Harness</th><th class="m hs">Effort</th>
    ${cols.map(([f, m]) => famHead(f, f.studies.diagnose.name, text[m])).join('')}</tr></thead><tbody>
    ${s.models.map((m) => `<tr><td class="name">${esc(m.name)}</td><td class="m hs"><small>${STUDIES.diagnose.harness}</small></td><td class="m hs"><small>${esc(s.effort)}</small></td>${cols.map(([f, k]) => {
      const v = val(f, k, m.id)
      return v === undefined ? '<td class="na">not run</td>' : `<td class="m">${bar(v, colour(f))}${p1(v)}</td>`
    }).join('')}</tr>`).join('')}</tbody></table></div>
    <p class="foot">Rubric score: ${esc(s.metrics.readout).toLowerCase()}. Logical errors avoided: ${esc(s.metrics['error-correction']).toLowerCase()}. Pass rate: share of tasks with a correct diagnosis and a repair that meets the recovery thresholds.</p>
    <p class="foot">${s.models.length} ${STUDIES.diagnose.harness} configurations, ${perFamily(s)} tasks per family, ${s.rollouts} rollouts, verified ${day(s.verified)}. One rollout per task and no interval, so close values are not ranked. This study ran ${STUDIES.diagnose.harness} models only.</p>`
}

export function decoderTable() {
  const d = D.tracks.decoder
  const top = Object.fromEntries(d.models.map((m) => [m.id, Math.max(...Object.values(m.cells).map((c) => c.rate))]))
  return `<div class="scroll"><table class="lb"><thead><tr><th class="name">Model</th><th class="m hs">Harness</th>${d.efforts.map((e) => `<th class="m">${EFFORT[e]}<small>effort</small></th>`).join('')}</tr></thead><tbody>
    ${d.models.map((m) => `<tr><td class="name">${esc(m.name)}</td><td class="m hs"><small>${STUDIES.decoder.harness}</small></td>${d.efforts.map((e) => {
      const c = m.cells[e]
      return c ? `<td class="m${c.rate === top[m.id] ? ' best' : ''}" title="${c.passes} of ${c.tasks} tasks">${p1(c.rate)}${span(c.ci[0], c.ci[1])}</td>` : '<td class="na">N/A</td>'
    }).join('')}</tr>`).join('')}</tbody></table></div>
    <p class="foot">Share of the same ${d.tasks} error-correction tasks passed. A task passes when the diagnosis is correct and the agent's decoder meets the recovery thresholds on held-out measurements. Small text: 95% interval in percent. N/A: setting not supported. Highlighted: each model's best effort.</p>`
}

const TABLE = { hard: hardTable, diagnose: diagnoseTable, decoder: decoderTable }

// Every model against every family. A cell keeps its own study's metric, so read down a
// column. A model that a study did not run shows "not run".
function matrix(scope) {
  const cols = scope.filter(scored).flatMap((f) => STUDY_ORDER.filter((s) => f.studies[s]).flatMap((s) => ['pass', 'rubric', 'avoided'].filter((m) => rowsOf(f, s, m).length).map((m) => ({ f, s, m }))))
  if (!cols.length) return ''
  const rows = []
  const seen = new Set()
  for (const c of cols) for (const r of rowsOf(c.f, c.s, c.m)) if (!seen.has(r.model)) { seen.add(r.model); rows.push(r) }
  const groups = [...new Set(rows.map((r) => r.harness))].sort((a, b) => (a === 'scripted') - (b === 'scripted'))
  const metric = { pass: 'pass', rubric: 'rubric', avoided: 'avoided' }
  const short = { hard: 'Hard tier', diagnose: 'Diagnose', decoder: 'Decoder' }
  const cell = (c, id) => {
    const hits = rowsOf(c.f, c.s, c.m).filter((r) => r.model === id)
    if (!hits.length) return '<td class="nr">not run</td>'
    const r = hits.reduce((a, b) => (b.value > a.value ? b : a))
    const tip = `${r.n} ${c.s === 'hard' ? 'graded rollouts' : 'tasks'}${r.lo === null ? '' : `, interval ${r.lo.toFixed(1)} to ${r.hi.toFixed(1)}`}`
    const sub = [hits.length > 1 ? (EFFORT[r.effort] ?? r.effort).toLowerCase() : '', r.lo === null ? '' : `${r.lo.toFixed(1)} to ${r.hi.toFixed(1)}`].filter(Boolean).join(' · ')
    return `<td class="v" style="--c:${colour(c.f)};--p:${Math.max(0, Math.min(100, r.value))}" title="${tip}">${r.value.toFixed(1)}${sub ? `<span class="sub">${sub}</span>` : ''}</td>`
  }
  const byFam = scope.filter((f) => cols.some((c) => c.f === f))
  return `<div class="scroll"><table class="lb mxm"><thead>
    <tr><th class="name" rowspan="2">Model</th>${byFam.map((f) => `<th colspan="${cols.filter((c) => c.f === f).length}" style="--c:${colour(f)}"><a href="#${f.slug}"><span class="sw"></span>${esc(f.id)}</a></th>`).join('')}</tr>
    <tr>${cols.map((c) => `<th class="m"><a href="#${STUDIES[c.s].route}" title="${esc(STUDIES[c.s].name)}">${short[c.s]}</a><small>${metric[c.m]}, %</small></th>`).join('')}</tr></thead><tbody>
    ${groups.map((h) => `<tr class="grp"><td colspan="${cols.length + 1}">${h === 'scripted' ? 'Scripted baselines' : esc(h)}</td></tr>
      ${rows.filter((r) => r.harness === h).map((r) => `<tr${h === 'scripted' ? ' class="base"' : ''}><td class="name">${esc(label(r))}</td>${cols.map((c) => cell(c, r.model)).join('')}</tr>`).join('')}`).join('')}
    </tbody></table></div>
    <p class="foot">Each column keeps its own study's metric and tasks, so compare models down a column, not across a row. Pass: share of tasks passed. Rubric: mean held-out rubric percent. Avoided: mean percent of nominal logical errors avoided. Small text: 95% interval, where the study reports one. Decoder: each model's best of up to ${D.tracks.decoder.efforts.length} reasoning efforts, named under the value, so it reads high.</p>
    <p class="foot">Not run: that model has not been run in that study. No single ranking is shown until one run covers every family with the same models and harness.${fams('network').some((f) => !scored(f)) && (S.bench === 'all') ? ' Network families are not scored yet.' : ''}</p>`
}

// The device, part by part: one tile per family under the part of the chip it works on.
// Only hard-tier tiles are shaded, so a shade never compares two studies.
function deviceMap(scope) {
  const thr = D.results.threshold * 100
  const tile = (f) => {
    const st = status(f)
    const h = headline(f)
    if (!h) return `<a class="tile none" href="#${f.slug}"><code>${esc(f.id)}</code><b>in development</b><small>not scored yet</small></a>`
    const v = h.values
    const mid = v.length % 2 ? v[(v.length - 1) / 2] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2
    const hard = h.study === 'hard'
    const unit = hard ? 'agents' : 'settings'
    return `<a class="tile${st.key === 'held' ? ' held' : ''}" href="#${f.slug}"${hard ? ` style="--p:${h.best.value}"` : ''}><code><span class="dot" style="--d:${st.color}"></span> ${esc(f.id)}</code>
      <b>${p1(h.best.value)}${h.best.lo === null ? '' : ` <small>${h.best.lo.toFixed(1)} to ${h.best.hi.toFixed(1)}</small>`}</b>
      <span class="rng" role="img" aria-label="lowest ${p1(v[0])}, median ${p1(mid)}, highest ${p1(v.at(-1))} of ${v.length} ${unit}"><i style="left:${v[0]}%;width:${v.at(-1) - v[0]}%"></i><u style="left:${mid}%"></u>${hard ? `<s style="left:${thr}%"></s>` : ''}</span>
      <small>best of ${v.length} ${unit} · ${esc(STUDIES[h.study].name.toLowerCase())} · ${st.label}</small></a>`
  }
  const groups = D.reg.parts.map((p, i) => [p, i + 1, scope.filter((f) => f.part === p.id)]).filter(([, , list]) => list.length)
  return `<div class="dmap"><div class="dparts">${groups.map(([p, n, list]) => `<div><h3><span class="n${p.off_chip ? ' off' : ''}">${n}</span>${esc(p.label)}</h3><div class="tiles">${list.map(tile).join('')}</div></div>`).join('')}</div>
    <div class="scale"><div class="row"><span>0%</span><span>best pass rate, hard tier</span><span>100%</span></div><div class="g"><i class="t" style="left:${thr}%"></i></div>
    <div>Shade: the best agent's pass rate on the hard tier. Families scored only in another study are not shaded. Line under each value: lowest to highest, with the median marked, on a 0 to 100% scale. Dashed mark: the ${p0(thr)} selection bar.</div></div></div>
    <p class="foot">The numbers match the parts on the chip above. Each value belongs to the study named under it, so compare values only inside one study. ${D.reg.staging.count} more families are in staging and are not shown.</p>`
}

export function renderBoard(root, onBench) {
  const scope = fams(S.bench)
  const have = studiesIn(scope)
  if (!have.includes(S.study)) S.study = defaultStudy(scope)
  const bench = S.bench === 'all' ? 'All sub-benches' : benchOf(S.bench).name
  const none = !scope.some(scored)
  const viewName = VIEWS.find(([k]) => k === S.view)[1]
  const tail = S.view === 'ranking' && S.study ? STUDIES[S.study].name : viewName
  let pane = ''
  if (none) {
    pane = `<p class="empty">No ${esc(bench)} family is scored yet. ${scope.length} ${scope.length === 1 ? 'is' : 'are'} in development: ${scope.map((f) => `<a href="#${f.slug}" class="mono">${esc(f.id)}</a>`).join(', ')}. Each one ships only after it passes the same checks as every selected family.${benchOf(S.bench)?.plan ? ` <a href="#${esc(benchOf(S.bench).plan)}">Read the plan.</a>` : ''}</p>`
  } else if (S.view === 'matrix') pane = matrix(scope)
  else if (S.view === 'map') pane = deviceMap(scope)
  else {
    const src = { hard: 'mismatch-envs selection.json and summary_hard.json', diagnose: D.tracks.structured.source, decoder: D.tracks.decoder.source }[S.study]
    const link = S.study === 'hard' ? src : `<a href="${REPO}/blob/main/${src}">${esc(src)}</a>`
    pane = `<div class="study"><div class="tg" role="group" aria-label="Study">${have.map((s) => `<button type="button" data-study="${s}" aria-pressed="${s === S.study}">${STUDIES[s].name}</button>`).join('')}</div>
      <p>${esc(STUDIES[S.study].line)} <a href="#${STUDIES[S.study].route}">Open the full study</a></p></div>
      <div class="pane">${TABLE[S.study](scope)}<p class="foot">Source: ${link}.</p></div>`
  }
  root.innerHTML = `<div class="shead"><h2><b>Leaderboard</b><i>/</i>${esc(bench)}<i>/</i>${esc(tail)}</h2>
    <div class="tools">${benchChips('Filter the leaderboard by sub-bench')}
    <div class="tg" role="group" aria-label="View">${VIEWS.map(([k, t]) => `<button type="button" data-view="${k}" aria-pressed="${k === S.view}">${t}</button>`).join('')}</div></div></div>
    <div class="board">${S.view === 'ranking' || none ? pane : `<div class="pane">${pane}</div>`}</div>`
  root.querySelectorAll('[data-bench]').forEach((b) => b.addEventListener('click', () => onBench(b.dataset.bench)))
  const again = (sel) => { renderBoard(root, onBench); root.querySelector(sel)?.focus() }
  root.querySelectorAll('[data-view]').forEach((b) => b.addEventListener('click', () => { S.view = b.dataset.view; again(`[data-view="${S.view}"]`) }))
  root.querySelectorAll('[data-study]').forEach((b) => b.addEventListener('click', () => { S.study = b.dataset.study; again(`[data-study="${S.study}"]`) }))
}
