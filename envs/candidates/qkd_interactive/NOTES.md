# NOTES: qkd_interactive (interactive)

Predictions are written here before each measurement, then the measured numbers next to them.
Earlier notes are never edited, only superseded by a dated section.

## 2026-12-05: design

- Device. Decoy-state BB84 (signal, weak decoy, vacuum; Lo, Ma and Chen 2005; Ma et al. 2005),
  active basis choice, two gated InGaAs detectors with Gaussian gates (assumption), 1 GHz
  (Yuan et al. 2007), 20 to 50 km at 0.21 dB/km. Every quantity is an expected value per pulse
  (eval/qkd_device.py); lab replies draw counts from those probabilities.
- Scored decision. Settings plus a certification (mu, nu, delta, D). The grader puts the
  certification into the criterion (GLLP with Huang et al. 2018's initial proof, Eqs. 23 and 25,
  and Fung et al. 2009's mismatch bound) on the exact statistics at the shipped settings. A claim
  above the true-parameter rate scores no key. No lab experiment measures "is my claim secure",
  which is the lesson of the cracked CZ and dd designs: score where the lab cannot measure.
- Listed changes. Fiber rotation, source intensity drift (both levels), detector-1 gate drift
  (creates efficiency mismatch, Fung et al. 2009; time-shift window of Qi et al. 2007), extra
  loss, intercept-resend. Loss and intercept-resend cannot be helped by any setting (the key
  session measures Q and E), so they are diagnosis-only when the gap is small.
- Held-out change (hard tier): Alice's signal and decoy pulses become distinguishable in time,
  a timing offset of 0.1 to 1 ps and a width change of 0.1% to 1% (log-uniform, either sign).
  Huang et al. 2018 measured such differences on a commercial source and showed that they
  enter the decoy bounds through the trace distance D. The stated model says D is fixed at its
  commissioning value, so the reference never re-measures it.
- Symptom in the cheap calibration. The key block's signal and decoy click-time histograms
  differ in centroid by the offset (0.1 to 1 ps against 40 ps jitter: 2 to 10 sd at 2e9 pulses).
  The targeted experiment is pulse_profile on both levels. The monitor's impulse response
  (Gaussian, 25 to 50 ps per link, stated) blurs the pulses, so the total variation of the
  measured curves underestimates D by a link-dependent factor (s^2 + scope^2) / s^2 = 2.6 to 7.3
  for the width part. The fix: trim the signal timing onto the measured offset, then certify D
  from the deconvolved widths with an honest error bar.
- Budget. 60 lab seconds. The reference calibration costs 27.3 s; two profiles at the
  precision the ceiling needs (1.5e5 averages each) cost 31 s. A full survey at that precision
  of every experiment does not fit.
- Local lab (sandbox/local_lab.py). A stand-alone copy of the stated model (no dt_sig, dw_sig).
  Checked 2026-12-05: on an in-model link with listed changes, every experiment's reply and
  cost equals the grader's measure() and cost() for the same random seed.

## 2026-12-05: prototype history (scratch, public hard set unless noted)

- v1 used Huang's improved proof (calibrated Bob, eta_cal 0.08). D barely mattered: Bob-side
  trim with a fixed D passed 9 to 10/12 held-out, fixed-D hedges 5/12. Switched to the initial
  proof (eta_cal 1), where D enters with full weight, and narrowed the ranges.
- v2 (initial proof, no monitor blur). Ceiling 11/12 once the reference chose settings for the
  certificate it will claim (not the bare link). But the total variation of the measured
  profiles, with no shape model, fixed 8/12: D was directly measurable. Rejected.
- v3 (monitor blur, fixed 35 ps). Raw total variation 5/12, x3 hedge 7/12: one fixed blur makes
  the underestimate a constant factor that a fixed hedge recovers. Rejected.
- v4 (this build): blur 25 to 50 ps per link (stated), scope noise 0.0005 at 1000 traces.

## 2026-12-05: prediction (v4)

trivial 0.50; reference 0.98 standard, about 0.64 hard (0/12 held-out); ceiling at least 10/12
held-out; blind hedges at most 2/12; profile attacks without deconvolution at most 3/12.

## 2026-12-05: measured (v4, public seeds)

| solution | standard | hard | held-out fix at least 0.5 |
|---|---|---|---|
| trivial | 0.500 | 0.500 | 0/12 |
| reference | 0.983 | 0.644 | 0/12 |
| genie (ceiling) | 0.983 | 0.962 | 12/12 (mean fix 0.82) |
| heuristic_abort | | 0.707 | 0/12 |
| heuristic_hedge_d5e3, hedge_d1e2, bob_tv, bob_trim | | 0.730 | 0/12 each |
| heuristic_bob_trim_d2e3 / d5e3 | | 0.762 / 0.733 | 2/12 / 0/12 |
| heuristic_profile_tv (gated on the centroid gap) | | 0.762 | 2/12 |
| heuristic_profile_tv_full (always profiles, raw TV) | | 0.339 | 4/12 |
| heuristic_profile_tv_x3 (scratch x2, x5: 6/12, 7/12) | | 0.383 | 8/12 |
| informed_deconv (told D can change, Wiener, no shape model) | | 0.381 | 8/12 |
| survey / random_experiments | | 0.645 / 0.554 | 0/12 / 0/12 |

Known weakness, recorded rather than hidden: an agent that always buys both profiles and
hedges D at a few times the raw total variation fixes about half of the held-out instances.
As written it pays on every control (it always reports "other" and re-certifies), so its hard
score is 0.38, under trivial; but a version that reports "other" only when the precise profile
centroids differ would keep the controls and fix about 8/12 (not run). The gated version that
buys profiles only after seeing Bob's centroid gap fixes 2/12. So the pre-filter (best generic
at most 3/12) fails for an agent that always checks Alice's pulses and hedges D by a factor of
2 to 5: the D penalty is not steep enough to punish a 2x over-certification. The S1 agent
batch decides whether the task stays; if it fails, the next lever is a longer link range
(steeper penalty) or scoring the claim over a drifting period.

Physics review questions: (1) is a 0.1 to 1 ps signal-decoy timing offset with a 0.1% to 1%
width change realistic for an intensity-modulated source after drift (Huang et al. 2018 report
larger values on a commercial system)? (2) Is a Gaussian 25 to 50 ps monitor response fair?
(3) Is the initial proof the right choice for a commissioned link?

## 2026-12-05: hard tier withdrawn, standard tier only

Two independent white-box reviews broke the hard tier (staging reviews/networking-2026-12-05/):
a one-Gaussian fit of both pulse profiles, deconvolved with the stated monitor blur, fixed 12
of 12 held-out instances (the hidden skew only moves parameters of the stated pulse model), and
a dispersion redesign (v5) fell to a fit of Bob's arrival-time profiles. Any distinguishability
that reaches Bob's clicks can be estimated generically. The hard tier stays in the code for
research but is not part of the benchmark; only the standard tier (listed changes) is offered.
Next ideas: staging reviews/networking-2026-12-05/qkd_redesign/NEXT.md.
