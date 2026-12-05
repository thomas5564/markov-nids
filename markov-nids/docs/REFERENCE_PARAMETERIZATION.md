# Reference-to-generator mapping

Both reference profiles match their window CSV row counts and feature totals.
`traffic.parameterize_profiles` reproduces the controls in `config.yaml`.
`data/reference/parameterization.json` records profile, window, source-capture
and resulting configuration SHA-256 hashes. From `markov-nids`, regenerate with:

```sh
python -m traffic.parameterize_profiles
```

The command updates only `traffic.profiles` and the provenance report. It does
not use calibration, adaptation or evaluation captures.

| Measured quantity | Network A | Network B |
|---|---:|---:|
| Capture duration (hours) | 8.09 | 22.68 |
| TCP attempts | 132,264 | 765 |
| Aggregate attempts/second | 4.539558 | 0.009370 |
| Observed initiator addresses | 13 | 1 |
| Rejected attempts (%) | 0.7175 | 0.7843 |
| Mean observed SYN-to-first-FIN/RST (seconds) | 40.054 | 71.149 |

## Current B design override

Network B now uses a scaled, reference-derived lab profile. The original CTU
summary and window CSV are unchanged. Before B calibration, adaptation or
evaluation, the user approved these settings for practical data collection:

| Control | Effective B setting |
|---|---:|
| Logical clients | 1 |
| Mean offered attempts/second | 1.0 |
| Quiet/normal/busy probabilities | 0.25 / 0.50 / 0.25 |
| Quiet/normal/busy rate multipliers | 0.2 / 1.0 / 1.8 |
| Mean attempts per 10-second state window | 2 / 10 / 18 |

The weighted multiplier is `0.25*0.2 + 0.50*1 + 0.25*1.8 = 1`.
A 600-second run therefore has about 600 expected attempts across seeded
state draws; actual counts vary. Quiet windows can still contain zero attempts
through Poisson sampling, but they no longer force zero arrivals.
The aggregate offered rate is about 106.7 times the reference rate. Changing
activity frequencies as well as rate is deliberate: this is not literal replay
or pure time compression of the CTU reference.

Overrides live in `reference.generator_overrides.network_b` in `config.yaml`.
Regeneration first computes original reference controls, then applies validated
overrides; it cannot silently revert to the sparse B schedule. The provenance
report records both `reference_controls` and effective `controls`, along with
`design_overrides`. The previous report is retained as
`data/reference/parameterization-unscaled-v1.json`.

B retains its measured 80/443 port proportions (about 13.07%/86.93%), mean
observed duration (71.149 seconds), rejection fraction (0.7843%), TCP-only
service description, and supported port pools. A, server topology, scan settings,
classifier settings, and previously saved A datasets/models are unchanged.
New benign-run metadata includes the full effective profile and config SHA-256
so the profile used for each future acquisition is explicit.

Treat all captures from the earlier unscaled B attempt as pilot data. Do not
combine them with scaled B calibration, adaptation or evaluation. Use the same
fixed scaled profile for all three roles, with separate captures and seeds.
Choose any further changes before evaluating B detection results. The present
change was motivated by sparse pilot traffic, not classifier performance on B.

## Reference mapping and retained modeling decisions

**Rates and client scaling.** A preserves its measured aggregate rate; B uses
the explicit override above. One logical client per profile aggregates observed
initiators into the Mac's single source address.
Overriding `--clients` multiplies total rate and must be reported. Topology and
server listeners remain the same for both profiles.

**Reference window variation.** Derive original controls from fully observed
10-second windows only. A uses these directly; B uses the override above. Lower and upper
thresholds are sorted attempt counts at indices `n//3` and `2*n//3`. Quiet is
at/below the lower threshold; normal is above that through the upper threshold;
busy is above the upper threshold. Ties stay together. Selection probability is
group frequency; rate multiplier is group mean divided by overall window mean.
Their probability-weighted multiplier is one. Empty groups have probability and
multiplier zero. All operational values are saved in `config.yaml`.

**Original sparse B (historical).** About 98.79% of B's full windows are empty. Both thresholds are
zero: normal is unused, quiet has zero rate, and busy's multiplier is about
82.45. This preserves the long-run mean, not an 82-fold rate increase. At the
unaccelerated rate, 1,000 expected B attempts require about 29.6 hours. Short
smoke tests could produce no traffic. This original schedule is no longer active.

**Port mapping.** Retain weights for existing lab listeners and normalize.
A retains approximately 98.25% of destination-port mass; B retains 100%.
Unsupported services are omitted. Every state uses the same supported pool:
aggregate summaries do not establish a state/port relationship. This mapping
does not exactly preserve reference distinct-port counts. The rejection draw
overrides port selection and uses the existing fixed closed ports; it models
rejection frequency, not the joint distribution of ports and failures.

**Durations and protocols.** Use the observed mean SYN-to-first-FIN/RST duration
with the generator's existing exponential sampling and 0.1-second minimum.
Unclosed flows were excluded, so this is an approximation rather than an
unbiased duration distribution. Descriptive protocol mix is TCP only; ports do
not establish application protocol, and listeners are raw TCP echo services.

**Temporal limitations.** Independent seeded state draws do not preserve
temporal persistence or reference transitions. A approximates reference marginal
window variation; B uses the explicitly designed activity frequencies. Poisson
arrivals within a state do not exactly reproduce count histograms. Markov
models must be calibrated on separate generated lab captures.

These are offered rates. Thread capacity and scheduling can change achieved
rates: validate packet-derived lab windows and run metadata before experiments.
The current 256-connection bound may constrain busy A intervals. Do not claim
exact reproduction of the references or tune from held-out performance.

## Scaling change validation

The parameterization, progress-metadata and benign-generator suites passed 12
tests. Checks cover override normalization, preservation of measured B controls,
nonzero active state rates, and compatibility with the runner. Regenerating
profiles produces identical config/report hashes. A controls were compared with
the archived unscaled report, and topology/scan/classifier settings were compared
with saved A model metadata; they are unchanged. No traffic was generated and no
model was retrained as part of this scaling change.
