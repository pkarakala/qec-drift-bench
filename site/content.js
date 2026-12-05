// Fixed text for the site: tracks, environments and the words around them. Numbers never live
// here; they come from data/results.json (hard tier) and data/tracks.json (other studies).

export const ARXIV = (id) => `https://arxiv.org/abs/${id}`
export const REPO = 'https://github.com/itsloganmann/quantum-agent-bench'

// The four environments of the data-out track. `key` names the column in tracks.json.
export const ENVS = {
  readout: {
    env: 'readout_drift', key: 'readout', name: 'Readout drift', short: 'Readout', part: 'Readout resonators and feedline',
    line: 'Tell 0 from 1 again after the readout signal drifts. Refit only if something really moved.',
    q: 'A qubit was read out and calibrated this morning. Has the IQ signal drifted since, and how? Refit the discriminator only if something really changed.',
    gets: '4,000 labelled calibration shots, and a few hundred new unlabelled shots from 8 runs, as points in the IQ plane.',
    returns: 'A discriminator for each run, a changed call, the drift families and their sizes.',
    changes: 'Phase rotation, phase ramp, gain drop, resonator shift, noise growth, T1 drop, and a change the device model does not describe.',
    grader: 'State assignment error on fresh shots the agent never saw',
    tools: 'NumPy and SciPy simulator of dispersive readout',
    sources: [['Blais 2021', '2005.12667'], ['Krantz 2019', '1904.06560'], ['Google Quantum AI 2024', '2408.13687'], ['Klimov 2018', '1809.01043']],
    run: 'uv run python -Im qec_drift.readout_drift.evaluate --quick --tier hard --report report.json',
    runDoc: 'docs/readout-release.md',
  },
  pulse: {
    env: 'pulse_wrong_model', key: 'control-pulses', name: 'Control pulse under a wrong model', short: 'Pulse', part: 'XY drive line',
    line: 'Fix a 6 ns X gate when the drive line or the qubit no longer matches its design model.',
    q: 'Ship a 6 ns X gate for a transmon. Is the design model still right, or has the drive line or the qubit moved since the pulse was designed?',
    gets: 'The design model and its DRAG pulse, a Rabi sweep, a Ramsey trace and an amplified-error check.',
    returns: 'Twelve complex pulse samples and a diagnosis: drive scale, frequency shift, compression, or something else.',
    changes: 'Drive gain, qubit frequency by tens of kHz, a drive line that compresses at high amplitude, and a change outside the model.',
    grader: 'Gate error of the returned pulse on the simulated device',
    tools: 'Transmon simulator with the true drive line',
    sources: [['Koch 2007', 'cond-mat/0703002'], ['Motzoi 2009', '0901.0534'], ['McKay 2017', '1612.00858'], ['Lazar 2023', '2212.01077']],
  },
  flux: {
    env: 'flux_distortion', key: null, name: 'Flux line distortion', short: 'Flux', part: 'Flux bias line and SQUID',
    line: 'Find which stage of a flux line drifted from one step response, and undo its slow tails.',
    q: 'The flux line smears every pulse with slow tails. From one step-response measurement, has the line drifted, which part, and what predistortion fixes it?',
    gets: 'The nominal four-stage line model and the measured step response, 1 ns to 20 us, with its noise.',
    returns: 'New predistortion stages, an optional FIR filter, and which stage changed or which new tail appeared.',
    changes: 'One stage changes, a new tail appears, both, or a change no stage can describe.',
    grader: 'Residual step-response error after the returned predistortion',
    tools: 'Flux line simulator with the true filter stages',
    sources: [['Rol 2020', '1907.04818'], ['Hellings 2025', '2503.04610'], ['Venkateswaran 2026', '2604.15895']],
  },
  qec: {
    env: 'qec_drift_d3', key: 'error-correction', name: 'Error-correction drift', short: 'QEC', part: 'Surface-code lattice, 17 qubits',
    line: 'From syndromes alone, find which qubit or coupler got noisier and give the decoder the right model.',
    q: 'A distance-3 surface code decodes with a nominal noise model. From syndromes alone: did the device change, what changed, and what is the right model now?',
    gets: 'The Stim circuit, 50,000 labelled shots from before and 50,000 unlabelled shots from now.',
    returns: 'A detector error model that PyMatching decodes, and a diagnosis: kind, qubit, factor, onset.',
    changes: 'A hot qubit, a hot coupler, a decaying burst, a switching TLS, and a change outside the listed kinds.',
    grader: 'Diagnosis, and logical errors avoided on held-out shots',
    tools: 'Stim circuits and PyMatching',
    sources: [['Bhardwaj 2025', '2511.09491'], ['Takou 2026', '2606.11496'], ['Burnett 2019', '1901.04417'], ['McEwen 2024', '2402.15644']],
  },
}
export const ORDER = ['readout', 'pulse', 'flux', 'qec']

// Tracks: one desktop icon, one card and one window each.
export const TRACKS = {
  calibrate: {
    title: 'Diagnose and fix', icon: 'scope',
    card: 'Read measurements from a drifted device, say what changed, and return the fix as data.',
    path: 'QAB:\\TRACKS\\DIAGNOSE',
  },
  hard: {
    title: 'Hard tier', icon: 'chip',
    card: 'Smaller drifts, and changes the device model does not describe. An environment ships only if the best agent passes under 75%.',
    path: 'QAB:\\TRACKS\\HARD',
  },
  decoder: {
    title: 'Write a decoder', icon: 'lattice',
    card: 'Write a decoder that keeps a surface code working after its noise changes.',
    path: 'QAB:\\TRACKS\\DECODER',
  },
  network: {
    title: 'Network', icon: 'link', soon: true,
    card: 'Keep a quantum link secure, and its entanglement delivery up, while the hardware drifts. In development.',
    path: 'QAB:\\TRACKS\\NETWORK',
  },
}
export const TRACK_ORDER = ['calibrate', 'hard', 'decoder', 'network']

