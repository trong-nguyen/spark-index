# Validation and release gates

## Start with the decision, then choose the evidence

There are four independent claims. A better result on one cannot substitute for another.

| Claim | Reference | Unit | Primary measure |
|---|---|---|---|
| The incremental index is correct | Clean rebuild of identical snapshot | Fact, support and source span | Missing and extra records, also stale query results |
| Reviewers can discover impact | Owner-adjudicated feature and dependency cases | Query, feature, changed span and project | Feature recall at a fixed review depth, critical misses, evidence accuracy |
| Suggested suites detect regressions | Independently executed, adjudicated test outcomes | Breaking change and failing target | Change recall and failing-test recall at a fixed budget |
| The system scales economically | Replayed production-shaped load on specified workers | Change or query | End-to-end p95, CPU-hours, storage and update lag at equal correctness |

The public PoC has real source and co-edit measurements, structural tests and two shadow replays. It has **no labelled production regressions**, compiler-resolved fleet graph or observed CI savings. The synthetic CI example tests arithmetic only.

## What the primary papers contribute

**Meta.** [Machalica et al., Predictive Test Selection, §§III–V](https://arxiv.org/pdf/1810.05286) evaluate missed failures separately from missed breaking changes. Their temporal evaluation reserves a recent week. Their independent learning runs execute the dependent test population for sampled changes, which lets them measure what a selector would miss. [Meta's implementation report](https://engineering.fb.com/2018/11/21/developer-tools/predictive-test-selection/) describes retries for noisy failures and boosted trees. Borrow the evaluation design. Their published operating point is not a target we can claim from edited test paths.

**Google.** [Mehnaz et al., Regression Test Selection at Scale, §§IV–V](https://storage.googleapis.com/gweb-research2023-media/pubtools/1048985.pdf) treat test selection as ranking, report the fraction of breaking commits caught at a given K, separate time windows 70/15/15, and compare with random and shared-API rankings. They focus on high fan-out libraries. Our YDF comparison uses Google's open-source implementation of LambdaMART. It is a separate algorithm from that paper's learned model.

**Code intelligence.** [Meta Glean incrementality](https://glean.software/docs/implementation/incrementality/) informs fact ownership. File-level retraction is only the first step. For compiled facts, test shared ownership and deleted dependencies as described below.

## A. Create immutable evaluation packs

Freeze the data independently of the candidate system. A pack includes:

- A unique ID, ordered change list, base and head per repo, integration bindings, dependency and CI manifests, source profiles and access scope.
- Actual prediction timestamps, raw request text, changed path and hunk records, owner annotations, expected line spans, test IDs, relevant labels and the time each label became available.
- The eligible universe before ranking, excluded cases with reasons, prior execution costs, actual cost measurements and result classification. Include new files, deletions, no-impact cases and unresolvable cases.
- Tool commit, candidate policy, parser versions, model digest, seeds, machine class, cache conditions, concurrency, raw outputs and rules for when to promote or roll back.

Keep an immutable version of each pack. Hash the entire pack including labels. Different systems must get **the identical input**. Changes in coverage or eligibility are separate experiments. Report both the common population and new or lost queries. Maintain hidden future packs. Retire a holdout once it influences development.

### Time and leakage

Use a fleet-wide event-time cutoff. First 70% for fitting, next 15% for thresholds and budgets, final 15% sealed. Supplement with weekly rolling-origin runs as in the Meta-style recent-window evaluation. Fit vocabulary, co-change counts, aliases, latency priors and cost estimates only with available evidence at each prediction point. Keep sibling PRs, equivalent patches, internal cherry-picks and upstream backports together, or purge overlaps at boundaries. Hold out an entire fork or backend for transfer evaluation.

The current public pilot used 280 older and 120 newer changes per repository, with head-relative file populations for the fixed benchmark. It predates a sealed three-way validation policy. The rolling journal is a second perspective on the same changes. Neither is a fresh independent confirmation.

## B. Measure indexing and bidirectional search

1. **Independent reference.** Have two maintainers label expected contracts, affected repositories, source spans, required tests and an acceptable reason chain. Ask them to work independently before seeing rankings. Resolve disagreements with an owner. Preserve uncertain cases. Sample exact identifiers, descriptive queries, legacy names, configs, JNI, generated code, schema evolution, fallback and unrelated changes. Include negative pairs where names coincide across incompatible versions.
2. **Forward.** Measure correct source file and declaration at ranks 1, 5 and 10. Score an exact pinned file plus an overlapping adjudicated declaration separately from an approximate filename hit. For source ranges record overlap relative to the union of predicted and reference lines. Returning a whole file should receive little credit.
3. **Reverse.** Submit changed base and head spans separately. Score contract precision and recall, first correct reason rank, affected-project recall and false unaffected conclusions. Validate every edge and SHA in sampled explanation paths. A valid permalink verifies a location, not the feature meaning.
4. **Unknowns.** Report abstention rate, answer accuracy conditional on answering, and end-to-end recall including missed mappings. Report edits to tests, docs, ignored assets and production code separately. Audit at least one sample of paths that the system could not map.
5. **Structural gate.** Vary concurrency, event order and reruns. Cover moved files, shared headers, profile changes, ambiguous symbols, graph cycles, lost events, deleted suites, rebase and rollback. Compare the live snapshot with a clean build at the same pins. Require zero unexplained deltas in canonical facts, query results and active permissions. Implementation today verifies final core facts, not all downstream views.
6. **Human utility.** For matched PRs, randomize whether reviewers see the tool first. Measure time to first correct downstream identification, missed critical dependencies, false leads and reviewer corrections. Separate subjective helpfulness from correctness.

The current 35 curated examples and registration round trips are consistency tests. Do not use mappings authored by the system as its own semantic gold labels.

## C. Establish CI ground truth before selecting fewer tests

Run the selector silently alongside existing CI. Sample changes independently of predictions using a stable, predeclared hash of the change group and evaluation seed. Start with broad dependent runs on a random sample sized for useful confidence. Oversample high-risk cohorts for diagnosis, retaining inclusion probabilities. Report strata separately or weight estimates by inverse inclusion probability. The bundled calculator assumes equal sampling probability.

For each sampled change:

1. Compute a conservative dependent-test universe using native build rules and reverse dependencies. Execute all those targets, including targets the selector would omit. Separately run wider integration and cross-project controls to discover missing edges in the conservative universe itself.
2. Capture effective flags, loaded artifacts and execution path. Confirm that a supposed native test actually runs natively. Record zero-test jobs, unavailable infrastructure and cancellations separately.
3. Retry failures under a predefined policy on the same head and matched base, for example two independent retries on each. Collect scheduler and environment failures. A stable head failure with passing base is a regression candidate for adjudication. Repeated nondeterminism, pre-existing breakage and incomplete attempts are unresolved. Keep their frequency and a pessimistic sensitivity estimate. Never treat an unexecuted target as passing.
4. Record the actual selections made before the outcomes were known. Require a complete adjudicated population for the primary calculator. Count rejected or unresolved samples outside the calculator and include their selection bias in the report.
5. Test high-severity fixes with historical pre-fix reproduction and post-fix verification. Report separately whether the original suite already contained the detector. A test newly added by the fixing PR cannot count as a predicted pre-existing detector.

### Metrics

For each change i, let U be the independently established target universe, F its confirmed regressions and S the selected subset.

- **Change recall / Catch@K** = breaking changes with at least one selected failure divided by all breaking changes.
- **Test recall** = sum of |S intersect F| divided by sum of |F|. Missing one failure when another is caught still matters.
- **Selection rate** = sum of |S| divided by sum of |U|. Also report billed CPU-seconds selected divided by billed CPU-seconds in the reference, queue delay, p95 time to first failure and wall time. Account for fixtures, cancellations and retries in the production ledger.
- **Candidate ceiling** = fraction of breaking changes with a failing target inside the pre-ranking shortlist. An upstream retrieval miss cannot be repaired by a ranker.
- **Critical misses** = explicit change IDs and missing mandatory or high-consequence failures. Never average them away. If no breaking changes occur, recall is undefined.

Evaluate K = 1, 5, 10, 25, 50 and suitable percentiles for large suites. Also compare at the same CPU-hour and wall-clock budget with minimum mandatory coverage. K is not a compute budget. Plot recall vs cost by repo, fork, language, artifact boundary, low/high fan-out, rare feature, new test and failure severity.

## D. Baselines and attribution

Run these on the same frozen cases and score at equal cost:

| ID | System | Question |
|---|---|---|
| B0 | All dependent targets plus sampled broader controls | How many failures are observable at all? |
| B1 | Existing CI / repository-native module selection | Does the proposal beat current practice? |
| B2 | Multiple seeded random rankings | How much of the result is chance? |
| B3 | Shared API count, file similarity and past co-change as separate rankings | Is a simple relationship sufficient? |
| B4 | Reciprocal rank fusion over the same candidate set | What does supervision add? |
| C1 | Portable boosted trees | Does ranking improve over B4? |
| C2 | Google YDF LambdaMART | Does optimizing group ordering help? |
| C3 | Compiler or runtime edges added one type at a time | Is additional analysis worth its cost? |

Only the lexical/history, B4, C1 and C2 proxy comparisons exist today. For every improvement isolate one factor, hold candidate population and budget fixed, rerun the entire evaluation pack, report deltas and rollback any degraded critical slice. For candidate generation changes evaluate both shortlist coverage and final ranking independently.

## E. Executable comparisons

From spark-index after ranking.py:

    $py = '.\.venv\Scripts\python.exe'
    & $py -m spark_index.evaluation.compare
    & $py -m spark_index.evaluation.compare --base .cache/code-outcomes.json --candidate .cache/code-outcomes.json --base-key fusion --candidate-key model
    & $py -m spark_index.evaluation.compare --ci tests/fixtures/ci-example.json -k 2
    & $py -m unittest -v tests.test_compare

Copy original outcome files to an immutable run folder before modifying the ranker. Pass different files to compare.py for subsequent experiments. For two model revisions set both keys to model. The comparator rejects changes to the ordered cases, query, target paths or base snapshot fingerprints. The CI format is demonstrated by [synthetic cases](../tests/fixtures/ci-example.json). Supply a chronologically ordered array of complete sampled runs with identical target IDs for both policies. The example at K=2 improves change recall from 1/2 to 2/2 but raises CPU share from 40% to 70%. It illustrates why cost must be measured. No private outcomes are included.

[Paired results](../reports/pilot/paired.json) use 5,000 deterministic bootstrap draws of contiguous blocks of ten eligible changes within each repository. A positive delta favors the challenger. The intervals are descriptive for this history. They do not account for linked upstream forks, model selection or distribution drift. For production cluster by patch family and time period and pre-register the primary comparison. Use multiple time blocks and report macro and pooled results. With too few independent failures, state that evidence is insufficient. As a rough planning bound, even zero misses among 300 independent breaking changes permits a miss rate near 1% at 95% one-sided confidence. Thousands of independent breaking changes are needed to defend a 0.1% bound. Correlation increases the requirement.

## F. Change contract and release policy

Every change must reference a baseline, hypothesis, fixed evaluation pack, candidate commit, hardware, measured result, uncertainty, per-slice regressions, reviewer and rollback step. Use [the experiment template](EXPERIMENT.md). Separate changes to test labels from changes to ranking. A maintenance improvement may target cost or reproducibility alone, with a declared quality non-regression gate.

- **Local → shadow.** No unexplained index deltas, no missing mandatory suites, no access-control leaks. Complete reason paths or explicit abstentions.
- **Shadow → review aid.** Demonstrate a measurable primary gain on a fresh pack with no unacceptable critical-slice loss and reviewer evidence. Continue broad CI.
- **Review aid → limited CI.** Require owner-approved confidence bounds for both recalls, an actual CPU or latency improvement at that recall, independent controls and a rehearsed rollback. Start with a small opt-in cohort. If evidence is insufficient, keep ranking only.
- **Rollback.** Any unauthorized disclosure, critical miss, incomplete dependency universe, stale inputs or failed integrity check restores conservative CI. Preserve events, open a regression fixture and rerun the gate before re-enabling.

The pilot remains advisory. No gate authorizes skipping tests here.
