// Page wiring: load the data, draw the home page (hero, device, leaderboard, wall), and route
// each link to the home page, a family page or a study page. The home page stays in the
// document while another page is open, so the 3D chip is built once.
import { D, S, $, esc, day, loadAll, fams, fam, scored, status } from './data.js'
import { renderBoard } from './board.js'
import { renderWall, drawThumbs, counts } from './wall.js'
import { familyPage } from './family.js'
import { hardPage, diagnosePage, decoderPage, networkPage, methodPage, citePage } from './pages.js'

const PAGES = {
  'hard-tier': [hardPage, 'Hard tier', 'home'], diagnose: [diagnosePage, 'Diagnose and fix', 'home'], decoder: [decoderPage, 'Write a decoder', 'home'],
  network: [networkPage, 'Network', 'network'], method: [methodPage, 'Method', 'method'], cite: [citePage, 'Cite', 'cite'],
}
// name -> [page, section]. Family slugs are added from the registry. The last line keeps
// links from earlier versions of the site working.
const ROUTES = {
  home: ['home'], leaderboard: ['home', 'leaderboard'], tasks: ['home', 'tasks'], device: ['home', 'device'],
  controls: ['hard-tier', 'controls'], time: ['hard-tier', 'time'], shortcuts: ['hard-tier', 'shortcuts'],
  failures: ['diagnose', 'failures'], 'diagnose-readout': ['readout', 'diagnose'], 'diagnose-pulse': ['pulse', 'diagnose'], 'diagnose-qec': ['decoder-task', 'diagnose'],
  definitions: ['method', 'definitions'], limits: ['method', 'limits'], canary: ['method', 'canary'], rebuild: ['method', 'rebuild'], run: ['method', 'run'], changelog: ['cite', 'changelog'],
  data: ['readout', 'sees'], breakdown: ['hard-tier', 'families'], defs: ['method', 'definitions'], 'tasks-h': ['hard-tier'],
}
const PER_PART = 4 // families listed beside the chip for one device part
let chip = null
let current = null
let homeY = 0
let clicked = false

function setBench(id) {
  S.bench = id
  renderBoard($('#leaderboard'), setBench)
  renderWall($('#tasks'), setBench)
}

function renderHero() {
  const all = fams()
  const latest = [D.results.scored[1], D.tracks.structured.verified].sort().at(-1)
  $('#kick').textContent = `${D.reg.version} · data as of ${day(latest)}`
  $('#ver').textContent = D.reg.version
  $('#benches').innerHTML = D.reg.benches.map((b) => {
    const mine = all.filter((f) => f.bench === b.id)
    const live = mine.filter(scored).length
    return `<button type="button" data-bench="${b.id}"${live ? '' : ' class="dev"'}><b>${esc(b.name)}</b><span>${esc(b.line)}</span><em>${counts(mine)}</em></button>`
  }).join('')
  $('#benches').querySelectorAll('button').forEach((b) => b.addEventListener('click', () => { setBench(b.dataset.bench); $('#leaderboard').scrollIntoView() }))
  $('#parts').innerHTML = D.reg.parts.map((p, i) => {
    const mine = all.filter((f) => f.part === p.id)
    const rows = mine.slice(0, PER_PART).map((f) => `<a href="#${f.slug}"><span class="dot" style="--d:${status(f).color}"></span><code>${esc(f.id)}</code><span>${status(f).label}</span></a>`).join('')
      + (mine.length > PER_PART ? `<a href="#tasks"><span>and ${mine.length - PER_PART} more on the wall below</span></a>` : '')
    return `<li data-part="${p.id}"${p.off_chip ? ' class="off"' : ''}><span class="n${p.off_chip ? ' off' : ''}">${i + 1}</span><b>${esc(p.label)}</b>${rows}</li>`
  }).join('')
  $('#parts').querySelectorAll('li:not(.off)').forEach((li) => {
    li.addEventListener('pointerenter', () => mark(li.dataset.part, false))
    li.addEventListener('focusin', () => mark(li.dataset.part, false))
  })
}

function mark(part, move) {
  chip?.select(part, move)
  $('#parts').querySelectorAll('li').forEach((li) => li.classList.toggle('on', li.dataset.part === part))
}

