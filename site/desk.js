// The desktop: floating windows with a tree, an address line and a status bar, the taskbar, the
// launcher menu and the hash routes. It knows nothing about the benchmark; app.js gives it
// window specs and renders each page.
import { icon } from './icons.js'

const $ = (s, r = document) => r.querySelector(s)
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
const narrow = () => matchMedia('(max-width: 760px)').matches

export function createDesk({ specs, routes, launcher }) {
  const wins = {} // id -> { el, spec, node, min }
  let z = 500
  let opener = null
  let opened = 0
  const bar = $('#wins')

  function paintBar() {
    const top = Object.values(wins).filter((w) => !w.min).sort((a, b) => b.el.style.zIndex - a.el.style.zIndex)[0]
    bar.innerHTML = Object.entries(wins).map(([id, w]) => `<button class="btn" type="button" data-w="${id}" aria-pressed="${w === top}">${icon(w.spec.icon, 18)}${esc(w.spec.title)}</button>`).join('')
    bar.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
      const w = wins[b.dataset.w]
      if (!w.min && b.getAttribute('aria-pressed') === 'true') minimize(b.dataset.w)
      else go(hashOf(b.dataset.w, w.node))
    }))
    Object.values(wins).forEach((w) => w.el.classList.toggle('off', w !== top))
  }

  const hashOf = (id, node) => Object.keys(routes).find((h) => routes[h][0] === id && routes[h][1] === node) ?? Object.keys(routes).find((h) => routes[h][0] === id)

  function build(id) {
    const spec = specs[id]
    const el = document.createElement('section')
    el.className = 'win float'
    el.setAttribute('role', 'dialog')
    el.setAttribute('aria-label', spec.title)
    el.innerHTML = `<div class="tb"><h2>${icon(spec.icon, 18)}<span>${esc(spec.title)}</span></h2>
      <button class="tbb" type="button" data-a="min" aria-label="Minimise"><i class="g-min"></i></button>
      <button class="tbb mx" type="button" data-a="max" aria-label="Maximise"><i class="g-max"></i></button>
      <button class="tbb" type="button" data-a="close" aria-label="Close">x</button></div>
      <div class="tool">${(spec.tools ?? []).map(([h, l]) => `<button class="btn" type="button" data-go="${h}">${esc(l)}</button>`).join('')}
        <label class="addr">Location <span class="sunk" data-addr></span></label><button class="btn" type="button" data-a="copy">Copy link</button></div>
      <div class="wbody"><nav class="tree" aria-label="${esc(spec.title)} contents"></nav><div class="doc" tabindex="-1"></div></div>
      <div class="sbar"><span data-s0></span><span data-s1></span></div>`
    const off = 28 * (opened++ % 6)
    el.style.left = `${Math.max(8, (innerWidth - Math.min(1060, innerWidth - 40)) / 2 + off - 60)}px`
    el.style.top = `${Math.max(8, 24 + off)}px`
    document.body.append(el)
    el.addEventListener('pointerdown', () => focus(id), true)
    el.querySelector('[data-a="min"]').addEventListener('click', () => minimize(id))
    el.querySelector('[data-a="max"]').addEventListener('click', () => el.classList.toggle('max'))
    el.querySelector('[data-a="close"]').addEventListener('click', () => close(id))
    el.querySelector('[data-a="copy"]').addEventListener('click', (e) => copy(location.href, e.currentTarget, 'Copy link'))
    el.querySelectorAll('[data-go]').forEach((b) => b.addEventListener('click', () => go(b.dataset.go)))
    el.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(id) })
    drag(el)
    wins[id] = { el, spec, node: null, min: false }
    return wins[id]
  }

  function drag(el) {
    const tb = el.querySelector('.tb')
    tb.addEventListener('dblclick', (e) => { if (!e.target.closest('button')) el.classList.toggle('max') })
    tb.addEventListener('pointerdown', (e) => {
      if (e.target.closest('button') || narrow() || el.classList.contains('max')) return
      const r = el.getBoundingClientRect()
      const dx = e.clientX - r.left
      const dy = e.clientY - r.top
      tb.setPointerCapture(e.pointerId)
      const move = (m) => {
        el.style.left = `${Math.min(innerWidth - 80, Math.max(-r.width + 120, m.clientX - dx))}px`
        el.style.top = `${Math.min(innerHeight - 90, Math.max(0, m.clientY - dy))}px`
      }
      const up = () => { tb.removeEventListener('pointermove', move); tb.removeEventListener('pointerup', up) }
      tb.addEventListener('pointermove', move)
      tb.addEventListener('pointerup', up)
    })
  }

  function tree(w) {
    const { spec, node } = w
    const link = (it, top) => `<a href="#${hashOf(w.el.dataset.id, it.id) ?? ''}" data-node="${it.id}" class="${top ? 'top' : ''}${it.dim ? ' dim' : ''}"${it.id === node ? ' aria-current="page"' : ''}>${esc(it.label)}</a>`
    w.el.querySelector('.tree').innerHTML = `<div class="root">${esc(spec.path)}</div><ul>${spec.tree.map((g) => (g.items
      ? `<li><span>${esc(g.group)}<small>${g.items.length}</small></span><ul>${g.items.map((it) => `<li>${link(it)}</li>`).join('')}</ul></li>`
      : `<li>${link(g, true)}</li>`)).join('')}</ul>`
    w.el.querySelectorAll('.tree a').forEach((a) => a.addEventListener('click', (e) => {
      const h = a.getAttribute('href').slice(1)
      if (!h) { e.preventDefault(); show(w.el.dataset.id, a.dataset.node) }
    }))
  }

  function show(id, node) {
    const w = wins[id] ?? build(id)
    w.el.dataset.id = id
    const was = w.min || w.el.hidden || !w.node
    if (!w.el.contains(document.activeElement) && !document.activeElement?.closest('.win.float')) opener = document.activeElement
    w.min = false
    w.el.hidden = false
    if (w.node !== node || w.dirty) {
      w.dirty = false
      w.node = node
      tree(w)
      const doc = w.el.querySelector('.doc')
      doc.scrollTop = 0
      w.spec.render(node, doc)
      const [s0, s1] = w.spec.status?.(node) ?? ['', '']
      w.el.querySelector('[data-s0]').textContent = s0
      w.el.querySelector('[data-s1]').textContent = s1
      w.el.querySelector('[data-addr]').textContent = `${w.spec.path}${node && node !== w.spec.home ? `\\${node.toUpperCase()}` : ''}`
    }
    focus(id)
    if (was || !w.el.contains(document.activeElement)) w.el.querySelector('.doc').focus({ preventScroll: true })
    if (narrow()) document.documentElement.style.overflow = 'hidden'
  }

  function focus(id) {
    const w = wins[id]
    if (!w) return
    if (+w.el.style.zIndex !== z) w.el.style.zIndex = ++z
    paintBar()
  }

  function minimize(id) {
    wins[id].min = true
    wins[id].el.hidden = true
    afterHide()
  }

  function close(id) {
    wins[id].el.remove()
    delete wins[id]
    afterHide()
  }

  function afterHide() {
    paintBar()
    const top = Object.entries(wins).filter(([, w]) => !w.min).sort((a, b) => b[1].el.style.zIndex - a[1].el.style.zIndex)[0]
    history.replaceState(null, '', top ? `#${hashOf(top[0], top[1].node)}` : location.pathname + location.search)
    if (!top) {
      document.documentElement.style.overflow = ''
      if (opener?.isConnected) opener.focus({ preventScroll: true })
    }
  }

  function route() {
    const h = decodeURIComponent(location.hash.slice(1))
    if (routes[h]) { show(...routes[h]); return true }
    if (!h) Object.keys(wins).forEach((id) => { if (!wins[id].min) minimize(id) })
    return false
  }

  function go(h) {
    if (location.hash.slice(1) === h) route()
    else location.hash = h
  }

  // The launcher menu on the taskbar.
  const menu = $('#menu')
  const startBtn = $('#start')
  menu.innerHTML = `<div class="side">QUANTUM AGENT BENCH</div>${launcher.map((it) => (it === '-' ? '<hr>' : `<button type="button" role="menuitem" data-go="${it[0]}">${icon(it[2], 22)}${esc(it[1])}</button>`)).join('')}`
  const toggle = (on) => { menu.hidden = !on; startBtn.setAttribute('aria-expanded', String(on)); if (on) menu.querySelector('button')?.focus() }
  startBtn.addEventListener('click', () => toggle(menu.hidden))
  menu.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => { toggle(false); go(b.dataset.go) }))
  document.addEventListener('pointerdown', (e) => { if (!menu.hidden && !menu.contains(e.target) && !startBtn.contains(e.target)) toggle(false) })
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !menu.hidden) { toggle(false); startBtn.focus() } })
  menu.addEventListener('keydown', (e) => {
    const items = [...menu.querySelectorAll('button')]
    const i = items.indexOf(document.activeElement)
    const j = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: items.length - 1 }[e.key]
    if (j !== undefined) { e.preventDefault(); items[(j + items.length) % items.length].focus() }
  })

  const clock = $('#clock')
  const tick = () => { clock.textContent = new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) }
  tick()
  setInterval(tick, 20000)

  window.addEventListener('hashchange', route)
  return { route, go, show, rerender: () => Object.values(wins).forEach((w) => {
    if (!w.node) return
    if (w.min) w.dirty = true
    else w.spec.render(w.node, w.el.querySelector('.doc'))
  }) }
}

export async function copy(text, btn, label) {
  try { await navigator.clipboard.writeText(text); btn.textContent = 'Copied' } catch { btn.textContent = 'Press Ctrl+C' }
  setTimeout(() => { btn.textContent = label }, 1600)
}
