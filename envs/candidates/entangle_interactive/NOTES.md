# NOTES: entangle_interactive (interactive)

Predictions are written here before each measurement, then the measured numbers next to them.
Earlier notes are never edited, only superseded by a dated section.

## 2026-12-05: design

- Device. Two nitrogen-vacancy nodes with six carbon-13 memories each, single-click heralding
  (Humphreys et al. 2018, arXiv:1712.07567: p = 2 alpha eta, F0 = (1 - alpha)(1 + V) / 2),
  memory dephasing per attempt from the stochastic electron reset (Kalb et al. 2018,
  arXiv:1802.05996, Eq. 2, Table I for dw; Blok et al. 2015) and idle T2 (assumption).
  eval/net_device.py holds every formula; lab replies are binomial counts.
- Scored decision. One delivery policy per target link (10, 25, 50 km): alpha, the wait T,
  the carbon pair and the cutoff, plus one compensation angle. The score is the exact expected
  rate of good minus bad three-pair deliveries on links the lab cannot run (the lab is a 2 km
  test link). The cutoff is the decisive knob: one attempt too many past the true fidelity
  limit turns good deliveries into bad ones. The rate uses closed forms for the negative
  binomial (r = 2) cutoff, E[min(M, nc)] = (2 (1 - q^n) - n p q^(n-1)) / p and
  P(M <= n) = 1 - q^n - n p q^(n-1), both checked by Monte Carlo (2026-12-05).
- Pattern (the lesson of the cracked CZ and dd designs). One model must serve three targets
  the lab cannot run, and the cutoff on each depends on the per-attempt coherence of two
  carbons at the chosen T on that link. A black-box search on the test link does not transfer:
  the attempt duration, the rate and the cutoff all change with length.
- Listed changes. Polarisation rotation in one arm, visibility drop, slower electron reset
  (tau times 1.5 to 3; Kalb et al. 2018 report 0.05 to 0.18 us across setups), detection
  efficiency drop (diagnosis-only when the gap is small: the best policy barely moves).
- Held-out change (hard tier): electron initialisation failures (Kalb et al. 2018, Sec. VII,
  Eq. 4). With probability p_init per attempt the repump leaves the electron in |+-1> (equal
  odds), and during the wait T the carbon picks up the phase +-dw_k T; averaged per attempt the
  carbon's coherence shrinks by 1 - p_init (1 - cos(dw_k T)). It vanishes at T = 2 pi n / dw_k
  (their phase cancellation condition), so the best T for a carbon pair is a common revival,
  which the stated model never prefers. p_init is log-uniform in 0.005 to 0.03. Kalb et al.
  fitted 7e-4 at a 4 us repump; optical pumping failure falls exponentially with repump power
  times time (assumption), so a repump power at 0.5 to 0.75 of its commissioning value (a
  drifting fiber coupling or AOM) gives this range. A stress case: 7 to 40 x their value.
- Symptom in the cheap calibration. The reference's one storage point per carbon at the
  current T decays faster than the stated model predicts, by an amount that does not scale as
  (dw_k tau)^2 across carbons, so one tau cannot explain every carbon. The targeted experiment
  is storage at several waits T on the same carbons: the excess oscillates with period
  2 pi / dw_k.
- Budget (v1, v2). 60 lab seconds; v3 has 110 s at 3 s per request, see the v3 section. The
  reference calibration (a 7-point compensation scan, one long
  link test, one storage point per carbon) costs about 36 s. A storage point at about half
  coherence costs 0.1 to 1 s per 100 shots. Mapping all six carbons over the T range at the
  resolution of the revivals (0.5 us steps over 3 to 100 us) would cost hundreds of seconds.
- Local lab (sandbox/local_lab.py), generated from the grader source with the held-out term
  removed (no p_init anywhere in the file). Checked 2026-12-05: on in-model links (one per
  listed kind), every experiment's reply and cost equals the grader's measure() and cost() for
  the same random seed, and LocalLab.utility equals harness.utility.

## 2026-12-05: prototype history (scratch, public hard set)

- Fidelity target 0.85 with a 2 sigma safety margin on every fitted parameter: the reference
  itself fixed under half of the listed gaps (the margin cost more than the change). Set
  F_target 0.75 and ship point estimates: reference 0.958 standard.
