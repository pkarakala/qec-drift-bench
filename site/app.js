// Page wiring: the desktop icons, the track cards, the standings window with one tab per track,
// the device window with the 3D chip, and the floating windows (desk.js) with their pages
// (pages.js). Every number comes from data/results.json or data/tracks.json.
import { ENVS, ORDER, TRACKS, TRACK_ORDER, NAMES, PENDING, EFFORT, STRUCT_COLS, STRUCT_ENVS, NETWORK_PLAN } from './content.js'
import { icon } from './icons.js'
import { createDesk } from './desk.js'
import { D, esc, f2, pct, ivl, shipped, heldWhy, envPage, hardCharts, structPage, splitPage, timePage, cheatPage, failPage, decoderTask, networkPage, methodPage, citePage } from './pages.js'

const $ = (s) => document.querySelector(s)
const day = (d) => new Date(`${d}T12:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
let desk = null
let tab = 'calibrate'

// Rank as on arena leaderboards: 1 plus the number of agents whose interval sits wholly above.
const ranks = (ids, arms) => Object.fromEntries(ids.map((a) => [a, 1 + ids.filter((b) => arms[b].ci[0] > arms[a].ci[1]).length]))
const head = (f, label, hash) => `<th style="--c:var(--l-${f})"><button type="button" data-go="${hash}"><span class="sw"></span>${esc(label)}</button></th>`

function structTable() {
  const s = D.tracks.structured
  const cols = [...STRUCT_COLS.map(([k]) => (m) => m.percent[k]), (m) => m.ec_pass]
  return `<div class="scroll"><table class="mx"><thead><tr><th>Model, ${esc(s.effort)} effort</th>
    ${STRUCT_COLS.map(([, short, , f]) => head(f, short, `diagnose-${f}`)).join('')}${head('qec', 'QEC pass rate', 'failures')}</tr></thead><tbody>
    ${s.models.map((m) => `<tr><td>${esc(m.name)}</td>${cols.map((c) => `<td>${c(m).toFixed(1)}%</td>`).join('')}</tr>`).join('')}
    </tbody></table></div>
    <p class="foot">Pulse and Readout: ${esc(s.metrics['control-pulses']).toLowerCase()}. QEC errors avoided: ${esc(s.metrics['error-correction']).toLowerCase()}. QEC pass rate: share of tasks with a correct diagnosis and a repair that meets the recovery thresholds.</p>
    <p class="foot">${s.models.length} Codex configurations, ${s.tasks_per_env.readout} tasks per environment, ${s.rollouts} rollouts, verified ${day(s.verified)}. One rollout per task and no interval, so close values are not ranked. This study ran Codex models only; Claude results are on the hard tier.</p>`
}

function hardTable() {
  const comp = D.results.composite.arms
  const live = ORDER.filter(shipped)
  const cols = [...live, ...ORDER.filter((f) => !shipped(f))]
  const ids = D.models.map((m) => m.id).filter((id) => comp[id]).sort((a, b) => comp[b].mean - comp[a].mean)
  const rk = ranks(ids, comp)
  const name = Object.fromEntries(D.models.map((m) => [m.id, m.name]))
  const cellv = (f, id) => D.results.tasks[ENVS[f].env].pass[id]
  const top = cols.map((f) => Math.max(...ids.map((id) => cellv(f, id)?.rate ?? 0)))
  const topC = Math.max(...ids.map((id) => comp[id].mean))
  const roll = (f, id) => { const p = D.results.tasks[ENVS[f].env].pass; return p[id] ? Math.round(p[id].n / p.reference.n) : 0 }
  const few = (f, id) => !['reference', 'trivial'].includes(id) && roll(f, id) > 0 && roll(f, id) < 3
  const cell = (s, best, short) => (s ? `<td class="${best ? 'best' : ''}">${f2(s.rate)}${short ? '<sup>a</sup>' : ''}<span class="iv">${ivl(s.ci)}</span></td>` : '<td class="na">not run</td>')
  const row = (id, label, base) => `<tr${base ? ' class="base"' : ''}><td>${base ? '' : `${rk[id]}. `}${esc(label)}</td>${cell({ rate: comp[id].mean, ci: comp[id].ci }, !base && comp[id].mean === topC, live.some((f) => few(f, id)))}${cols.map((f, i) => cell(cellv(f, id), !base && cellv(f, id)?.rate === top[i], few(f, id))).join('')}</tr>`
  const short = cols.flatMap((f) => ids.filter((id) => few(f, id)).map((id) => `${name[id] ?? id} on ${ENVS[f].short} (${roll(f, id)} of 3)`))
  const [d0, d1] = D.results.scored
  const walls = ORDER.flatMap((f) => ids.flatMap((id) => cellv(f, id)?.wall_min ?? []))
  const changed = live.flatMap((f) => ids.map((id) => cellv(f, id)?.split?.changed.rate)).filter((x) => x !== undefined)
  return `<p class="foot" style="margin:0 0 10px">On ${live.map((f) => ENVS[f].short).join(' and ')}, the selected ${live.length === 1 ? 'environment' : 'environments'}, the best agent passes ${f2(topC)} against ${f2(comp.reference.mean)} for the reference method. ${changed.length ? `On devices that really changed, agents pass only ${pct(Math.min(...changed))} to ${pct(Math.max(...changed))} of tasks.` : ''} These scores were used to select environments, so new models will test how well they generalize.</p>
    <div class="scroll"><table class="mx"><thead><tr><th>Agent</th><th>Pass rate</th>${cols.map((f) => head(f, `${ENVS[f].short}${shipped(f) ? '' : ', held back'}`, f)).join('')}</tr></thead><tbody>
    ${ids.map((id) => row(id, name[id])).join('')}
    <tr class="pending"><td colspan="${2 + cols.length}">${esc(PENDING.join(', '))} <span class="stamp">pending</span> Not scored yet on this tier. They run under the same rule and harness before the first release.</td></tr>
    ${row('reference', 'Reference method', true)}${row('trivial', 'Floor: always answer "no change"', true)}</tbody></table></div>
    <p class="foot">Pass rate: mean over the selected environments of the share of tasks that pass the pass rule, with an approximate 95% interval from a bootstrap over ${D.results.composite.clusters} seed clusters. Rank: 1 plus the number of agents whose interval sits wholly above. Held-back environments do not count. ${cols.filter((f) => !shipped(f)).map((f) => `${ENVS[f].short}: ${heldWhy(f)}.`).join(' ')}</p>
    ${short.length ? `<p class="foot"><sup>a</sup>Fewer than 3 rollouts finished: ${esc(short.join(', '))}.</p>` : ''}
    <p class="foot">All agents ran in Claude Code, headless, with no network and the grader out of reach, ${d0 === d1 ? `on ${day(d0)}` : `from ${day(d0)} to ${day(d1)}`}${walls.length ? `; episodes took ${Math.round(Math.min(...walls))} to ${Math.round(Math.max(...walls))} minutes` : ''}. Flux is a separate pilot and is not in the workshop preprint.</p>`
}

function decoderTable() {
  const d = D.tracks.decoder
  const top = Object.fromEntries(d.models.map((m) => [m.id, Math.max(...Object.values(m.cells).map((c) => c.rate))]))
  return `<div class="scroll"><table class="mx"><thead><tr><th>Model, by reasoning effort</th>${d.efforts.map((e) => `<th>${EFFORT[e]}</th>`).join('')}</tr></thead><tbody>
    ${d.models.map((m) => `<tr><td>${esc(m.name)}</td>${d.efforts.map((e) => {
      const c = m.cells[e]
      return c ? `<td class="${c.rate === top[m.id] ? 'best' : ''}" title="${c.passes} of ${c.tasks} tasks">${c.rate.toFixed(1)}%<span class="iv">${c.ci[0].toFixed(0)} to ${c.ci[1].toFixed(0)}</span></td>` : '<td class="na">N/A</td>'
    }).join('')}</tr>`).join('')}</tbody></table></div>
    <p class="foot">Share of the same ${d.tasks} error-correction tasks passed. A task passes when the diagnosis is correct and the agent's decoder meets the recovery thresholds on held-out measurements. Small text: 95% interval in percent. N/A: setting not supported. Highlighted: each model's best effort.</p>`
}

const TABLES = { calibrate: structTable, hard: hardTable, decoder: decoderTable }
const TABS = () => [
  ['calibrate', 'Diagnose and fix', `${D.tracks.structured.models.length} models`],
  ['hard', 'Hard tier', `${D.models.length} agents`],
  ['decoder', 'Write a decoder', `${D.tracks.decoder.configurations} settings`],
]

function wireGo(root) {
  root.querySelectorAll('[data-go]').forEach((b) => b.addEventListener('click', () => desk.go(b.dataset.go)))
}

function renderStandings() {
  const tabs = $('#st-tabs')
  tabs.innerHTML = TABS().map(([k, l, n]) => `<button type="button" role="tab" id="tab-${k}" aria-controls="st-pane" aria-selected="${k === tab}" tabindex="${k === tab ? 0 : -1}">${l}<small>${n}</small></button>`).join('')
  tabs.querySelectorAll('button').forEach((b, i, all) => {
    b.addEventListener('click', () => { tab = b.id.slice(4); renderStandings(); $(`#tab-${tab}`).focus() })
    b.addEventListener('keydown', (e) => {
      const j = { ArrowRight: i + 1, ArrowLeft: i - 1 }[e.key]
      if (j !== undefined) all[(j + all.length) % all.length].click()
    })
  })
  const pane = $('#st-pane')
  pane.setAttribute('aria-labelledby', `tab-${tab}`)
  pane.innerHTML = TABLES[tab]()
  wireGo(pane)
  const src = { calibrate: D.tracks.structured.source, hard: 'mismatch-envs selection.json and summary_hard.json', decoder: D.tracks.decoder.source }[tab]
  $('#st-s0').textContent = `Source: ${src}`
  $('#st-s1').textContent = { calibrate: 'Open a column for its environment', hard: `Bar: ${pct(D.results.threshold)}`, decoder: `${D.tracks.decoder.tasks} tasks each` }[tab]
}

