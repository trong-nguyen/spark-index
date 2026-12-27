# One contract map for code review and testing

**Goal** — From a diff, find the features and behavioral contracts a reviewer must understand and the tests that enforce them. From a feature, find its implementations, consumers, changes and tests across compatible releases. Treat 99% as a proposed acceptance target. Review-context recall is currently unmeasured.

A contract is a checkable expectation under stated conditions. For example, decimal aggregation with native execution enabled should follow the supported Spark release's overflow rules. A reviewer needs the rule, exceptions and relevant code. A test needs the same rule, inputs and expected outcome. If no test enforces a rule, surface the gap.

## Coverage and cost matrix

Four sources feed one inference layer. Start with the question the reviewer cannot answer. Each method below is a design option. See [the worked example](#what-each-method-contributes-to-a-review) for specific outputs.

| Source | Question answered | Main advantage | Blind spot | Setup / compute |
|---|---|---|---|---|
| Static analysis · [Glean](https://glean.software/docs/implementation/incrementality/) and compilers | Which symbols, callers and downstream builds could break? | Finds unexecuted consumers | JNI, reflection and release mismatches need explicit resolution | High / medium |
| Human intent · work items, reviews, incidents | Which contracts, exceptions and related fixes did people identify? | Captures reasoning already done by humans | Recording is inconsistent across teams and releases. Missing links prove nothing. | Medium / low, plus adjudication |
| Runtime · [branch coverage](https://www.jacoco.org/jacoco/trunk/doc/counters.html) and traces | Which test took which branch, including native execution or fallback? | Confirms actual execution | Class loads do not prove branch execution. Execution does not prove an assertion. | Medium / low for imports, high for new runs |
| Differential experiments · [SparkFuzz](https://ir.cwi.nl/pub/30222), [Velox](https://facebookincubator.github.io/velox/develop/testing/fuzzer.html), [APOLLO](https://faculty.cc.gatech.edu/~jarulraj/papers/2020.apollo.vldb.pdf) | Which inputs expose result, exception, plan or timing differences? | Reproducible counterexamples | Both builds may share a defect. Untested combinations remain unknown. | High / high to very high |
| ML inference · [Meta](https://arxiv.org/abs/1810.05286), [Google](https://research.google/pubs/regression-test-selection-at-scale-2/), pilot YDF | Which candidate tests or files should we inspect first? | Concentrates a fixed budget on likely hits | Cannot restore omitted candidates or certify correctness | Medium–high / low–medium |

### Adoption matrix for the eight quality gaps

**P0** protects the validity of measurements. **P1** improves detection and closes the feedback loop. Effort and recurring compute are relative estimates for the first usable slice. The adoption column identifies evidence for the underlying method. A standard or one large deployment does not establish industry-wide adoption of our adaptation.

| Gap | First change to make | Established method and adoption evidence | Setup / compute | Acceptance check |
|---|---|---|---|---|
| P0 · Temporal validity | Join repository SHAs to the actual build manifest, image digest and flags. Record when a fact became available. Reject incompatible revisions and future evidence. | [SLSA resolved dependencies](https://slsa.dev/spec/v1.1/provenance) are specified. Historical release matching is custom. | Low with manifests, high without / low | Swap a dependency revision and inject a future fix. Both must be rejected. Count unmatched builds. |
| P0 · Provenance | Extend the existing origin ledger with source locator, artifact digest, extractor version and run ID. Resolve citations before rendering. | [W3C PROV](https://www.w3.org/TR/prov-dm/) is a standard. Existing SQL tables suffice. | Low / low | Every displayed fact opens its pinned source. Changing a digest invalidates the citation. |
| P0 · Unknowns | Record expected, resolved, ambiguous, unsupported and truncated paths by repository, language and bridge. Distinguish class load, branch hit and checked output. | [Coverage at Google](https://research.google/pubs/code-coverage-at-google/) documents production practice. The bridge inventory is project-specific. | Low for counters, high for new instrumentation / low for imports | Remove a JNI mapping and cap traversal. Both gaps must surface. Report unknowns against a declared inventory. |
| P0 · Marginal contribution | Freeze identical cases. Compare lexical-only, full and full minus each source. Rerun candidate generation for each variant. | [Meta's feature evaluation](https://arxiv.org/pdf/1810.05286) and the [existing paired comparator](../spark_index/evaluation/compare.py) provide a starting point. | Low / medium | Report paired changes in candidate recall, critical misses, precision and cost with intervals. Check cases where two sources duplicate each other. |
| P1 · Behavioral contracts | Turn one reviewed rule into rows of release, flags, input, expected result or error, source and enforcing test. Start with [Spark ANSI overflow](https://spark.apache.org/docs/3.5.8/sql-ref-ansi-compliance.html). | [Parameterized tests](https://docs.pytest.org/en/stable/how-to/parametrize.html) are routine framework functionality. Humans must approve the oracle. | Low for one rule / low–medium | Run values below, at and above the boundary with ANSI on and off. Verify a deliberately wrong expected result fails. Track contracts with no enforcing test. |
| P1 · Negative evidence | Repeat baseline runs. Save changed, unchanged under observed conditions, unexercised and inconclusive separately. Require a reached path and comparable outputs before recording unchanged. | [APOLLO](https://faculty.cc.gatech.edu/~jarulraj/papers/2020.apollo.vldb.pdf) studied differential performance testing. The four states are our proposal. | Medium / high | An identical build should produce no reproducible difference. A forced fallback cannot clear a native path. Count noisy and unexercised cases separately. |
| P1 · Contradictions | Group claims by contract, revision, configuration and input. Preserve both claims, cite each and assign an owner. Distinguish expected versus observed behavior. | [SHACL validation](https://www.w3.org/TR/shacl/) is standardized for RDF. Start with SQL validation rules. Semantic adjudication remains manual. | Low for structured facts / low | Seed conflicting expected outputs in the same scope and different outputs across releases. Flag only the former. Track unresolved critical conflicts and review minutes. |
| P1 · Feedback loop | Turn confirmed reviewer misses and incidents into a minimal reproducer, a graph correction and a permanent regression case. Assign an owner and verify closure. | [Google SRE postmortems](https://sre.google/workbook/postmortem-culture/) document operational practice. [Google mutation testing](https://research.google/pubs/practical-mutation-testing-at-scale-a-view-from-google/) supports targeted sensitivity checks. | Low for capture, medium for automation / variable replay | Demonstrate the original miss before the fix and recovery after it. Track recurrence. Keep repaired examples out of independent holdouts. |

### First implementation slice

1. **Instrument before extending.** Add per-case diagnostics to [graph evaluation](../spark_index/evaluation/benchmark.py). For every missed fact, record the first failed stage and supporting evidence. Report disputed labels separately.
2. **Replay one contract end to end.** Pin one compatible Spark, Gluten and Velox stack. Cross three decimal boundary inputs with two ANSI settings and native execution requested on or off. That gives 12 scenarios per build. Record actual dispatch and compare both builds against the approved rule. Matching wrong answers are still failures.
3. **Spend against the observed bottleneck.** Missing facts need collection. Unresolved edges need a bridge. Missing candidates need traversal changes. Low-ranked candidates justify ML. Disputed labels need independent review. Keep critical unresolved cases visible.
4. **Expand selectively.** Add releases and configurations with [NIST combinatorial testing](https://www.nist.gov/publications/combinatorial-testing-acts-case-study). Always replay known high-risk combinations explicitly. Pairwise coverage can miss higher-order interactions. Use [mutation outcomes](https://pitest.org/quickstart/basic_concepts/) to separate an unexecuted branch from a surviving change. Inspect survivors for equivalent behavior before adding tests.

## Independent validation within a bounded scope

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

See [dataset onboarding](DATASETS.md) and [validation safeguards](VALIDATION.md).

## Appendix A — Worked example

### What each method contributes to a review

Use a change to Spark decimal overflow handling as a running example. These are proposed outputs, not observed results. Cost pairs mean **one-time integration effort / recurring compute**. L, M, H and VH mean low, medium, high and very high.

| Reviewer question | Method and input | Evidence to return | Remaining blind spot | Cost |
|---|---|---|---|---|
| Which callers depend on the changed method? | Glean-style compiler index over both revisions | Old and new signatures, call sites, overrides and source spans | Reflection and unindexed builds | H / M |
| Which Gluten releases consume that API? | Resolve build manifests against indexed symbols | Release → artifact version → consuming method and line | Undeclared runtime overrides | H / M |
| Where does the operation enter Velox? | Join plugin registrations, Substrait mapping and JNI bindings | Ordered Scala → serialized operator → native handler references, marking unresolved hops | A possible route may never execute | H / M |
| What should overflow do under each flag? | Human intent from specs and work items | Flag, input range, expected result or exception, applicable releases and citation | Stale or conflicting specifications | M / L |
| Why does a downstream workaround exist? | Human intent from incident reports and PR reviews | Original reproducer, affected versions and rationale for the guard | Teams link fixes to incidents inconsistently | M / L |
| Which tests actually reached this branch? | Import per-test branch coverage | Test ID, build SHA, branch outcome and configuration | Execution alone says nothing about assertions | M / L for imports |
| Did this run accelerate or fall back? | Correlate plan nodes and native runtime traces | Executed operator, engine, fallback reason and scenario ID | Unsampled configurations | H / H |
| Which inputs change the SQL result? | SparkFuzz-style generation and paired execution | Reproducible query, input rows, flags and differing values or exceptions | Both versions can share a bug | M / H |
| Does the result depend on aggregation strategy? | Velox fuzzer over equivalent plans | Seed, input vectors and disagreeing plan variants | Untested operators and unsupported functions | M / H |
| Which revision introduced a slowdown? | APOLLO-style repeated runs, query reduction and bisection | Reduced workload, latency distribution and first reproducibly slow revision | Environmental noise and interacting commits | H / VH |

### What ML changes in the decision

| Decision | Model inputs | Output used by the agent | Independent check | Cost |
|---|---|---|---|---|
| Which dependent tests should run first? | Meta-style boosted trees using graph distance, churn, path overlap and prior failures | Failure score per change/test pair and proposed run order | Failing changes caught and individual failures retained at equal CPU-hours | M / L |
| Which downstream clients deserve limited CI slots after a shared API change? | Google-style neural ranking using change, dependency and client-test features | Top K client tests within the affected population | Failing commits caught at K, broken down by library and release | H / M |
| Which files should a reviewer open first? | Pilot YDF LambdaMART using lexical, symbol and co-change signals | Ranked paths from the existing 40-file shortlist | Edited-file recall at 5 versus the shortlist ceiling | L / L |
| Which contracts belong in a 20-pointer review brief? | Proposed separate ranker using evidence paths and expert relevance labels | Cited facts ordered by relevance, with mandatory critical facts surfaced separately | Expert-judged precision, recall and critical misses on unseen change families | H / M |

**Human intent costs.** Medium setup effort covers mapping identifiers across trackers and repositories. Incremental imports use little compute. Track reviewer minutes spent resolving inconsistent or missing links separately.

**Where to spend compute first.** Import existing coverage before instrumenting new runs. If the native path is missing, trace it before generating more SQL. If the right test never enters the candidate pool, repair graph traversal before retraining. Measure model scoring separately from the cost of running selected tests.

Costs are relative planning estimates for comparable workloads. No generative-agent tokens are required for these algorithms. Measure setup hours separately from CPU-hours, GPU-hours, storage, p95 latency and reviewer minutes per 100 changes. Compare additional critical facts recovered and failures caught at equal budgets.

## Appendix B — Published results and pilot limits

### What ML can contribute

- **[Meta, Predictive Test Selection](https://arxiv.org/pdf/1810.05286)** used gradient-boosted trees to score change/test pairs from dependency distance, path overlap, churn and past failures. Its deployment halved testing infrastructure cost while retaining over 95% of individual failures and over 99.9% of faulty changes. Use this as the first supervised baseline once reliable CI labels exist.
- **[Google, Regression Test Selection at Scale](https://storage.googleapis.com/gweb-research2023-media/pubtools/1048985.pdf)** studied neural ranking for widely shared libraries. Across ten libraries averaging 220,000 tests, a 2,000-test budget caught regressions for 40% of failing commits. Try this for high fan-out changes after measuring the tree baseline. The studies used different budgets and populations, so their percentages cannot rank the methods.
- **[Pilot YDF experiment](EVALUATION.md)** used Google's open-source implementation of LambdaMART to order candidate files using edit history. It predicts edited files, a different task from predicting failing tests. Train a separate review ranker on independently judged facts. Always surface critical invariants and unresolved dependencies even when their model scores are low.

For example, a decimal change might lead through a compiler reference to a Gluten consumer. A work item explains overflow semantics, a trace confirms native execution, and a generated boundary input exposes a mismatch. ML can prioritize that consumer's tests on the next change. Only the evidence and independent review establish whether the brief was complete.
