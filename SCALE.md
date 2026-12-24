# Architecture decision — scale by independent snapshots, evidence and access domains

**Proposed production contract.** The PoC is a single-host implementation and a source of measurements. Production callers should depend on the contracts here, not on SQLite IDs, Python state, a local path layout or a particular ML model. Do not serve internal users from the demo HTTP server.

## 1. Non-negotiable boundaries

- Partition first by authorization and data residency. Within that partition use repository, build profile and immutable revision. A fleet snapshot explicitly binds producer and consumer artifact digests. No fleet-wide mutable “latest.”
- Separate authoring from serving. Ingestion workers publish verified immutable artifacts. Queries pin a manifest and never train models, invoke compilers or synchronize repositories on the request path.
- Preserve evidence and reversibility. Every derived relation has rule version, validity, source supports and resolution state. Store indexes for both directions over the same facts. A hit in a documentation page, an executed line and a checked assertion express different things.
- Bound latency without hiding incompleteness. Return preliminary findings with an explicit freshness watermark, unresolved frontier, missing profiles, incomplete permissions and fallback suites. Require a complete answer for negative impact claims.
- Admit work by cost and priority. One shared-header edit must not monopolize all workers. Separate interactive diffs, mainline updates, backfills and optional training. Never defer mandatory safety checks simply to meet a time budget.

## 2. Components and data flow

```text
Authorized mirror / CI / release manifest
           ↓
Event ledger → snapshot planner → work DAG → syntax and compiler workers
                    ↓                          ↓
            reverse input graph        immutable evidence segments
                    ↓                          ↓
       dependency and registry builders → integrity and permission checks
                                                ↓
                                    atomic manifest publication
                                                ↓
         scoped search shards ← query router → impact and suite planner
                                                ↓
                             review report + CI plan + audit ID
                                                ↓
                        independent broad runs → evaluation ledger
```

The control plane owns manifests, leases, policy, run metadata and publication. The data plane owns content chunks, symbol postings, typed edges, test bitmaps and large build artifacts. Keep authorization checks in both. Avoid a central synchronous transaction across every repository.

### Stable interchange records

| Record | Identity and essential fields |
|---|---|
| Source | Domain, canonical repo ID, commit, normalized Git path, blob ID, byte interval, display lines |
| Compilation unit | Domain, target, profile, toolchain digest, options, source and generated blobs, transitive input digest |
| Fact | Typed subject, predicate, object, validity, evidence class, rule version and support IDs |
| Contract | Stable owner-issued ID, version range, aliases, expectation, applicability predicate, owner |
| Suite | Project, target, case selector, supported profiles, runner digest, mandatory rules, fixture costs |
| Prediction | Analysis ID, snapshot, observed-at cutoff, policy, model digest, ordered targets, uncertainty, reasons |
| Outcome | Independent run ID, analysis ID, artifact digests, test identity, result and confidence, measured costs |

Never use a local database row number as an external stable key. Serialize canonical keys versioned by schema. Store file paths and renamed lineage separately from content. Include a generation or tombstone ID so delayed workers cannot resurrect removed evidence.

### Serving contract

- **Resolve** a feature ID or query within authorized snapshots. Exact configuration and SQL identifiers precede fuzzy retrieval. Return candidate and direct evidence separately.
- **Reverse** an exact revision, path and line interval. Return contracts, scopes, support paths, independent sources and gaps.
- **Review** a base/head pair and supported consumer matrix. Return both old and new impact, deployed vs prospective consumers, witness paths and unresolved scope.
- **Select** suites at predeclared budgets. Return canonical IDs, executable selectors, fixture groups, costs, critical obligations and reasons for each omission. Score candidates separately from enforcing mandatory policy.

Every response includes a snapshot token, policy ID, schema version, authorization epoch and completeness fields. Paginate large traversals with a cursor pinned to that manifest. If the caller loses access, invalidate its cursor and cached results.

## 3. Work proportional to changes

1. Reconcile each ref with its last published SHA. Use a Git tree delta for local changes. For missing parents or inconsistent preimages, recover from the nearest trusted manifest or perform a clean scan. Rebase and force-push handling uses explicit tree pairs.
2. Deduplicate syntax by content, language and extractor digest within one security domain. Keep path-dependent facts separate. Cross-fork compiler results require identical effective build inputs. Public → internal reuse may use an approved public cache. Internal → public reuse is forbidden.
3. Mark old and new source owners dirty. Recompute build bindings, namespace lookups, generated artifacts, includes, registration sites and configuration consumers. Retract contributions by owner. A shared fact survives while any valid support remains.
4. Separate **extraction fan-out** from **behavioral impact**. An implementation change can require one parse yet affect many consumers. A shared C++ header can require rebuilding most translation units. Use reverse dependency partitions and recompute cyclic components to a fixed point.
5. Split high-fan-out work into bounded target batches. Coalesce invalidated jobs for superseded PR heads where no audit obligation is lost. Retain the event ledger for replay. Publish a preliminary static result first, then enrich it from evidence.
6. Write immutable delta segments and deletion markers. Verify counts, row-level permissions, artifact hashes, anchor tests and an independent sample of recomputed facts. Compare-and-swap the head manifest only if the expected generation still matches. Old readers retain leases until completion.
7. Compact when measured read amplification or delta depth crosses its threshold. Compare canonical digests before switching. Garbage-collect unreferenced data after leases expire, subject to retention and deletion policy.

