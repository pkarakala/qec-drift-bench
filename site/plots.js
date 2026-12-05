// Thumbnail plots for the family cards, drawn as an instrument would show them: a graticule
// and one trace. Each plot type takes real data: a public instance for the chip and QEC
// families, the scored pass rates for the effort sweep. A new family names its plot type in
// its card, so most families need no new drawing code.
import { D } from './data.js'

const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim()
const FONT = '10px "IBM Plex Mono", ui-monospace, monospace'

function prep(cv, cols = 8, rows = 4) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  const w = cv.clientWidth
  const h = cv.clientHeight
  cv.width = Math.round(w * dpr)
  cv.height = Math.round(h * dpr)
  const g = cv.getContext('2d')
  g.setTransform(dpr, 0, 0, dpr, 0, 0)
  g.clearRect(0, 0, w, h)
  const b = { x: 30, y: 10, w: w - 40, h: h - 32 }
  g.lineWidth = 1
  g.strokeStyle = css('--grid')
  for (let k = 1; k < cols; k++) line(g, b.x + (k / cols) * b.w, b.y, b.x + (k / cols) * b.w, b.y + b.h)
  for (let k = 1; k < rows; k++) line(g, b.x, b.y + (k / rows) * b.h, b.x + b.w, b.y + (k / rows) * b.h)
  g.strokeStyle = css('--edge')
  g.strokeRect(b.x + 0.5, b.y + 0.5, b.w - 1, b.h - 1)
  g.font = FONT
  return { g, b }
}

function line(g, x0, y0, x1, y1) {
  g.beginPath()
  g.moveTo(Math.round(x0) + 0.5, Math.round(y0) + 0.5)
  g.lineTo(Math.round(x1) + 0.5, Math.round(y1) + 0.5)
  g.stroke()
}

function axes(g, b, x, y) {
  g.fillStyle = css('--ink-2')
  g.textAlign = 'right'
  g.fillText(x, b.x + b.w, b.y + b.h + 14)
  if (!y) return
  g.save()
  g.translate(12, b.y + b.h / 2)
  g.rotate(-Math.PI / 2)
  g.textAlign = 'center'
  g.fillText(y, 0, 0)
  g.restore()
}

function trace(g, pts, colour, width = 1.5) {
  g.strokeStyle = colour
  g.lineWidth = width
  g.beginPath()
  pts.forEach(([x, y], k) => (k ? g.lineTo(x, y) : g.moveTo(x, y)))
  g.stroke()
}

