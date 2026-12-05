// The data store and the helpers every view shares. Five files feed the site:
// families.json and scores.json (written by build_registry.py from cards/), results.json
// (hard tier), tracks.json (the two Codex studies) and instances.json (public instances).
import { NAMES, BASE } from './content.js'

export const D = { reg: null, scores: null, results: null, tracks: null, instances: null, instancesError: false, models: [] }
// What the leaderboard and the wall currently show. One sub-bench filter drives both.
export const S = { bench: 'all', view: 'ranking', study: null, q: '' }

export const $ = (s, r = document) => r.querySelector(s)
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)
export const p1 = (v) => `${v.toFixed(1)}%`
export const p0 = (v) => `${Math.round(v)}%`
export const day = (d) => new Date(`${d}T12:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })

async function load(path) {
  const r = await fetch(path)
  if (!r.ok) throw new Error(`Could not load ${path} (${r.status})`)
  return r.json()
}

export async function loadAll() {
  ;[D.reg, D.scores, D.results, D.tracks] = await Promise.all(['families', 'scores', 'results', 'tracks'].map((n) => load(`data/${n}.json`)))
  D.models = D.results.models.map((id) => ({ id, name: NAMES[id]?.[0] ?? id, short: NAMES[id]?.[1] ?? id }))
  // The instances are the largest file and only the plots need them.
  D.ready = load('data/instances.json').then((x) => { D.instances = x }).catch((e) => { D.instancesError = true; console.error(e) })
}

export const fams = (bench = 'all') => D.reg.families.filter((f) => bench === 'all' || f.bench === bench)
export const fam = (key) => D.reg.families.find((f) => f.slug === key || f.id === key)
export const benchOf = (id) => D.reg.benches.find((b) => b.id === id)
export const scored = (f) => f.state === 'public'
export const hardOf = (f) => (f.studies.hard ? D.results.tasks[f.studies.hard.env] : null)
export const selected = (f) => hardOf(f)?.status === 'included'
export const primary = (f) => ['hard', 'decoder', 'diagnose'].find((s) => f.studies[s])
export const rowsOf = (f, study, metric = 'pass') => D.scores.rows.filter((r) => r.family === f.id && r.study === study && r.metric === metric)
export const agentRows = (f, study = primary(f), metric = 'pass') => rowsOf(f, study, metric).filter((r) => r.harness !== 'scripted')
export const label = (r) => r.label ?? NAMES[r.model]?.[0] ?? BASE[r.model] ?? r.model

// One status per family, in this order: in development, selected or held back on the hard
// tier, otherwise scored in a study that has no selection rule.
export function status(f) {
  if (!scored(f)) return { key: 'dev', label: 'in development', color: 'var(--dev)' }
  if (!f.studies.hard) return { key: 'scored', label: 'scored', color: 'var(--ok)' }
  return selected(f) ? { key: 'selected', label: 'selected', color: 'var(--ok)' } : { key: 'held', label: 'held back', color: 'var(--hold)' }
}

// The best agent on the family's main study, and how many tasks that study has.
export function headline(f) {
  const rows = agentRows(f)
  if (!rows.length) return null
  const best = rows.reduce((a, b) => (b.value > a.value ? b : a))
  const base = rowsOf(f, primary(f)).find((r) => r.model === 'reference')
  return { best, tasks: (base ?? best).n, study: primary(f), count: rows.length, values: rows.map((r) => r.value).sort((a, b) => a - b) }
}

export function heldWhy(f) {
  const r = hardOf(f)
  const best = r.pass[r.best]
  const bar = p0(D.results.threshold * 100)
  if (best.ci[0] > D.results.threshold) return `because its best agent passes above the ${bar} bar, so it returns as a harder version`
  if (best.rate > D.results.threshold) return `as a close call, with its best agent just above the ${bar} bar and an interval that crosses it`
  return 'because it did not pass every selection check'
}

export async function copy(text, btn, was) {
  try {
    await navigator.clipboard.writeText(text)
    btn.textContent = 'Copied'
  } catch {
    btn.textContent = 'Select the text and copy'
  }
  setTimeout(() => { btn.textContent = was }, 1600)
}
