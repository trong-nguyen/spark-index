# Experiment record

Copy once per proposed change. Fill the first section before observing outcomes.

## Before running

- ID, owner, decision and linked issue
- Baseline Git SHA, candidate SHA and single changed factor
- Hypothesis, primary metric, direction and minimum practical gain
- Critical cohorts, non-regression limits and hard stops
- Immutable evaluation pack ID, digest and time cutoffs
- Inclusion, exclusion, retry and flake rules
- Budget, mandatory targets, baseline methods and seed
- Host profile, toolchain, cache state, worker count and load
- Command, artifact directory, rollback command and reviewer

## After running

| Measure | Baseline | Candidate | Paired delta and interval | Decision |
|---|---:|---:|---:|---|
| Eligible / all | | | | |
| Primary quality metric | | | | |
| Worst required slice | | | | |
| Critical misses | | | | |
| Cost and p95 latency | | | | |
| Freshness and fallback rate | | | | |

- Raw outcome and manifest digests
- Gains, losses, ties and newly excluded cases
- Known limitations and owner review
- Keep, revert or continue in shadow, with reason
- Regression fixtures added and next unseen evaluation window
