# Replacing the pilot data

## Rehearse locally

Run from the repository root with Git and Python 3.12. The demo creates two temporary Git repositories, indexes their bare mirrors, imports synthetic evidence, queries both directions and scores two labeled cases. It cleans up its temporary directory.

```powershell
py -3.12 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m unittest discover -q
& $py -m spark_index.examples.demo
```

Expected test candidate recall is 0.5 for direct links and 1.0 after expansion. This checks connectivity on two constructed cases. It gives no estimate of production accuracy. No Ollama, YDF or GPU is required.

## Use a new dataset

Create an external, access-controlled directory for the manifest, facts, labels and reports. Follow [ONBOARDING.md](ONBOARDING.md) for the manifest and authorized local bare mirrors. Use a fresh instance per cohort and access group. Do not run bootstrap.ps1 for this path. It targets the historical pilot.

```powershell
$data = 'D:\index-data\cohort-01'
$root = Join-Path $data instance
& $py -m spark_index.indexing.onboard $root index "$data/manifest.json"
& $py -m spark_index.knowledge.evidence $root snapshot
```

Use UTF-8 JSON Lines. The first line of each input must be the single JSON object printed by snapshot. Producers must verify their actual input revisions against this header. Never simply relabel old facts with new pins. The header records schema version, scope and all repository SHAs. Store producer version, build configuration, timestamps and source record references in an external provenance ledger keyed by origin.

Example remaining lines of edges.jsonl for the demo pins follow. Replace all IDs with your own.

```json
{"src":"scan","kind":"implements","dst":"engine:shared.py","first":1,"last":2,"origin":"catalog:1"}
{"src":"engine:shared.py","kind":"affects","dst":"plugin:shared.py","origin":"build:7"}
{"src":"plugin:shared.py","kind":"covered_by","dst":"plugin:tests/test_shared.py","origin":"coverage:9"}
```

- implements maps a feature ID to a code file and a one-based inclusive span. Import validates span ordering. Producers must check actual file length and meaning.
- affects points from provider to consumer. Reverse ordinary dependency edges when exporting a consumer's dependencies.
- covered_by links a code file to an indexed test file. Coverage is file-level here. A link cannot prove a particular changed line ran or a test would fail.
- Endpoints use repository ID and exact Git path separated by the first colon. The index checks file roles. Unsupported files must be accounted for in the producer's exclusion report.

Create cases.jsonl with its own matching header and independently established labels. Each unique case requires one changed code file, a positive line number and at least one expected feature or test. Missing or empty target lists mean unlabeled for that task. Unknown target IDs remain in the denominator.

```json
{"id":"review-1","node":"engine:shared.py","line":1,"features":["scan"],"tests":["plugin:tests/test_shared.py"]}
```

```powershell
& $py -m spark_index.knowledge.evidence $root load "$data/edges.jsonl"
& $py -m spark_index.knowledge.evidence $root feature scan
& $py -m spark_index.knowledge.evidence $root impact engine:shared.py 1 --depth 2 --budget 500
& $py -m spark_index.knowledge.evidence $root evaluate "$data/cases.jsonl" > "$data/report.json"
```

The source index supports incremental changes. The evidence store currently replaces the entire graph transactionally. Supply a complete export every time, including for deletions. A header alone clears the graph. Serialize index refresh, import and queries. After pin changes, queries reject stale facts. The graph CLI is separate from the pilot UI and features.psv.

## Reading results

Feature lookup returns path, first line, last line and origin. Impact returns one shortest supporting chain per feature and test. The initial feature lookup matches the exact line. Subsequent dependency hops conservatively include whole files. Traversal is breadth first with cycle detection. Depth limits dependency hops and the edge budget limits emitted edge rows. Inspect truncated before interpreting an empty answer. Neither bound guarantees completeness.

Evaluation compares direct retrieval against two dependency hops at a fixed 500-edge budget. Both use the same cases and deterministic traversal order. Recall averages the fraction of distinct expected targets retrieved per labeled case. Recall@5 uses the first five discovered. Check candidate counts and truncation alongside recall. Timings are single observations in fixed order, unsuitable for performance claims. Archive the case digest, input hashes, command, Git revision and environment externally.

Freeze evidence before each evaluation window. Use later reviewed changes or complete CI runs for labels. Keep a final untouched window, group related changes and forks, and report exclusions, newly created files and cold starts separately. Measure feature-to-code precision with independently reviewed spans as well. The current evaluator covers the reverse direction only. For CI decisions use failing-change recall, missed critical failures and cost at fixed budgets as described in [VALIDATION.md](VALIDATION.md).

## Historical diagnostic

Recomputing signals.ceiling on the saved original pilot outcomes gives the following reference. These are edited-file proxies. Rebuild this baseline for every new dataset.

| Task | Eligible | No positive in 40 | Recall@40 | Best possible recall@5 inside shortlist |
|---|---:|---:|---:|---:|
| Code | 452 | 73 | 66.17% | 65.59% |
| Test files | 337 | 42 | 74.82% | 74.18% |

The oracle places up to five retrieved positives first. A better ranker alone cannot recover missing candidates. New `python -m spark_index.ml.ranking` runs write this diagnostic under shortlist.