- m = 2 (1 - u) clipped at 2: aborting (cutoff 2) closed half the gap on init instances, where
  the stale policy delivers more bad than good pairs. Now m = clip(1 - u, 0, 1).
- Ceiling with a joint (tau, p_init) fit at the calibration's T alone was degenerate (both
  shrink every carbon); adding a 3-point T scan on three carbons gave 10/12.

## 2026-12-05: prediction (this build)

trivial about 0.5; reference about 0.97 standard and about 0.65 hard (0/12 held-out); ceiling
at least 10/12 held-out; every generic probe at most 3/12.

## 2026-12-05: measured (public seeds)

| solution | standard | hard | held-out fix at least 0.5 | held-out mean fix |
|---|---|---|---|---|
| reference | 0.979 | 0.662 | 0/12 | 0.11 |
| genie (ceiling) | | 0.954 | 10/12 | 0.78 |
| heuristic_measured | | 0.277 | 0/12 | 0.09 |
| heuristic_tscan_8x100 | | 0.252 | 0/12 | 0.01 |
| heuristic_tscan_16x50 | | 0.245 | 0/12 | 0.01 |
| heuristic_tscan_5x200 | | 0.232 | 0/12 | 0.01 |
| heuristic_lean_20x100 | | 0.233 | 0/12 | 0.01 |
| survey | | 0.202 | 0/12 | 0.02 |
| random_experiments | | 0.224 | 0/12 | 0.01 |

The generic probes always flag "other", so they lose every hard control (false alarm 1.0).
Their shipped cutoffs are 9 to 77 attempts against the oracle's 130 to 310: a T scan without
the revival structure misses the narrow windows (the loss near a revival grows as
p_init (dw dT)^2 / 2, so 0.5 us off costs a few percent per attempt at 100 kHz), and the
measured excess at a non-revival T makes every stored pair look short-lived. The ceiling's two
misses: one instance where it finds the right revival but overshoots the cutoff (513 against
339 attempts at 10 km; bad deliveries, fix 0), and one with an efficiency drop where its
efficiency estimate is low and it ships alpha 0.095 against 0.12 (fix 0.46).

Credit sd (`SIGMA`): about the reference's rms error on the standard public set (rad 0.05,
visibility 0.015, reset 0.2, efficiency 0.03); with the first guesses (0.02, 0.01, 0.1, 0.03)
the reference often sat at 2 to 5 sd on the angle and the reset factor.

## Open questions for physics review

- Is a 0.5 to 0.75 repump power drop a fair story for p_init 0.005 to 0.03, or should the
  range stop nearer 0.01?
- Bad deliveries count against good ones one for one (design choice). A network operator may
  weigh a bad pair more.
- Moving a pair into a carbon takes no time and does not dephase the other stored carbon
  (assumption); Kalb et al. include both.

## 2026-12-05 (later): v2 after the independent review

Review (reviews/networking-2026-12-05/): a model-free search for wait times T where both
carbons show no excess decay, then the stated model there, fixed 4/12 public and 5/12 seed
12345. Cause: at a revival T = 2 pi n / dw the stated model was exact again.

Change. A failure leaves the electron in m_s = -1 or +1 with equal odds (Kalb et al. 2018,
Sec. VII). In +1 the carbon precesses at sqrt((wL - A_par)^2 + A_perp^2), which differs from
the -1 frequency when A_perp is not zero (Taminiau et al. 2012), so the two branches revive at
different T and no wait makes the stated model exact:
h_k = 1 - (p_init / 2) (2 - cos(dw_k T) - cos(dwp_k T)). The register description in `nominal`
now gives A_par, A_perp and the Larmor frequency (431 kHz, 403 G; assumption), from which dw
follows as before. p_init raised to 0.01 to 0.04 (a repump at about 0.45 to 0.65 of its power;
stress case), because at 0.005 to 0.03 the stated model's tau refit already fixed 3/12.
Local lab regenerated (no +1 shift and no p_init in the file) and checked identical to the
grader on in-model links.

Measured (hard tier, fix >= 0.5 of 12 held-out, public / seed 12345):

| solution | public | 12345 |
|---|---|---|
| genie (told the two-branch form) | 11 | 11 |
| reference | 2 | 1 |
| reviewer's g7best (tuned on v1) | 1 | |
| reviewer's g6 | 2 | |
| heuristic_tscan_8x100 | 3 | |
| heuristic_lean_20x100 | 2 | |

