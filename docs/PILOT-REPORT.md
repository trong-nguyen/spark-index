# Spark Index • Public pilot report

**Decision: keep as an advisory review and discovery tool.** Continue normal CI. The index is reproducible on the tested history, but most changes lack direct feature mappings and test edits are not confirmed regressions.

[Start the dashboard](../README.md) · [Onboard other projects](ONBOARDING.md) · [Benchmark and gate changes](VALIDATION.md) · [Scale architecture](SCALE.md) · [Experiment record](EXPERIMENT.md)

## Experiment

Five public default-branch heads were [pinned](../config/pilot/sources.json) at the start on 2026-12-23. Each repository contributed 400 first-parent changes. No internal forks or private artifacts were used. No production job was submitted or suppressed. The local, paced index replay ran for 28,202 seconds, about 7 h 50 min, within the eight-hour work window. The separate review replay advanced through the same 600 changes using the preceding source snapshot for predictions.

| Check | Evidence |
|---|---|
| [Core build](../reports/pilot/cold.json) | 27,779 paths, 306,681 syntax declarations and 202,978 blocks in 30.935 seconds. Five excluded payloads and 1,229 partial parses |
| [Flight](../reports/pilot/flight-results.json) | 120 batches × 5 repositories. Both final canonical digests matched a separate cold build. Median incremental 1.903 s, p95 2.424 s across five projects |
| [Paired optimization](../reports/pilot/update-results.json) | Core median 1.875 → 1.502 s, faster in 119/120 comparisons. Semantic consistency checked at 30-step intervals and against a clean final build |
| [Source evidence](../reports/pilot/registry-results.json) | 2,400 automatic keys plus 35 hand-defined concepts. 4,031 automatic links checked in both directions |
| [History](../reports/pilot/intent-results.json) | 44,702 ranges and 790,444 surviving lines linked to 1,751 changes |
| [Reuse](../reports/pilot/reuse-results.json) | 30 related snapshots, 159,747 occurrences and 26,748 distinct content/language pairs. Five actual projects |
| [UI smoke test](../spark_index/evaluation/ui_check.py) | Verified both lookup directions, ranked suggestions, issue history and a hit and miss in headless Edge. 17 automated unit and corpus checks passed separately |

## Ranking

| Population | Baseline top-five hits | Portable boosted ranker | Google YDF LambdaMART |
|---|---:|---:|---:|
| Fixed snapshot, title → edited code | 206/452 | 272/452 | 269/452 |
| Fixed snapshot, source → edited tests | 233/337 | 250/337 | 248/337 |
| Rolling pre-change snapshot, title → edited code | 231/465 | 304/465 | Not run |
| Rolling pre-change snapshot, source → edited tests | 261/362 | 273/362 | Not run |

The baseline combines lexical, character, symbol and history signals using reciprocal rank fusion. The [fixed comparison](../reports/pilot/paired.json) gives a +14.60 percentage-point source delta and +5.04 point test-file delta. The two experiments use the same historical window with different file populations and priors. They are not independent validation. Read [eligibility and measurement details](EVALUATION.md).

**Review gaps.** Only 93/600 changes overlapped direct catalog or registry spans. Fifteen had cross-project candidates, not proven deployed impact. Of 10,291 changed path occurrences, 4,089 were classified as tests and 6,060 non-test occurrences had no direct link. The [owner review queue](../reports/pilot/REVIEW-QUEUE.md) prioritizes 25 unmapped paths. The saved [examples](../reports/pilot/examples.json) include a Spark regex hit and a Parquet miss.

## Next gate

1. Assign independent owners to label features, source ranges and required suites, starting with Gluten and Velox. Use the existing benchmark for development after inspecting misses.
2. Pin a compatible integration and record the artifacts actually loaded. Validate source mappings across Substrait, JNI and backend registrations with native vs fallback controls.
3. Run broad CI independently on a sampled cohort. Compare actual failure recall and cost on a fresh time window using the [validation protocol](VALIDATION.md). Require a reviewed decision before any test suppression.