async function loadChip() {
  const stage = $('#stage')
  const names = Object.fromEntries(D.reg.parts.map((p) => [p.id, p.label]))
  try {
    const { createChip } = await import('./chip.js')
    chip = createChip(stage, { root: stage, svg: $('#ov'), names }, { onSelect: (p) => mark(p, true), onHover: () => {} })
    stage.querySelectorAll('.balloon').forEach((b) => b.setAttribute('aria-label', `Part ${b.textContent}: ${names[b.dataset.family]}. Show its task families.`))
  } catch (err) {
    console.warn('3D chip not shown:', err)
    stage.insertAdjacentHTML('beforeend', '<p class="nochip-msg">The 3D chip could not load in this browser. Pick a family from the list.</p>')
  }
}

function resolve(name) {
  if (PAGES[name]) return [name]
  if (fam(name)) return [name]
  return ROUTES[name] ?? ['home']
}

function route() {
  const name = decodeURIComponent(location.hash.slice(1))
  const [page, sec] = resolve(name)
  const home = page === 'home'
  if (current === 'home' && !home) homeY = scrollY
  $('#home').hidden = !home
  $('#page').hidden = home
  const f = fam(page)
  const fresh = page !== current
  if (!home && fresh) {
    if (f) familyPage(f, $('#page'))
    else PAGES[page][0]($('#page'))
  }
  if (home && fresh) drawThumbs($('#tasks'))
  document.title = home ? 'Quantum Agent Bench' : `${f ? f.id : PAGES[page][1]} · Quantum Agent Bench`
  const tab = home ? (sec === 'tasks' ? 'tasks' : 'home') : f ? 'tasks' : PAGES[page][2]
  document.querySelectorAll('#nav a').forEach((a) => (a.dataset.nav === tab ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')))
  const target = sec ? document.getElementById(home ? sec : `sec-${sec}`) : null
  const byLink = clicked || current === null
  clicked = false
  // Coming back with the browser's Back button returns to the same place on the home page.
  if (home && fresh && !byLink) scrollTo(0, homeY)
  else if (target) target.scrollIntoView()
  else if (fresh || byLink) scrollTo(0, 0)
  if (!home && fresh && current !== null) $('#page h1')?.focus({ preventScroll: true })
  current = page
}

function redraw() {
  if (current === 'home') { drawThumbs($('#tasks')); return }
  const y = scrollY
  const was = current
  current = null
  route()
  current = was
  scrollTo(0, y)
}

function theme() {
  const btn = $('#theme')
  const set = (t) => {
    document.documentElement.dataset.theme = t
    btn.textContent = t === 'dark' ? 'Light' : 'Dark'
    btn.setAttribute('aria-label', `Switch to the ${t === 'dark' ? 'light' : 'dark'} theme`)
    document.querySelector('meta[name="theme-color"]').content = t === 'dark' ? '#0e0f11' : '#f5f3ec'
  }
  let saved = null
  try { saved = localStorage.getItem('qab-theme') } catch { /* storage can be blocked */ }
  set(saved === 'light' ? 'light' : 'dark')
  btn.addEventListener('click', () => {
    const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'
    set(t)
    try { localStorage.setItem('qab-theme', t) } catch { /* the choice lasts for this visit */ }
    requestAnimationFrame(redraw)
  })
}

async function main() {
  theme()
  await loadAll()
  renderHero()
  setBench('all')
  route()
  addEventListener('hashchange', route)
  // A link to the page already open changes no hash, so route it here.
  document.addEventListener('click', (e) => {
    const a = e.target.closest?.('a[href^="#"]')
    if (!a) return
    clicked = true
    if (a.getAttribute('href') === location.hash) route()
  })
  loadChip()
  let raf = 0
  let lastW = innerWidth
  addEventListener('resize', () => {
    if (innerWidth === lastW) return
    lastW = innerWidth
    cancelAnimationFrame(raf)
    raf = requestAnimationFrame(redraw)
  })
  document.fonts?.ready.then(redraw)
}
main().catch((e) => {
  console.error('Benchmark data could not load:', e)
  $('#load-error').hidden = false
})