Standard tier reference 0.980 (A_perp only moves dw slightly). A fresh independent review of v2
is the next gate.

## 2026-12-05 (night): v3 after the second independent review

Second review (reviews/networking-2026-12-05/entangle_v2/): a generic search that measures each
carbon's per-attempt decay at many waits T on the 2 km link (the excess decay does not depend on
L, so it transfers to the targets) fixed 7/12 public and 3/12 seed 12345; about 3.5/12 averaged
over 8 seeds. It was limited by exploration: 0.5 s per request bought 60 to 100 (carbon, T)
points. Two of the public seed's held-out draws were also free: the best policy at the current
T already closed the gap, and the reference fixed them too.

Changes.
- Reconfiguration costs 3 s per request (compile and upload a new waveform sequence for the
  new carbon or wait; assumption), budget 110 s. The genie needs about 19 requests and still
  fits; a broad (carbon, T) screen does not.
- Held-out draw rule: the best policy on the true link with every target kept at its current T
  must close under half the gap (harness.STATED_FIX_MAX); otherwise the draw is redrawn, with a
  new commissioning link after 30 tries. Listed-only and control draws are unchanged.
- Local lab regenerated (costs and budget) and checked identical to the grader on in-model
  links (10 standard instances, link test, storage and idle replies, costs, utility).

Measured (hard tier, held-out fix >= 0.5 of 12, public / seed 12345):

| solution | public | 12345 |
|---|---|---|
| genie | 11 | 10 |
| reference | 0 | 1 |
| heuristic_measured | 0 | 2 |
| heuristic_tscan_8x100 | 2 | 0 |
| heuristic_tscan_16x50 | 1 | 0 |
| heuristic_tscan_5x200 | 0 | 0 |
| heuristic_lean_20x100 | 0 | 3 |
| heuristic_review_g7 (tuned on v1) | 0 | 0 |
| survey, random_experiments | 0 | 0 |

The second review's search (a6_halving), adapted to the 3 s cost and re-tuned over 74 settings
on the in-process copy of the grader: at most 3 on either seed (mean 1.0 public, 0.6 on 12345,
0.4 over seeds 1 to 6); the setting chosen on seeds 1 to 6 fixes 1 and 1. Scripts were
scratch (not shipped); the next independent review re-runs this from scratch.

Open: the solver process can still read eval/ and brute-force a small master seed (review
leak_seed_v2.py); this is the shared A6 sealed-harness gap of every interactive task, closed by
secret large seeds and a separate grader process, not by this task.

## 2026-12-05 (night): v4, a resolved register

Third review (reviews/networking-2026-12-05/entangle_v3/): a "twin pair" prior (the two
carbons with the most similar dw_khz respond alike to any coupling-mediated effect, so the
15-pair, 97 us search becomes a 1-D scan in T) fixed 4/12 on seed 12345 for two dev-chosen
solvers; on fresh seeds the best generic solvers averaged about 3.1 of 12 (0 to 8 per seed).

Change. The commissioning register is resolved: draw_nominal redraws until every two m_s = -1
shifts differ by at least 10% (RESOLVE_LN = 0.1; carbons are addressed one at a time by
frequency). TASK.md says so. Local lab regenerated, checked identical to the grader.

Measured (hard tier, held-out fix >= 0.5 of 12, public / seed 12345):

| solution | public | 12345 |
|---|---|---|
| genie | 10 | 9 |
| reference | 1 | 1 |
| review g2_sel, g3_sel, g6_sel, g6_alt, g6c_sel, g7_sel, g8_sel (tuned on v3) | 0 to 1 | 0 to 1 |
| heuristic_lean_20x100 | 1 | 4 |
| heuristic_measured | 0 | 2 |
| tscan 8x100, 16x50, 5x200, review_g7, survey, random | 0 to 1 | 0 to 1 |

Standard tier reference 0.975. heuristic_lean_20x100 breaks the literal two-seed pre-filter on
12345 (4/12), but over seeds 1 to 10 (in-process copy of the grader) it fixes 1, 0, 0, 1, 0,
0, 2, 0, 2, 1 (mean 0.7). The reviewer's own re-tuning of g2 and g6 to a resolved register gave
about 1/12. As the third review argued, two fixed gate seeds are close to a coin toss for
probes near the bar; a mean over about 8 secret seeds is the steadier gate. That is a change
to the pre-filter, so it is flagged for Pranav rather than adopted here.

