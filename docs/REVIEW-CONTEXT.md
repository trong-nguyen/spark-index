# One contract map for code review and testing

**Goal** — From a diff, find the features and behavioral contracts a reviewer must understand and the tests that enforce them. From a feature, find its implementations, consumers, changes and tests across compatible releases. Treat 99% as a proposed acceptance target. Review-context recall is currently unmeasured.

A contract is a checkable expectation under stated conditions. For example, decimal aggregation with native execution enabled should follow the supported Spark release's overflow rules. A reviewer needs the rule, exceptions and relevant code. A test needs the same rule, inputs and expected outcome. If no test enforces a rule, surface the gap.

## Combine three evidence sources

| Source | What to build | What it establishes |
|---|---|---|
| Static analysis | Use [Meta Glean's fact model](https://glean.software/docs/introduction/) and [incremental ownership](https://glean.software/docs/implementation/incrementality/) as design references. Resolve compiler symbols against pinned artifacts. Add explicit bridges for JNI, Substrait, plugin registration and flags. | Potential impact paths. Record unresolved dispatch and missing build variants. |
| Differential execution | Replay identical inputs on baseline and candidate stacks. Generate cases using [SparkFuzz, DBTest 2020](https://ir.cwi.nl/pub/30222) and [Velox fuzzers](https://facebookincubator.github.io/velox/develop/testing/fuzzer.html). Adapt [APOLLO, VLDB 2020](https://faculty.cc.gatech.edu/~jarulraj/papers/2020.apollo.vldb.pdf) for performance comparison, minimization and bisection. | Observed differences for executed scenarios. SparkFuzz compared engines. APOLLO compared versions and found ten performance regressions in SQLite and PostgreSQL. Neither establishes Spark review completeness. |
| Human intent | Mine work items, specifications, release notes, PR discussions and incident reports for shared feature IDs, intended behavior and cross-repository changes. Preserve exact citations and conflicting accounts. | Why a contract exists and which scenarios matter. Treat inferred links as hypotheses until corroborated. |

Record the release manifest, artifact and line or symbol, evidence source, configuration, observation time and verification status on each relationship. Keep predicted, observed and human-confirmed claims distinct. Glean and Velox links above are project documentation. The proposed integration remains future work.

## Coverage and cost matrix

Read across a row to choose complementary methods. **E** supplies evidence for that dimension, **R** ranks existing candidates, **–** means no direct support. These are proposed roles, not measured coverage percentages.

| Coverage dimension | Glean + compilers | Work items + specs | Runtime traces | SparkFuzz / Velox | APOLLO-style replay | Meta / Google ML |
|---|---|---|---|---|---|---|
| Changed symbols, callers and downstream consumers | E | – | E | – | – | R |
| Feature intent, exceptions and design rationale | – | E | – | – | – | – |
| Cross-repo and language boundaries | E | E | E | – | – | R |
| Executed paths and test-to-code links | – | – | E | – | – | R |
| Output, exception and plan differences | – | – | E | E | – | – |
| Rare input and configuration interactions | – | E | E | E | – | R |
| Performance regressions across revisions | – | – | E | – | E | – |
| Release compatibility | E | E | – | E | E | R |
| Which tests expose a regression | – | – | – | E | E | R |

Static cross-language links require explicit bridges. Release comparisons require a pinned build matrix. Trace evidence requires appropriate instrumentation and paired runs for differences. R outside test selection is a proposed extension using linked tests as pointers to consumers, releases or scenarios. The papers did not validate those review tasks.

| Method | Setup effort | Recurring compute | Dominant cost and control |
|---|---|---|---|
| Glean-style semantic index | High | Medium | Compiler builds and symbol storage. Reuse unchanged artifacts. |
| Work items and specifications | Medium | Low | API access, identity resolution and human verification. Sync deltas. |
| Coverage and tracing | High | Low for imports, high for new runs | Instrumentation and trace storage. Sample normal CI. |
| SparkFuzz / Velox-style testing | Medium | High | Engine executions per seed and configuration. Save minimized failures. |
| APOLLO-style replay | High | Very high | Repeated paired runs and revision builds. Bisect confirmed slowdowns only. |
| Meta boosted trees | Medium | Low | Historical CI labels and CPU training. Reuse features across targets. |
| Google neural test ranking | High | Medium | Dependency analysis, training and high fan-out scoring. Batch by change. |
| Pilot YDF LambdaMART | Low with existing features | Low | CPU ranking within a fixed shortlist. Measure missing candidates first. |

Costs are relative planning estimates for comparable workloads. No generative-agent tokens are required for these algorithms. Measure setup hours separately from CPU-hours, GPU-hours, storage, p95 latency and reviewer minutes per 100 changes. Compare additional critical facts recovered and failures caught at equal budgets.

## What ML can contribute

- **[Meta, Predictive Test Selection](https://arxiv.org/pdf/1810.05286)** used gradient-boosted trees to score change/test pairs from dependency distance, path overlap, churn and past failures. Its deployment halved testing infrastructure cost while retaining over 95% of individual failures and over 99.9% of faulty changes. Use this as the first supervised baseline once reliable CI labels exist.
- **[Google, Regression Test Selection at Scale](https://storage.googleapis.com/gweb-research2023-media/pubtools/1048985.pdf)** studied neural ranking for widely shared libraries. Across ten libraries averaging 220,000 tests, a 2,000-test budget caught regressions for 40% of failing commits. Try this for high fan-out changes after measuring the tree baseline. The studies used different budgets and populations, so their percentages cannot rank the methods.
- **[Pilot YDF experiment](EVALUATION.md)** used Google's open-source implementation of LambdaMART to order candidate files using edit history. It predicts edited files, a different task from predicting failing tests. Train a separate review ranker on independently judged facts. Always surface critical invariants and unresolved dependencies even when their model scores are low.

For example, a decimal change might lead through a compiler reference to a Gluten consumer. A work item explains overflow semantics, a trace confirms native execution, and a generated boundary input exposes a mismatch. ML can prioritize that consumer's tests on the next change. Only the evidence and independent review establish whether the brief was complete.

## Define an absolute baseline within a bounded scope

1. Choose one release-compatible Spark → Gluten → Velox stack and one feature family. Freeze the revisions, flags, datasets, scenarios, seeds, observation rules and review budget before scoring.
2. For each change, have two reviewers independently list required facts and critical invariants, then adjudicate disagreements. Include unedited consumers. Ground each fact in a verifiable source. Include changes with no downstream impact to detect overprediction.
3. Run **every scenario in this bounded corpus** against both builds independently of the index's recommendations. Repeat baseline against itself to quantify noise. Compare normalized results, exceptions, plans and performance separately. Minimize differences and classify expected changes, regressions and noise. A plan change alone is not a correctness failure.
4. Freeze the combined answer key. Use real historical regressions and controlled mutations, reporting each separately. Hide downstream fixes, future work items, labels and experiment outcomes from prediction. Hold out entire related change families across forks and releases.

Exhaustive execution establishes a reference for the declared scenarios only. Expert review covers context execution cannot reveal. Unknown or disputed evidence stays visible. Track unassessable cases separately and withhold a pass when critical evidence is missing.

## Score the actual review brief

Use a fixed budget, initially 20 cited pointers per change. A hit requires a correct release-specific citation that explains the relevant contract or dependency. Deduplicate equivalent facts. Report the initial brief and subsequent agent exploration separately, including additional time and tokens.

| Measure | Proposed gate |
|---|---|
| Context recall | ≥99% of required facts recovered, averaged per change |
| Context precision | ≥99% of returned claims relevant and supported, averaged per change |
| Critical context | Zero missed critical facts in the locked benchmark. Publish every miss. |
| Test selection | Report missed failing changes, scenario recall and compute saved against full replay. Keep full CI until independently validated. |

Publish sample counts, uncertainty intervals clustered by change family, and results by release, feature, repository boundary and risk level. Track the fraction of reviews with **all** required facts. A high average can conceal a catastrophic miss. Do not claim 99% from a small sample or from edited-file recall.

## Implementation sequence

1. Build the locked benchmark first. Score current lexical search and direct graph links on identical cases. Measure feature-to-code lookup separately with reviewed spans.
2. Add resolved static paths, then human-intent links, then prior experimental evidence. Measure the incremental gain and cost of each. Check whether missing facts ever entered the candidate set before tuning ranking.
3. Prioritize rare combinations using prior incidents, boundary values and pairwise configuration coverage. Use mutation survivors to find weak scenarios. Grow the development corpus and reserve a fresh holdout for each major iteration.
4. Rank evidence and tests using [Meta's Predictive Test Selection](https://arxiv.org/abs/1810.05286) and [Google's Regression Test Selection at Scale](https://research.google/pubs/regression-test-selection-at-scale-2/) as methodological references. Validate on unseen changes. Return a short brief with affected contracts, evidence paths, executable tests and unresolved questions.

See [dataset onboarding](DATASETS.md) and [validation safeguards](VALIDATION.md).