function renderHome() {
  const iconList = [...TRACK_ORDER.map((k) => [TRACKS[k].title, TRACKS[k].icon, HOME[k], TRACKS[k].soon]), ['Method', 'method', 'method'], ['Cite', 'cite', 'cite']]
  $('#icons').innerHTML = iconList.map(([l, ic, h, soon]) => `<button class="dicon${soon ? ' soon' : ''}" type="button" data-go="${h}">${icon(ic, 42)}<span>${esc(l)}</span></button>`).join('')
  $('#cards').innerHTML = TRACK_ORDER.map((k) => {
    const t = TRACKS[k]
    const n = { calibrate: `${D.tracks.structured.models.length} models · 3 environments`, hard: `${ORDER.filter(shipped).length} of ${ORDER.length} environments selected`, decoder: `${D.tracks.decoder.tasks} tasks · ${D.tracks.decoder.configurations} settings`, network: `${NETWORK_PLAN.length} environments planned` }[k]
    return `<button class="card${t.soon ? ' soon' : ''}" type="button" data-go="${HOME[k]}"><div class="tb"><h3>${icon(t.icon, 16)}${esc(t.title)}</h3>${t.soon ? '<span class="stamp" style="color:var(--title-ink)">in development</span>' : ''}</div>
      <div class="cb">${icon(t.icon, 32)}<span>${esc(t.card)}<small>${n}</small></span></div></button>`
  }).join('')
  $('#parts').innerHTML = ORDER.map((f, i) => `<li><button type="button" data-f="${f}" style="--c:var(--l-${f})"><span class="n">${i + 1}</span><b>${esc(ENVS[f].name)}${shipped(f) ? '' : '<span class="stamp">held back</span>'}</b><span>${esc(ENVS[f].line)}</span></button></li>`).join('')
  $('#parts').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => desk.go(b.dataset.f)))
  wireGo($('#icons'))
  wireGo($('#cards'))
  $('#scored').textContent = `data as of ${day([D.results.scored[1], D.tracks.structured.verified].sort().at(-1))}`
  renderStandings()
}

