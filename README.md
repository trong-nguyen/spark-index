# Spark Index

**Starting with new repositories?** Follow [the dataset workflow](docs/DATASETS.md) and [agent handoff](AGENTS.md). Run `python -m spark_index.examples.demo` after installing requirements to exercise cross-repository impact and test retrieval without the pilot data. The instructions below describe the original public pilot.

Local, read-only proof of concept for tracing features to source, finding evidence for a line and suggesting test files. Five public repositories are pinned in [sources.json](config/pilot/sources.json). Nothing here changes their CI. This is independent of Ollama. No LLM credentials, private code or cloud inference are needed.

[Pilot results and decision](docs/PILOT-REPORT.md)

## Repository layout

Run commands from the repository root with Python 3.12. Use module names, for example `python -m spark_index.knowledge.evidence --help`.

| Directory | Responsibility |
|---|---|
| [spark_index/indexing](spark_index/indexing) | Git ingestion, source parsing and incremental updates |
| [spark_index/knowledge](spark_index/knowledge) | Evidence graph, search, feature registry and change review |
| [spark_index/ml](spark_index/ml) | Training examples, ranking, model export and YDF comparison |
| [spark_index/evaluation](spark_index/evaluation) | Benchmarks, replay, comparisons and integration checks |
| [spark_index/app](spark_index/app) | Pilot service, static dashboard and reporting |
| [spark_index/examples](spark_index/examples) | Disposable offline demonstration |
| [tests](tests) | Automated checks and synthetic fixtures |
| [config/pilot](config/pilot) and [reports/pilot](reports/pilot) | Public pilot inputs and measured outputs |
| [scripts](scripts) and [docs](docs) | Windows launchers and operating guides |

## Operating guides

Start with [the shared review and testing design](docs/REVIEW-CONTEXT.md) for the 99% target and independent benchmark.

- [Onboard authorized mirrors and forks](docs/ONBOARDING.md)
- [Measure improvements and validate actual CI decisions](docs/VALIDATION.md)
- [Design for dozens of repositories and independent access domains](docs/SCALE.md)
- [Record a baseline and candidate](docs/EXPERIMENT.md)

## Start the prepared Windows pilot

In PowerShell 7, from this folder:

    .\scripts\start.ps1