The CLI now supports opt-in delta discovery. The separate delta_inventory.py experiment times path inventory only. paired_update.py measures whole core updates including SQLite and syntax extraction. The secondary catalogs still rebuild in batches. Production activation also needs writer failure tests, backpressure, integration checks and a safe rollback.

## 4. Preventively address scale bottlenecks

| Current local shortcut | Failure at scale | Production design |
|---|---|---|
| One SQLite writer and local bare clones | Lock contention, full refresh cost | Independent repository/profile segments, bounded builders, durable queue, atomic pointers |
| Rebuild TF-IDF matrices on first use | Slow queries and unbounded per-process memory | Precompute immutable sparse postings and frequencies, memory-map shard data, bounded hot-set cache |
| Enumerate files and run Git per file | Process startup dominates on Windows | Batched reads, changed-tree records, long-lived workers and incremental hunk lineage |
| Full traversal on every query | High fan-out and cycles | Reverse postings, condensed graph, cached boundary summaries keyed by revision, bounded explain paths |
| Every PR indexes a whole fork | Repeated work and storage | Shared authorized base, sparse overlays, owner-aware tombstones and compaction |
| Rank directly in the UI | Unbounded scoring and difficult auditing | Versioned candidate API, rerank only top N, immutable decision ledger, no online training |
| Web requests trust one local operator | Private source or relationship disclosure | SSO, upstream ACL sync, network isolation, least-privilege services and query-time authorization |

Use relational metadata and append-only object storage as the initial deployment. Partition large postings by tenant/repo and by term or artifact where hotspots demand it. Evaluate a dedicated graph system only against measured reverse-traversal costs. Approximate vector retrieval is optional. It must never replace exact symbol and artifact identity.

## 5. Capacity model and load experiments

Budget from observed build-unit distributions rather than average repository size. For a given queue, measure arrival rate λ in jobs per second, mean service demand D in worker-seconds per job and target utilization U. The first planning estimate is ceil(λ × D / U) workers. Example only: at 0.5 jobs/s, 40 worker-seconds/job and U=0.65, start capacity testing at 31 workers. Include retries, fan-out, cache misses and compaction in measured D. Validate tail latency under bursts. This is not a hardware purchase recommendation.

Measure storage separately for unique blobs, syntax and semantic segments, reverse postings, active delta chains, evidence, replicas and retention. Estimate daily growth from newly unique data and retained deltas. Measure peaks during dual writes, backfills and rollback windows. For catch-up, with a backlog B and true sustained throughput μ greater than λ, estimate seconds to recover as B/(μ−λ). If μ does not exceed λ, delay optional work and add capacity.

**Load ladder.** First use the five real repositories. Next exercise 30 historical snapshots as a reuse study. Then emulate 30 independent producers and consumers with controlled edges, diamonds, cycles and shared dependencies. Finally validate on authorized real forks. Historical snapshots of one project do not establish distributed scalability. Record counts and failures at each rung.

| Scenario | Vary | Report |
|---|---|---|
| Leaf and shared-header commits | Dirty source fraction and downstream fan-out | Worker CPU, invalidated units, unchanged reprocessing, queue lag |
| Fork and release burst | Simultaneous updates, rebases and unchanged dependencies | Reuse, storage amplification, p50/p95/p99 publish times |
| Interactive traffic during backfill | Cold/warm cache, offered QPS, query mix and concurrency | Throughput, timeout fraction, p95/p99, stale responses, memory |
| Lost or reordered events | Crash after segment write, duplicate delivery, mirror outage | Old or new consistent views only, convergence, recovery time |
| Isolation | Revoked caller, shared digest, private dependency, interrupted cleanup | Zero unauthorized source, links, snippets, filenames, timing-sensitive caches or logs |
| Discovery drift | Compiler failure, generated source change, stale dependency | Correct fallback, unresolved fraction, false safe classifications |

**Proposed initial targets for discussion.** Warm source lookups p95 under 500 ms, preliminary leaf PR impact p95 under 30 s, 99% of ordinary merges reflected within ten minutes, no unauthorized reads, zero unexplained snapshot mismatches. Measure each under a stated workload. Report high-fan-out profiles separately rather than hiding slow cases. The PoC does not establish these SLOs.

## 6. Rollout by reversible steps

1. Freeze the current public reports and contract tests. Add production manifests, IDs and access policy before loading private data.
2. Dual-write file-level delta segments and compare clean vs delta per generation. Keep current full scans as the correctness fallback.
3. Add language workers one at a time with build-profile identity. Start with Scala and C++ around a real Spark–Gluten–Velox execution boundary. Require registration evidence plus observed artifact provenance for confirmed cross-project impact.
4. Move independent shards behind the serving API. Load-test query routing, high fan-out, denied access, stale reads and upgrades. Publish no cross-domain links without authorization.
5. Introduce independent CI sampling and a versioned model registry. Compare native CI, graph heuristics, fusion and ML at equal cost. Use [the validation gates](VALIDATION.md) for promotions. Rollback is a policy switch to broader CI plus a manifest pointer reversal within the same permission epoch.

## 7. Operational ownership

Assign one owner for mirror health and ACLs, one per language adapter, one per cross-project contract and a CI owner for validation outcomes. Every dashboard should expose index lag, latest complete generation, failed builds, stale data, unsupported paths, ranker age, false negatives and time to fallback. Each release needs a tested restore, deletion and revocation procedure. Schedules and queue depth alone cannot certify freshness.