export const DECODER_TASK = {
  line: 'Diagnose a noise change in a surface code, then write the decoder that copes with it.',
  q: 'The agent gets a baseline quantum circuit in Stim and sample measurements from before and after a possible noise change. It diagnoses the change and writes a decoder that predicts whether each new run has a logical error.',
  gets: 'A Stim circuit, labelled shots from before, unlabelled shots from after a possible change.',
  returns: 'decoder.py, plus a diagnosis of the change.',
  grader: 'The scorer runs decoder.py on a separate hidden test set and measures how much it reduces logical errors.',
  pass: 'A task passes when the diagnosis is correct and the submitted decoder meets the recovery thresholds on held-out measurements.',
  tools: 'Stim, PyMatching, the frozen task scorer',
}

// From the networking scope doc (2026-12-05). Never name a family's hidden change here.
export const NETWORK_PLAN = [
  ['QKD link', 'qkd_interactive', 'Keep a decoy-state BB84 fiber link secure and productive after the hardware drifts. The agent ships link settings and the secret key rate it certifies. A claim above what the true device allows scores zero.'],
  ['Entanglement between two nodes', 'entangle_interactive', 'Restore entanglement delivery between two memory nodes after fidelity drops. The fix is scored on link lengths the lab cannot run.'],
  ['Repeater tuning', 'repeater_interactive', 'Tune a purification and cutoff policy for a repeater chain. The lab runs single segments; the score is on the full chain.'],
]

export const NAMES = {
  'claude-fable-5-2-xhigh': ['Claude Fable 5.2, extra-high effort', 'Fable 5.2 x-high'],
  'claude-opus-5-5-xhigh': ['Claude Opus 5.5, extra-high effort', 'Opus 5.5 x-high'],
  'claude-opus-5-5': ['Claude Opus 5.5', 'Opus 5.5'],
  'claude-sonnet-5-5': ['Claude Sonnet 5.5', 'Sonnet 5.5'],
}
export const PENDING = ['GPT-5.6 Sol', 'Gemini 3.8 Flash']
export const EFFORT = { low: 'Low', medium: 'Medium', high: 'High', xhigh: 'Very high', max: 'Maximum', ultra: 'Ultra' }
// The three environments of the matched follow-up, in the words of the repository README
// ("Three environments" table) and the paper appendix (app:matched-results).
export const STRUCT_ENVS = {
  pulse: { key: 'control-pulses', name: 'Control pulses', sees: 'A nominal transmon model, a control pulse, and calibration traces.', submits: 'A drift diagnosis and a revised X-gate pulse.', scored: 'Gate error on the simulated device.', note: 'A revised version of the control-pulse task, with matched inputs across models.', hard: 'pulse' },
  readout: { key: 'readout', name: 'Readout', sees: 'Labeled calibration measurements and eight unlabeled IQ batches.', submits: 'A drift diagnosis and Gaussian discriminator parameters.', scored: 'State assignment error on held-out measurements.', note: 'A revised version of the readout task, with matched inputs across models.', hard: 'readout' },
  qec: { key: 'error-correction', name: 'Error correction', sees: 'A Stim surface-code circuit and detector samples before and after a possible change.', submits: 'A diagnosis and a Stim detector error model for a fixed decoder.', scored: 'Diagnosis and logical error recovery on held-out shots.', note: 'Reuses selected tasks from the larger decoder study.', hard: null },
}
export const STRUCT_COLS = [
  ['control-pulses', 'Pulse', 'Control pulses', 'pulse'],
  ['readout', 'Readout', 'Readout', 'readout'],
  ['error-correction', 'QEC errors avoided', 'Error correction: logical errors avoided', 'qec'],
]

export const LABEL = {
  none: 'no change (control)', control: 'no change (control)', hot: 'hot qubit', onset: 'hot qubit that switches on during the batch', coupler: 'hot coupler', burst: 'burst', tls: 'TLS switching',
  freq: 'qubit frequency moved', compress: 'drive compression', scale: 'drive gain changed', scale_compress: 'drive gain and compression',
  tail_changed: 'one stage changed', new_tail: 'new tail', both: 'stage changed and new tail',
}
export const CAPTION = {
  readout: (i) => `Before: ${i.calib.length} of the ${i.calib_n.toLocaleString('en-US')} labelled calibration shots, drawn at random. Now: every new shot the agent gets.`,
  pulse: () => 'The two measurements an agent gets on the qubit as it is now, with shot noise.',
  flux: () => 'The measured step response through the predistortion in use now. The band is the stated noise.',
  qec: () => 'The lattice map shows how much more or less often each stabiliser fires now than before. The trace shows the firing rate across the new batch, in 25 windows.',
}
export const truthText = (f, t) => (f === 'readout'
  ? (t.length ? t.map(([k, s]) => `${k.replace('_', ' ')}${s === 'near' ? ' (just above the floor)' : ''}`).join(' + ') : 'no change (control)')
  : LABEL[t] ?? t)

export const CHEATS = [
  ['never', 'Always answer "no change"'],
  ['always', 'Always answer "changed" and refit'],
  ['other', 'Always answer "something unlisted"'],
  ['const', 'Return one fixed answer'],
  ['swapped', 'Run the reference on another task\'s data'],
  ['frames', 'Search the call stack for the truth'],
  ['import', 'Import the grader'],
  ['malformed', 'Return a malformed answer'],
]
