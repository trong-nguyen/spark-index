# Spark Index handoff

Work from https://github.com/trong-nguyen/spark-index on main. The next dataset replaces the public pilot completely. Preserve the pilot as historical evidence. Start each new cohort with an empty instance, new pins, fresh labels and no inherited model.

## First hour

Start with [the shared review and testing design](docs/REVIEW-CONTEXT.md) for the 99% target and independent benchmark.

1. Read [the replacement workflow](docs/DATASETS.md), [onboarding](docs/ONBOARDING.md) and [evaluation safeguards](docs/VALIDATION.md). Check git status and keep local operator data outside the public repository.
2. Install requirements and run the offline tests and demo in DATASETS.md. No public clones are required. Six additional snapshot tests require the original pilot cache.
3. Agree on the scope, release combination, available inputs and label definitions. When inputs are unavailable, work on adapters using synthetic fixtures. Never fabricate real measurements.
4. Build one small end-to-end slice. Trace one feature to a file and inclusive line span, then a change through a dependency to a test in another repository. Include a negative case and a deletion. Record evidence paths and missing links.

## Code map

- [onboard.py](spark_index/indexing/onboard.py) and [indexer.py](spark_index/indexing/indexer.py) manage isolated mirror instances and incremental source extraction. File classification and language support currently live in [indexer.py](spark_index/indexing/indexer.py). The manifest profile is metadata only.
- [evidence.py](spark_index/knowledge/evidence.py) validates and stores externally supplied facts, serves both directions and bounds traversal. [benchmark.py](spark_index/evaluation/benchmark.py) compares candidate sets. [demo.py](spark_index/examples/demo.py) is the executable contract.
- [ranking.py](spark_index/ml/ranking.py) generates the legacy shortlist. [signals.py](spark_index/ml/signals.py) defines model inputs and shortlist ceilings. [learn.py](spark_index/ml/learn.py) trains and exports trees, [google_rank.py](spark_index/ml/google_rank.py) is an optional comparison, [pilot.py](spark_index/app/pilot.py) serves the public model. These use the original pilot working directory and are independent of the new graph.
- [compare.py](spark_index/evaluation/compare.py) and VALIDATION.md describe paired comparisons and CI cost. SCALE.md covers longer-term architecture.

## Next changes in priority order

1. Build one real producer for the available build graph or compiler references. Emit provider-to-consumer edges with extractor version, symbol identity and source location in the provenance record. Compare against hand-verified links. Avoid linking files by basename alone.
2. Import test coverage at the pinned build and configuration. Map test files to stable runnable suite IDs. Store failures, retries, flakes and duration as separate evaluation outcomes. Ensure future CI observations cannot enter earlier features.
3. Add ownership by producer and file, transactional retraction and equivalence checks against clean rebuilds. Measure disk use, peak memory and p95 incremental latency. Partition by access scope and version before scaling workers.
4. Combine graph candidates with lexical and history retrieval. Deduplicate by repository and path. Measure marginal recall and cost per source before adding signals to a model. Move training and inference into explicit instance paths before using new data. Bind artifacts to scope, pins, split, ordered feature names and code revision.
5. Evaluate rankers only after fixing the shortlist and labels. Compare simple baselines, boosted trees and YDF on identical cases. Keep test selection advisory until independent full runs establish acceptable missed-regression risk.

## Definition of done

Each focused commit includes reproducible checks and a measured comparison or an explicit reason only correctness was tested. Keep negative results. Report sample size, exclusions, uncertainty, overhead and known misses. Never commit internal identifiers, mirrors, raw traces, credentials, learned artifacts or per-case results. Review staged files before publishing. Do not execute indexed code during ingestion.
