// Desktop icons, drawn on a 32 px grid with flat fills and a 1 px dark keyline, in the manner of
// a workstation icon set. Colours come from the page tokens, so both themes read.

const K = 'var(--ic-line)'
const frame = (inner, fill = 'var(--ic-face)') => `<rect x="3.5" y="5.5" width="25" height="19" fill="${fill}" stroke="${K}"/>${inner}`

const ICONS = {
  // A scope screen with a trace that has drifted off its old position.
  scope: frame(`<rect x="5.5" y="7.5" width="21" height="15" fill="var(--ic-glass)" stroke="${K}"/>
    <path d="M6 18h3l2-6 3 8 3-10 2 5h7" fill="none" stroke="var(--ic-trace)" stroke-width="1.5"/>
    <path d="M6 15h20" stroke="var(--ic-grid)" stroke-dasharray="1 2"/>
    <rect x="12.5" y="24.5" width="7" height="3" fill="var(--ic-face)" stroke="${K}"/>`),
  // A die with pads and one qubit marked.
  chip: `<rect x="7.5" y="7.5" width="17" height="17" fill="var(--ic-die)" stroke="${K}"/>
    ${[10, 14, 18, 22].map((v) => `<path d="M${v} 4v3M${v} 25v3M4 ${v}h3M25 ${v}h3" stroke="${K}"/>`).join('')}
    <rect x="11.5" y="11.5" width="9" height="9" fill="var(--ic-copper)" stroke="${K}"/>
    <path d="M14 16h4M16 14v4" stroke="var(--ic-face)" stroke-width="1.5"/>`,
  // A distance-3 surface-code patch: data qubits on a grid, two shaded plaquettes.
  lattice: `<rect x="4.5" y="4.5" width="23" height="23" fill="var(--ic-face)" stroke="${K}"/>
    <rect x="8" y="8" width="8" height="8" fill="var(--ic-copper)" opacity="0.8"/><rect x="16" y="16" width="8" height="8" fill="var(--ic-copper)" opacity="0.8"/>
    <rect x="16" y="8" width="8" height="8" fill="var(--ic-glass)"/><rect x="8" y="16" width="8" height="8" fill="var(--ic-glass)"/>
    ${[8, 16, 24].flatMap((x) => [8, 16, 24].map((y) => `<circle cx="${x}" cy="${y}" r="2" fill="var(--ic-face)" stroke="${K}"/>`)).join('')}`,
  // Two nodes joined by a photon link.
  link: `<rect x="2.5" y="11.5" width="8" height="10" fill="var(--ic-face)" stroke="${K}"/><rect x="21.5" y="11.5" width="8" height="10" fill="var(--ic-face)" stroke="${K}"/>
    <circle cx="6.5" cy="16.5" r="2" fill="var(--ic-copper)"/><circle cx="25.5" cy="16.5" r="2" fill="var(--ic-copper)"/>
    <path d="M11 16.5c1.5-3 3-3 4.5 0s3 3 4.5 0" fill="none" stroke="var(--ic-trace-2)" stroke-width="1.5"/>
    <path d="M6.5 21.5v5M25.5 21.5v5M3 26.5h26" stroke="${K}"/>`,
  // Standings: a ruled table with a highlighted best cell.
  board: `<rect x="4.5" y="5.5" width="23" height="21" fill="var(--ic-paper)" stroke="${K}"/><rect x="4.5" y="5.5" width="23" height="4" fill="var(--ic-title)" stroke="${K}"/>
    ${[13.5, 17.5, 21.5].map((y) => `<path d="M5 ${y}h22" stroke="var(--ic-grid)"/>`).join('')}<path d="M12.5 10v16M19.5 10v16" stroke="var(--ic-grid)"/>
    <rect x="13" y="14" width="6" height="3" fill="var(--ic-hi)"/><path d="M6 12h5M6 16h4M6 20h5M6 24h3" stroke="${K}"/>`,
  // IQ plane with two blobs of shots.
  data: frame(`<rect x="5.5" y="7.5" width="21" height="15" fill="var(--ic-paper)" stroke="${K}"/>
    ${[[11, 13], [12, 15], [10, 16], [13, 14], [9, 14], [20, 16], [21, 18], [19, 18], [22, 17], [20, 19]].map(([x, y], i) => `<rect x="${x}" y="${y}" width="1.6" height="1.6" fill="${i < 5 ? 'var(--ic-trace)' : 'var(--ic-copper)'}"/>`).join('')}
    <path d="M16 8v14" stroke="var(--ic-grid)" stroke-dasharray="1 2"/><rect x="12.5" y="24.5" width="7" height="3" fill="var(--ic-face)" stroke="${K}"/>`),
  // Clipboard with a checklist.
  method: `<rect x="7.5" y="5.5" width="17" height="22" fill="var(--ic-paper)" stroke="${K}"/><rect x="12.5" y="3.5" width="7" height="4" fill="var(--ic-copper)" stroke="${K}"/>
    ${[12, 17, 22].map((y) => `<path d="M10 ${y}l1.5 1.5 2.5-3" fill="none" stroke="var(--ic-trace)" stroke-width="1.4"/><path d="M16 ${y}h6" stroke="${K}"/>`).join('')}`,
  // A bound volume, for citation.
  cite: `<path d="M6.5 6.5h17v20h-17z" fill="var(--ic-copper)" stroke="${K}"/><path d="M9.5 6.5v20" stroke="${K}"/>
    <rect x="12.5" y="10.5" width="8" height="4" fill="var(--ic-paper)" stroke="${K}"/><path d="M23.5 8.5h2v20h-17v-2" fill="none" stroke="${K}"/>`,
}

export const icon = (name, size = 32) => `<svg class="ic" width="${size}" height="${size}" viewBox="0 0 32 32" aria-hidden="true" shape-rendering="crispEdges">${ICONS[name] ?? ICONS.board}</svg>`