const HOME = { calibrate: 'diagnose', hard: 'hard-tier', decoder: 'decoder', network: 'network' }
const envItems = (fs) => fs.map((f) => ({ id: f, label: ENVS[f].env }))
const heading = (kick, title, lede) => `<p class="kick">${kick}</p><h3 class="t">${title}</h3>${lede ? `<p class="lede">${lede}</p>` : ''}`

const SPECS = {
  calibrate: {
    title: 'Diagnose and fix', icon: 'scope', path: TRACKS.calibrate.path, home: 'standings', tools: [['hard-tier', 'Hard tier'], ['method', 'Method']],
    tree: [{ id: 'standings', label: 'Standings' }, { group: 'Environments', items: ['pulse', 'readout', 'qec'].map((f) => ({ id: f, label: STRUCT_ENVS[f].key.replace('-', '_') })) }, { id: 'failures', label: 'Where agents fail' }],
    status: (n) => [n === 'standings' ? 'Standings' : n === 'failures' ? 'Error correction, failure groups' : STRUCT_ENVS[n].name, `${D.tracks.structured.models.length} models · verified ${day(D.tracks.structured.verified)}`],
    render: (n, el) => {
      if (n === 'standings') { el.innerHTML = heading('diagnose and fix · standings', 'How each model does on each environment.', TRACKS.calibrate.card) + structTable(); wireGo(el) } else if (n === 'failures') failPage(el)
      else structPage(n, el)
    },
  },
  hard: {
    title: 'Hard tier', icon: 'chip', path: TRACKS.hard.path, home: 'standings', tools: [['diagnose', 'Diagnose and fix'], ['method', 'Method']],
    tree: [{ id: 'standings', label: 'Standings' }, { group: 'Environments', items: envItems(ORDER) }, { group: 'Breakdown', items: [{ id: 'controls', label: 'controls_vs_changed' }, { id: 'time', label: 'pass_rate_vs_time' }, { id: 'shortcuts', label: 'shortcut_checks' }] }],
    status: (n) => [ENVS[n]?.name ?? { standings: 'Standings', controls: 'Controls and changed devices', time: 'Pass rate against time', shortcuts: 'Shortcut checks' }[n], `${ORDER.filter(shipped).length} of ${ORDER.length} selected · bar ${pct(D.results.threshold)}`],
    render: (n, el) => {
      if (n === 'standings') {
        el.innerHTML = `${heading('hard tier · standings', 'Pass rate on the hard tier.', TRACKS.hard.card)}${hardTable()}<div data-charts></div>`
        wireGo(el)
        hardCharts(el.querySelector('[data-charts]'))
      } else if (n === 'controls') splitPage(el)
      else if (n === 'time') timePage(el)
      else if (n === 'shortcuts') cheatPage(el)
      else envPage(n, el)
    },
  },
  decoder: {
    title: 'Write a decoder', icon: 'lattice', path: TRACKS.decoder.path, home: 'standings', tools: [['method', 'Method']],
    tree: [{ id: 'standings', label: 'Standings' }, { group: 'Task', items: [{ id: 'task', label: 'surface_code_decoder' }] }],
    status: (n) => [n === 'standings' ? 'Standings' : 'The decoder task', `${D.tracks.decoder.tasks} tasks · ${D.tracks.decoder.configurations} settings`],
    render: (n, el) => {
      if (n === 'standings') el.innerHTML = heading('write a decoder · standings', 'Pass rate by model and reasoning effort.', TRACKS.decoder.card) + decoderTable()
      else decoderTask(el)
    },
  },
  network: {
    title: 'Network', icon: 'link', path: TRACKS.network.path, home: 'overview', tools: [],
    tree: [{ id: 'overview', label: 'Overview' }, { group: 'Planned', items: NETWORK_PLAN.map(([l], i) => ({ id: `plan-${i}`, label: l.toLowerCase().replace(/ /g, '_'), dim: true })) }],
    status: () => ['In development', 'Not scored yet'],
    render: (n, el) => networkPage(el),
  },
  method: {
    title: 'Method', icon: 'method', path: 'QAB:\\METHOD', home: 'grading', tools: [],
    tree: [{ id: 'grading', label: 'How grading works' }, { id: 'definitions', label: 'Definitions' }, { id: 'limits', label: 'Limits' }, { id: 'canary', label: 'Training-data canary' }, { id: 'rebuild', label: 'Rebuild every number' }],
    status: () => ['Method', 'Simulator-graded'],
    render: methodPage,
  },
  about: {
    title: 'Cite', icon: 'cite', path: 'QAB:\\ABOUT', home: 'cite', tools: [],
    tree: [{ id: 'cite', label: 'Cite and reuse' }, { id: 'changelog', label: 'Changelog' }],
    status: () => ['Quantum Agent Bench', 'v0.1 preview'],
    render: citePage,
  },
}
const ROUTES = {
  diagnose: ['calibrate', 'standings'], 'diagnose-readout': ['calibrate', 'readout'], 'diagnose-pulse': ['calibrate', 'pulse'], 'diagnose-qec': ['calibrate', 'qec'], failures: ['calibrate', 'failures'],
  'hard-tier': ['hard', 'standings'], readout: ['hard', 'readout'], pulse: ['hard', 'pulse'], flux: ['hard', 'flux'], qec: ['hard', 'qec'], controls: ['hard', 'controls'], time: ['hard', 'time'], shortcuts: ['hard', 'shortcuts'],
  decoder: ['decoder', 'standings'], 'decoder-task': ['decoder', 'task'], network: ['network', 'overview'],
  method: ['method', 'grading'], definitions: ['method', 'definitions'], limits: ['method', 'limits'], canary: ['method', 'canary'], rebuild: ['method', 'rebuild'],
  cite: ['about', 'cite'], changelog: ['about', 'changelog'],
  // Links from the earlier one-page site.
  data: ['hard', 'readout'], breakdown: ['hard', 'standings'], defs: ['method', 'definitions'], 'tasks-h': ['hard', 'standings'],
}
const LAUNCH = [['diagnose', 'Diagnose and fix', 'scope'], ['hard-tier', 'Hard tier', 'chip'], ['decoder', 'Write a decoder', 'lattice'], ['network', 'Network', 'link'], '-',
  ...ORDER.map((f) => [f, ENVS[f].name, 'data']), '-', ['method', 'Method', 'method'], ['cite', 'Cite', 'cite']]