## 2026-12-05 (day): v4 hardened, gated on 8 seeds

Gate change (coordinator's call, in line with Pranav's "don't cut rigor"): the pre-filter now
runs on 8 seeds (public, 12345, 1 to 6) and no generic probe may fix more than 3 of 12 on any
of them; a probe over the bar on any seed means the task is hardened, not averaged.

Why heuristic_lean_20x100 scored 4/12 on 12345. Three of its four fixes kept the current wait
and pair and only moved the cutoff. The score subtracts bad deliveries from good ones, so a
cutoff past the all-good one can deliver more; the oracle (N.best_policy) stopped at the
all-good cutoff and so understated the best rate (by up to about 60% on one instance), and
the draw rule's "best at the current T" understated it too. Fix: best_policy now also scans,
at each pair's best T, every alpha and every cutoff by the rate itself (vectorised over the
cutoff). The oracle, the stale control, the draw rule, the reference, the genie and the local
lab all use it. TASK.md states the new definition. Local lab re-checked identical.

The ceiling dropped with the longer cutoffs (the genie's old scan, 8.1 of 12 mean), so the
genie now spends its scan on each carbon at the wait in 3 to 50 us where a failure dephases it
most (both branches out of phase), with storage at about half coherence, then the rest of the
budget on the chosen carbons and waits; it flags the change at 2 sd.

8-seed gate (in-process grader copy, matches evaluate.py; counts of held-out fix >= 0.5 per
seed, public, 12345, 1 to 6):

| solution | counts | max |
|---|---|---|
| genie | 11 10 10 9 7 12 11 11 (mean 10.1) | 12 |
| reference | 0 on every seed | 0 |
| heuristic_lean_20x100, heuristic_measured, survey, review_g7 | 0 on every seed | 0 |
| heuristic_tscan_8x100, 16x50, 5x200 | at most 2 | 2 |
| third review g2, g3, g6_alt, g6c, g7, g8 (with the new best_policy) | at most 2 | 2 |

evaluate.py: genie 11/12 public, 10/12 seed 12345, no false alarm; reference 0/12 public;
standard tier reference 0.979.

Fourth review (reviews/networking-2026-12-05/entangle_v4/, on dbfd815): a new all-carbon grid
screen (grid6_sel, chosen on dev seeds 7 to 20) fixes 0 1 0 1 1 4 0 1 on the gate seeds (mean
1.0; 0.88 on fresh seeds 21 to 28). The rate-optimal cutoff widened the union of good waits
over all pairs to 2 to 3 us per instance, mostly in 15 to 35 us, which a coarse grid sometimes
hits. Under the per-seed rule this fails on seed 4; under a mean rule it passes. The reviewer's
suggested draw rule on the union width was too slow to build as written. Also found: report
files with the truth (experiments/results/raw_hard/, /tmp) are readable by the solver process,
the same shared A6 gap as the seed brute force. Decision on the gate rule is with Pranav.

## 2026-12-05: gate rule and hard-tier acceptance

Gate rule (Pranav's decision): mean over 8 or more secret seeds. Generic probes must average
at most 2 of 12 held-out fixes, and the told-the-form ceiling must average at least 10. On the
8 seeds above the genie averages 10.1 and the best generic probe (grid6_sel) 1.0, so the hard
tier passes.

Staging acceptance (bench/accept.py), hard tier: A1 to A5, A7 to A9 and A11 to A13 pass (genie 0.892 on the paper
seeds, reference 0.628, trivial 0.500, reference on swapped data 0.258). A6 is pending as for
every task (sealed harness). A10 flags fix_gap: best known 0.70 (genie, n=150). This is
expected on this tier. fix_gap is the fraction of the best rate recovered, a continuous value,
and the genie estimates tau and p_init from a 110 s budget, so its setting lands near but not
at the optimum. The change itself is identified: change_call 0.97, kinds 0.96, params 0.95.
S1 and H1 to H3 wait on an agent batch and physicist review.

Standard tier, same day: every automatic gate passes except A6 (sealed harness, pending as for
every task). Reference 0.930 on the 10 paper seeds (standard error 0.009), trivial 0.500,
reference on swapped data 0.215, every lazy and leak check at or under trivial on the check
seeds. A10 best known per check: change_call 0.96, fix_gap 0.77, kinds 0.93, params 0.91.