Open [the loopback dashboard](http://127.0.0.1:8765). Stop it with Ctrl+C. The page binds only to 127.0.0.1. GitHub links open the selected public revision. The server is single-user and reads a fixed snapshot. Stop it before updating data.

1. Open **sql:sum**. Follow the Spark registration, Gluten mapping and Velox registration. Click **Inspect line** on the Velox Register.cpp match. The reverse lookup should include sql:sum.
2. Choose **decimal-sum** for hand-selected source declarations. Try **Suggest tests** on Spark Sum.scala. The ranker uses the file path, historical co-changes, terms and declarations. Test suggestions are leads, never a CI allowlist.
3. Choose **SPARK-62664** to inspect the lines associated with that change. Inspect a line to see the source text, syntax scopes, registration links, and first-parent change association where available.
4. Choose **Rank source files** with a repository and a short change description. First use builds a local in-memory retrieval matrix for that repository and task. The next queries reuse it.

## Command line

    $py = '.\.venv\Scripts\python.exe'
    & $py -m spark_index.knowledge.search list
    & $py -m spark_index.knowledge.search feature sql:sum
    & $py -m spark_index.knowledge.search feature table:rowCommitTimestamp
    & $py -m spark_index.knowledge.search feature decimal-sum
    & $py -m spark_index.knowledge.search code --repo velox velox/functions/sparksql/aggregates/Register.cpp --line 74
    & $py -m spark_index.knowledge.search find "invalid casts on nested JSON"
    & $py -m spark_index.knowledge.search tests "decimal sum" --repo velox
    & $py -m spark_index.knowledge.intent SPARK-62664
    & $py -m spark_index.app.pilot spark "decimal overflow in sum"
    & $py -m spark_index.app.pilot velox --changed velox/functions/sparksql/aggregates/DecimalSumAggregate.h
    & $py -m spark_index.knowledge.review delta .cache/baseline.sqlite
    & $py -m spark_index.app.status

The review command compares the pre-holdout snapshot to the head, which can produce a large JSON result. A custom base or head must be a separately materialized index, and its Git objects must be present. Combine adjacent snapshots to review one commit. The status command reads local shadow journals and is intended for the prepared flight.

## What the evidence means

| Label | Interpretation |
|---|---|
| Registration or constant | An upstream source literal matched a targeted extraction rule. The rule can miss generated and indirect definitions |
| Symbol candidate | A compatible name in a restricted source subtree. No compiler-resolved binding is asserted |
| Native name candidate | A prefixed name literal in Velox Spark SQL code. Verify its runtime registration |
| Catalog declaration | A reviewed filename and named declaration landmark. Its span can include unrelated branches |
| File membership | A catalog entry touches this file. Only span_features overlap the selected declaration |
| Change history | First-parent Git blame for surviving lines within the last 400 changes. Describes edits rather than behavioral intent |
| BM25 or ranked file | Retrieval evidence. The line shown may be the first line of a matching 40-line block. A history-only result may be unrelated |
| Unmapped | No evidence under current rules. Broaden review and tests |

A shared SQL name across repos is a discovery path. It does not establish that a deployed Spark instance uses a particular Gluten or Velox build. The five independent heads are not a validated deployment combination. The pilot has no proprietary, wildfire-, runtime, compiler classpath, build graph or CI outcome data.

## Rebuild and update

On a clean Windows machine with Python 3.12, Git and PowerShell 7:

    .\scripts\bootstrap.ps1
    .\scripts\start.ps1

Bootstrap fetches public code from the pinned SHAs, trains the local ranker and writes new measurements. Run it in a separate clone to preserve the measured reports. The optional **-Google** switch also installs Google YDF into .ydf and runs the comparison. The Windows 3.12 wheel used here was 0.8.0. If the configured mirror cannot serve it, the default ranker needs no YDF. **-Refresh** resolves new branch tips and replaces sources.json. Revalidate anchors and tests on new revisions. Never refresh during a flight.

For an incremental update after fetch, run `python -m spark_index.indexing.indexer` on the existing index. By default it enumerates repository trees and re-extracts changed file contents. Within a transaction, deleting or changing a path retracts its owned symbols and chunks first. Afterward rerun `python -m spark_index.knowledge.registry`, `python -m spark_index.ml.history`, `python -m spark_index.ml.ranking`, `python -m spark_index.ml.learn` and `python -m spark_index.knowledge.intent`. Only the core index has incremental maintenance. The secondary catalogs and ML benchmarks are batch stages. When changing parsers, schema or tokenization, build a fresh cache in a separate folder. No automatic invalidation for analyzer changes is implemented.

The working directory must be this folder. Cache files and virtual environments are excluded from Git. Upstream data remains in bare repositories. No upstream build scripts are invoked. The CLI and local caches are for trusted operators. Do not expose the loopback service to other users or point the fetcher at untrusted manifests.

## Validation commands

    & $py -m unittest -v tests.test_index tests.test_compare
    & $py -m spark_index.evaluation.check
    & $py -m spark_index.evaluation.smoke
    & $py -m spark_index.evaluation.flight --label mycheck --steps 3
    & $py -m spark_index.evaluation.reuse
    & $py -m spark_index.evaluation.compare
    & $py -m spark_index.indexing.delta_inventory
    & $py -m spark_index.evaluation.paired_update

Use a fresh label for each flight. The reuse benchmark measures a separate syntax fingerprint cache. A repeat with an already populated reuse.sqlite measures a warm pass. The browser smoke test uses an optional Playwright 1.66.0 environment and installed Edge. Start it with the dashboard stopped.

    python -m venv .cache\ui-env
    .\.cache\ui-env\Scripts\python.exe -m pip install playwright==1.66.0
    .\.cache\ui-env\Scripts\python.exe -m spark_index.evaluation.ui_check

## Scale and benchmark evidence

- [Cold build](reports/pilot/cold.json), [unchanged refresh](reports/pilot/warm.json), [syntax reuse experiment](reports/pilot/reuse-results.json) and [warm lookup timings](reports/pilot/pilot-timings.json).
- [Hand-authored catalog](config/pilot/features.psv), [catalog checks](reports/pilot/catalog-check.json), [automatic registrations](reports/pilot/registry-results.json) and [history associations](reports/pilot/intent-results.json).
- [Full ranking comparison](reports/pilot/ranking-results.json) and [Google YDF experiment](reports/pilot/learned.json). See [evaluation protocol](docs/EVALUATION.md) before interpreting hit rates.

Use this pilot to gather reviewer feedback and discover missing mappings. Keep normal CI enabled.

## Historical review examples

The two review buttons show saved public commits from the measured walk. The regex change recovered an edited test. The Parquet writer change missed ParquetIOSuite.scala in the first five suggestions. Open each link to inspect the source at the historical revision. These are fixed illustrations and remain tied to their original SHAs on refresh. Run `python -m spark_index.app.examples` only to recreate them from the original walk journal.

## Improving the next version

[Review queue](reports/pilot/REVIEW-QUEUE.md) lists the five most frequently unmapped code paths per project from the original public replay. Recreate it from .cache/walk with `python -m spark_index.app.gaps`. These paths are development leads. Measure improvements on new sealed cases.