async function loadChip() {
  const stage = $('#stage')
  try {
    const { createChip } = await import('./chip.js')
    const chip = createChip(stage, { root: stage, svg: $('#ov'), names: Object.fromEntries(ORDER.map((f) => [f, ENVS[f].name])) }, {
      onSelect: (f) => { chip.select(f, true); desk.go(f) },
      onHover: () => {},
    })
    chip.select('readout', false)
  } catch (err) {
    console.warn('3D chip not shown:', err)
    stage.classList.add('nochip')
    stage.insertAdjacentHTML('beforeend', '<p class="nochip-msg">The 3D chip could not load in this browser. Pick an environment from the list.</p>')
  }
}

async function load(path) {
  const r = await fetch(path)
  if (!r.ok) throw new Error(`Could not load ${path} (${r.status})`)
  return r.json()
}

async function main() {
  ;[D.results, D.tracks] = await Promise.all([load('data/results.json'), load('data/tracks.json')])
  D.models = D.results.models.map((id) => ({ id, name: NAMES[id]?.[0] ?? id, short: NAMES[id]?.[1] ?? id }))
  desk = createDesk({ specs: SPECS, routes: ROUTES, launcher: LAUNCH })
  renderHome()
  desk.route()
  loadChip()
  load('data/instances.json').then((x) => { D.instances = x }).catch((e) => { D.instancesError = true; console.error(e) })
  let raf = 0
  let lastW = innerWidth
  const redraw = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => desk.rerender()) }
  addEventListener('resize', () => { if (innerWidth !== lastW) { lastW = innerWidth; redraw() } })
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redraw)
  new MutationObserver(redraw).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
}
main().catch((e) => {
  console.error('Benchmark data could not load:', e)
  $('#load-error').hidden = false
})
