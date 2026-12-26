# Evaluation protocol

## What was measured

The pilot operates on the default-branch commits returned by Git at bootstrap, frozen in sources.json. The five projects are public and independently versioned. All comparisons use local CPU execution on Windows, Python 3.12 and SQLite FTS5. Timings are observed wall times, not service guarantees. "Cold" means a new SQLite index, not a cold OS disk cache. A supported path may be a source file, test, schema, configuration or documentation. The tracked path count includes many unsupported assets.

- 54,302 tracked paths. 27,779 supported paths recorded. Of those, five oversize or binary payloads were skipped and 1,229 yielded a partial syntax tree. Block search can still find terms in partial parses.
- 306,681 extracted declarations and 202,978 text blocks. The first build took 30.935 s. An unchanged refresh took 1.161 s and reparsed zero files.
- 35 hand-selected concepts and 49 landmarks are a smoke set. Successful round trips test consistency, not semantic precision.
- 2,400 automatic keys are configuration names, SQL names and Delta table-feature literals. They are not 2,400 independently verified product features. Source rules are case sensitive and intentionally narrow.
- For the separate syntax reuse experiment, six real revisions of each repository supplied 159,747 file occurrences. 26,748 distinct blob/language pairs were parsed. The 83.26% duplicate fraction is specific to these histories. A cache of fingerprints does not accelerate the primary SQLite builder automatically.
- The history view samples the last 400 first-parent commits per repository and only associates lines that still exist. A surviving line can identify a maintenance edit. A feature introduced earlier may have no historical hit.

## Learning experiment

[Meta Glean](https://glean.software/docs/implementation/incrementality/) motivates ownership-based retraction. The SQLite index owns chunks and symbols by file. It does not run Glean, its compiler indexers, or its complete derivation engine.

[Google's regression test selection work](https://research.google/pubs/regression-test-selection-at-scale-4/) motivates a candidate generator followed by supervised ranking. This PoC has no production hybrid call graph and no failure labels. [Google YDF](https://github.com/google/yggdrasil-decision-forests) runs LambdaMART at NDCG@5 as an actual comparison. It is not the proprietary Google regression model.

For each repository:

1. Read 400 first-parent changes. Remove bracketed metadata, issue IDs and PR suffixes from title queries.
2. Hold out the newest 120. Build the candidate vocabulary from the repository **before** that window. Training rows share that cutoff snapshot. This can make the training representation retrospective. No held-out changes are used in the fixed ranker's priors.
3. For the source task, use the title to find edited code paths. For the test task, use only edited production path stems and previous co-change counts to find edited test files. Filename conventions approximate test identity. They do not always match build targets.
4. Exclude changes with no existing indexed target, empty input or more than 60 paths. Code evaluation kept 452/600 and test evaluation kept 337/600. New-only files and changes without test edits are among the excluded cases. This is conditional performance.
5. Combine TF-IDF similarities from paths, filename stems, character n-grams, contents and declaration names with historical counts. Sum reciprocal ranks using 1/(10 + zero-based rank) for positive values. Retain 40 candidates. All methods are compared within that shortlist, including the individual signals.
6. Train 70 small boosted trees per task on 946 eligible code queries and 780 eligible test queries. Exclude the path ordering column from training. Export numeric trees, then verify scores against the fitted model to absolute tolerance 1e-9. The optional Google fit uses the same features grouped by query. The portable model was selected after this comparison. A new independent evaluation would be needed for an unbiased deployment estimate.

| Held-out outcome | Fusion | Google YDF | Portable boosted trees |
|---|---:|---:|---:|
| Code hit@5 | 206/452 | 269/452 | 272/452 |
| Test-file hit@5 | 233/337 | 248/337 | 250/337 |
| Code mean recall@5 | 28.23% | 38.52% | 40.34% |
| Test-file mean recall@5 | 52.42% | 57.58% | 57.65% |

Hit@5 credits a query if any eligible target appears in the first five. Recall@5 averages the fraction of targets found for each query. Edited files are proxy labels. Neither measure estimates failure detection, all impacted files, or safe test skipping. No significance claim is made for small differences between learned methods.

## Shadow execution

Two separate runs traverse the same 120 consecutive first-parent updates per repository. Each step advances all five roots by one commit. This groups revisions by ordinal position, not calendar time or compatibility. The interval is a pacing parameter, excluded from incremental compute latency. Run from fresh labels or a separate checkout.

    python -m spark_index.evaluation.flight --steps 120 --interval 235 --label fleet
    python -m spark_index.evaluation.shadow --steps 120 --interval 216 --label walk
    python -m spark_index.app.status

Use the project virtual environment. The first run checks incremental indexing. The second scores each change using the previous snapshot and all older history in the window, then maps removed and added hunks and checks both sides against registry and catalog spans. It uses the fixed learned weights but refreshes historical priors and vocabulary. It is an additional diagnostic on the same commits, not an independent holdout. Nearby snapshots can produce different eligibility counts.

The final digest covers repository pins, file metadata, symbol coordinates and text block contents in canonical order. It excludes physical SQLite row IDs, derived models and query timings. Matching the cold digest proves final logical consistency for this experiment. It cannot prove every intermediate state or every binding correct. The full per-change review JSON remains in .cache/walk. The status script only writes flight-results.json when both independent 120-step comparisons match. No external rollout, upstream build or test execution occurs.

## Paired update experiment

[Manifest discovery](../reports/pilot/inventory-results.json) compared 600 local Git tree transitions. Every supported path/blob/language mapping matched full enumeration. Median discovery fell from 205.545 to 97.703 ms. The delta path was faster for 535/600 transitions.

[Whole core update](../reports/pilot/update-results.json) starts two identical copies of the older database, advances each through the same 120 five-project batches and alternates execution order. File, symbol, block and issue counts plus extraction/deletion counts match at every step. Canonical core digests match between arms every 30 steps and the final delta digest equals the cold head build. Median time fell from 1.875 to 1.502 s, p95 from 2.355 to 1.944 s. Delta was faster on 119 of 120 batches. Mean candidate minus baseline was −0.365 s with a descriptive 95% block interval of −0.382 to −0.348 s. A negative time difference favors delta. These measurements include Git discovery, parsing, SQLite mutations and count checks. They exclude secondary catalog generation, training and serving. Local cache effects, concurrent activity and correlated source changes limit extrapolation.

Use `python -m spark_index.indexing.indexer` --delta or the manifest option in ONBOARDING.md after a clean verified baseline. Keep full discovery as the default and reconciliation path.
