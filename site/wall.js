// The wall of task families: one card per family in data/families.json, each with the
// measurement an agent receives. The sub-bench filter is shared with the leaderboard.
import { D, S, esc, p1, day, fams, benchOf, scored, status, headline } from './data.js'
import { STUDIES } from './content.js'
import { drawThumb } from './plots.js'

const matches = (f, q) => !q || [f.id, f.name, f.line, f.question, f.part_label, f.bench].some((t) => t.toLowerCase().includes(q))

export function benchChips(label) {
  const chip = (id, name, dev) => `<button type="button" data-bench="${id}" aria-pressed="${S.bench === id}"${dev ? ' class="dv"' : ''}>${esc(name)}</button>`
  return `<div class="flt" role="group" aria-label="${label}">${chip('all', 'All')}${D.reg.benches.map((b) => chip(b.id, b.name, !fams(b.id).some(scored))).join('')}</div>`
}

function card(f) {
  const st = status(f)
  const b = benchOf(f.bench).name
  if (!scored(f)) {
    return `<a class="card q" href="#${f.slug}"><div class="ph">in development</div><div class="t"><code><span class="dot" style="--d:${st.color}"></span>${esc(f.id)}</code>
      <p>${esc(f.line)}</p><div class="r"><span>${esc(b)} · not scored yet</span></div></div></a>`
  }
  const h = headline(f)
  return `<a class="card" href="#${f.slug}"><canvas data-thumb="${f.id}" role="img" aria-label="${esc(f.name)}: a sample of what the agent receives"></canvas>
    <div class="t"><code><span class="dot" style="--d:${st.color}"></span>${esc(f.id)}</code><p>${esc(f.line)}</p>
    <div class="r"><span>${esc(b)} · ${st.label} · ${h.tasks} tasks</span><span>${esc(STUDIES[h.study].name)}: best <b>${p1(h.best.value)}</b>${h.best.lo === null ? '' : ` (${h.best.lo.toFixed(1)} to ${h.best.hi.toFixed(1)})`}</span></div></div></a>`
}

// "1 selected, 3 held back, 1 scored, 3 in development": every family counted once by status.
export function counts(list) {
  const text = { selected: 'selected', held: 'held back', scored: 'scored', dev: 'in development' }
  return Object.keys(text).map((k) => [list.filter((f) => status(f).key === k).length, text[k]]).filter(([n]) => n).map(([n, t]) => `${n} ${t}`).join(', ')
}

export function renderWall(root, onBench) {
  const all = fams()
  const st = D.reg.staging
  root.innerHTML = `<div class="shead"><h2><b>Task families</b><i>/</i>${counts(all)}, ${st.count} more in staging</h2>
    <div class="tools">${benchChips('Filter the families by sub-bench')}
    <input class="find" type="search" placeholder="Find a family" aria-label="Find a family" value="${esc(S.q)}"></div></div>
    <div class="wall" data-grid></div>`
  root.querySelectorAll('[data-bench]').forEach((b) => b.addEventListener('click', () => onBench(b.dataset.bench)))
  root.querySelector('.find').addEventListener('input', (e) => { S.q = e.target.value.trim().toLowerCase(); grid(root) })
  grid(root)
}

function grid(root) {
  const el = root.querySelector('[data-grid]')
  const st = D.reg.staging
  const list = fams(S.bench).filter((f) => matches(f, S.q))
  const more = S.bench === 'all' && !S.q
    ? `<div class="card q"><div class="ph">not public yet</div><div class="t"><code><span class="dot"></span>${st.count} more families</code>
      <p>In staging. Each one joins this wall when it passes the same checks as the families above.</p><div class="r"><span>count as of ${day(st.as_of)}</span></div></div></div>` : ''
  el.innerHTML = list.map(card).join('') + more || '<p class="none-found">No family matches. Clear the search or pick another sub-bench.</p>'
  drawThumbs(root)
}

export function drawThumbs(root) {
  const run = () => root.querySelectorAll('canvas[data-thumb]').forEach((cv) => drawThumb(cv, D.reg.families.find((f) => f.id === cv.dataset.thumb)))
  run()
  if (!D.instances) D.ready.then(run)
}