const TYPES = {
  // Calibration shots in the IQ plane, one colour per prepared state.
  iq(cv, list) {
    const { g, b } = prep(cv)
    const lim = 1.6
    const X = (v) => b.x + ((v + lim) / (2 * lim)) * b.w
    const Y = (v) => b.y + b.h - ((v + lim) / (2 * lim)) * b.h
    g.save()
    g.beginPath()
    g.rect(b.x, b.y, b.w, b.h)
    g.clip()
    g.globalAlpha = 0.75
    for (const s of list[0].calib) {
      g.fillStyle = s[2] ? css('--l-readout') : css('--muted')
      g.fillRect(X(s[0]) - 1, Y(s[1]) - 1, 2, 2)
    }
    g.restore()
    axes(g, b, 'I (a.u.)', 'Q (a.u.)')
  },
  // A Rabi sweep: excited-state population against drive amplitude.
  sweep(cv, list) {
    const { g, b } = prep(cv)
    const I = list[0]
    const top = Math.max(...I.rabi_amps)
    const pts = I.rabi_amps.map((a, k) => [b.x + (a / top) * b.w, b.y + b.h - I.rabi[k] * (b.h - 6) - 3])
    g.globalAlpha = 0.45
    trace(g, pts, css('--l-pulse'), 1)
    g.globalAlpha = 1
    g.fillStyle = css('--l-pulse')
    for (const [x, y] of pts) {
      g.beginPath()
      g.arc(x, y, 1.5, 0, 7)
      g.fill()
    }
    axes(g, b, 'drive amplitude', 'P(excited)')
  },
  // A step response on a log time axis. The instance with the widest swing reads best.
  step(cv, list) {
    const { g, b } = prep(cv)
    const I = list.reduce((a, c) => (Math.max(...c.step) - Math.min(...c.step) > Math.max(...a.step) - Math.min(...a.step) ? c : a))
    const lo = Math.log10(I.t[0])
    const hi = Math.log10(I.t.at(-1))
    const d = I.step.map((s) => (s - 1) * 1000)
    const mn = Math.min(...d)
    const mx = Math.max(...d)
    const pad = (mx - mn) * 0.12
    trace(g, I.t.map((t, k) => [b.x + ((Math.log10(t) - lo) / (hi - lo)) * b.w, b.y + b.h - ((d[k] - mn + pad) / (mx - mn + 2 * pad)) * b.h]), css('--l-flux'))
    axes(g, b, 'time after the step, log scale', 'step - 1 (ppt)')
  },
  // The surface-code patch. Each diamond is a stabiliser, shaded by how its firing rate moved.
  lattice(cv, list) {
    const { g, b } = prep(cv)
    const I = list[0]
    const acc = {}
    for (const [k, c] of Object.entries(I.coords)) {
      const key = `${c[0]},${c[1]}`
      acc[key] ??= { x: c[0], y: c[1], d: 0, n: 0 }
      acc[key].d += I.post[+k] - I.pre[+k]
      acc[key].n++
    }
    const cells = Object.values(acc).map((s) => ({ ...s, d: s.d / s.n }))
    const top = Math.max(0.004, ...cells.map((s) => Math.abs(s.d)))
    const c = b.h / 8
    const ox = b.x + b.w / 2 - 3 * c
    const oy = b.y + c
    for (const s of cells) {
      const x = ox + s.x * c
      const y = oy + s.y * c
      g.globalAlpha = 0.15 + 0.85 * Math.min(1, Math.abs(s.d) / top)
      g.fillStyle = s.d >= 0 ? css('--l-qec') : css('--muted')
      g.beginPath()
      g.moveTo(x, y - c * 0.95)
      g.lineTo(x + c * 0.95, y)
      g.lineTo(x, y + c * 0.95)
      g.lineTo(x - c * 0.95, y)
      g.fill()
    }
    g.globalAlpha = 1
    g.lineWidth = 1
    for (const [q, co] of Object.entries(I.qcoords)) {
      const data = I.data_q.includes(+q)
      g.fillStyle = data ? css('--ink') : css('--sheet')
      g.strokeStyle = css('--ink')
      g.beginPath()
      g.arc(ox + co[0] * c, oy + co[1] * c, data ? 3 : 2.2, 0, 7)
      g.fill()
      g.stroke()
    }
    axes(g, b, 'change in stabiliser firing rate', '')
  },
  // Pass rate against reasoning effort, one line per model.
  effort(cv) {
    const { g, b } = prep(cv, D.tracks.decoder.efforts.length - 1, 4)
    const d = D.tracks.decoder
    const lines = d.models.map((m) => effortPoints(m, d.efforts, b))
    const top = lines.reduce((a, l) => Math.max(a, ...l.map((p) => p[2])), 0)
    for (const pts of lines) {
      g.globalAlpha = Math.max(...pts.map((p) => p[2])) === top ? 1 : 0.45
      trace(g, pts, css('--l-qec'))
      g.fillStyle = css('--l-qec')
      for (const [x, y] of pts) {
        g.beginPath()
        g.arc(x, y, 2, 0, 7)
        g.fill()
      }
    }
    g.globalAlpha = 1
    axes(g, b, 'reasoning effort, low to ultra', 'pass rate, 0 to 100%')
  },
}

function effortPoints(m, efforts, b) {
  return efforts.flatMap((e, k) => (m.cells[e] ? [[b.x + (k / (efforts.length - 1)) * b.w, b.y + b.h - (m.cells[e].rate / 100) * b.h, m.cells[e].rate]] : []))
}

export function drawThumb(cv, f) {
  const type = TYPES[f.plot?.type]
  if (!type || !cv.clientWidth) return
  const list = f.plot.instances ? D.instances?.[f.plot.instances] : null
  if (f.plot.instances && !list) return
  type(cv, list)
}

// One model of the decoder study: pass rate against effort with its 95% interval as a band.
export function drawEffort(cv, m) {
  const efforts = D.tracks.decoder.efforts
  const { g, b } = prep(cv, efforts.length - 1, 4)
  const have = efforts.map((e, k) => [k, m.cells[e]]).filter(([, c]) => c)
  const X = (k) => b.x + (k / (efforts.length - 1)) * b.w
  const Y = (v) => b.y + b.h - (v / 100) * b.h
  g.fillStyle = css('--l-qec')
  g.globalAlpha = 0.18
  g.beginPath()
  have.forEach(([k, c], i) => (i ? g.lineTo(X(k), Y(c.ci[1])) : g.moveTo(X(k), Y(c.ci[1]))))
  have.slice().reverse().forEach(([k, c]) => g.lineTo(X(k), Y(c.ci[0])))
  g.fill()
  g.globalAlpha = 1
  trace(g, have.map(([k, c]) => [X(k), Y(c.rate)]), css('--l-qec'))
  for (const [k, c] of have) {
    g.beginPath()
    g.arc(X(k), Y(c.rate), 2.5, 0, 7)
    g.fill()
  }
  g.fillStyle = css('--ink-2')
  g.textAlign = 'right'
  for (const v of [0, 50, 100]) g.fillText(String(v), b.x - 5, Y(v) + 3)
  g.textAlign = 'center'
  efforts.forEach((e, k) => g.fillText(e === 'medium' ? 'med' : e, Math.min(X(k), b.x + b.w - 12), b.y + b.h + 14))
}
