# Onboard another repository or fork

This is a tested operator workflow for the **source index**. It accepts locally available, authorized bare mirrors at exact commits. Use a dedicated single-user instance per access group. The public dashboard and its ML models remain separate. No internal repositories have been accessed.

## 1. Decide what belongs together

Record the project ID, source owner, security group, origin, supported release lines, build profile, upstream lineage, CI owner, supported languages and a known-good feature and test. Identify the exact release bill of materials. Treat each compatible combination of release lines as a distinct snapshot. Never combine private and public data on the assumption that a shared codebase implies shared access.

A Windows directory is the current isolation boundary. Put private instances, manifests, temporary directories and logs on approved storage with restricted ACLs. Use an authorized mirror service, read-only service identity and the organization's credential manager. Do not embed tokens in URLs or manifests. The script expects trusted local Git input. The scope string prevents accidental mixing and is **not** access control. Do not run the public server on shared infrastructure.

## 2. Rehearse with public code

From spark-index in PowerShell 7 with the prepared cache:

    $py = '.\.venv\Scripts\python.exe'
    & $py -m spark_index.evaluation.onboarding_check

This creates temporary instances from local Livy and Delta mirrors under new repository IDs, indexes their parents, advances the SHAs, repeats the same run and compares against a clean build. It also checks feature lookup, reverse lookup and test discovery. Our first baseline had 3,184 paths. The update parsed two Delta and five Livy files. A repeat parsed zero files. The incremental and clean digests matched.

For a persistent public practice instance, choose an unused directory **outside** the spark-index project. Example:

    $root = Join-Path $env:TEMP ("spark-practice-" + [guid]::NewGuid())
    $manifest = "$root.json"
    $mirror = (Resolve-Path .cache\livy).Path
    $sha = (Get-Content sources.json -Raw | ConvertFrom-Json).livy.sha
    $entry = @{id='practice-livy'; mirror=$mirror; commit=$sha; owner='pilot'; profile='source'; web='https://github.com/apache/livy'}
    @{scope='public-demo';repositories=@($entry)} | ConvertTo-Json -Depth 5 | Set-Content $manifest -Encoding utf8
    & $py -m spark_index.indexing.onboard $root index $manifest
    & $py -m spark_index.indexing.onboard $root find "interactive session" --repo practice-livy
    & $py -m spark_index.indexing.onboard $root tests "interactive session" --repo practice-livy
    'sessions|Livy sessions|notebook interactive|practice-livy:InteractiveSession.scala' | Set-Content "$root\features.psv" -Encoding utf8
    & $py -m spark_index.indexing.onboard $root feature sessions
    $hit = (& $py -m spark_index.indexing.onboard $root feature sessions | ConvertFrom-Json)[0]
    & $py -m spark_index.indexing.onboard $root code $hit.path --repo practice-livy --line $hit.start

## 3. Prepare an internal instance

1. Have an approved mirror job maintain a bare Git mirror for each repository. Confirm the requested revision exists with `git -C <mirror> cat-file -t <sha>`. Expect “commit”. Use an explicit lowercase 40-character SHA. Avoid following the current branch tip during an analysis.
2. Create a manifest on restricted storage. Repeat the entry for each repository with the same access policy. Replace placeholders below. No network clone is needed by the onboarding CLI.
3. Run the same index command with an empty, private directory and your manifest. Use one writer at a time. Record the operator, tool commit, lockfile, execution image, manifest digest and elapsed time alongside the output.
4. Inspect the support counts and parse warnings. Verify representative files in every language against the authoritative sources. Manually check five positive and five negative source queries per new component as a smoke test. This small check is not a release-quality accuracy estimate.
5. Add a reviewed catalog for the new scope. Each row is a feature ID, title, aliases and space-separated selectors separated by vertical bars. Selectors use repository ID plus a basename or glob. Use an exact path when names collide. Inspect the returned declaration scope. If the filename and main symbol differ, add a project-specific resolver, validate its file and line and label any fallback as file-only.
6. Identify which configuration, SQL, protocol and native registration rules are applicable. The automatic public registry, historical blame, ML ranking and dashboard are **not enabled** by onboard.py. Port rules with owner approval, pinned fixtures and a new benchmark first. The source index already provides full-text, named feature, code-line and likely test-file discovery.

Example manifest shape (replace all placeholders):

    {
      "scope": "restricted-engine",
      "repositories": [{
        "id": "wildfire-spark",
        "owner": "spark-runtime",
        "profile": "source-only",
        "mirror": "D:/approved-mirrors/wildfire-spark.git",
        "commit": "<full approved Git SHA>",
        "web": "https://git.example.org/engine/wildfire-spark"
      }]
    }

The web field assumes GitHub-compatible /blob/ links. For Azure DevOps or another forge, implement and test its permalink formatter before distributing links. The owner and profile are required manifest metadata. This version extracts syntax only and does not invoke the compiler.

## 4. Keep it current

- Update the mirror through its authorized sync job. Write a new complete manifest, changing only the intended commits. Keep the previous manifest immutable.
- Run the same index command. The builder scans pinned trees, compares path and blob IDs, removes owned facts for removed or changed files, inserts replacements and commits all selected repositories in one SQLite transaction. Review runs.jsonl for input revisions, parse counts, wall times, deletions and warnings.
- Re-run the same manifest. Investigate any nonzero extraction. Compare a second clean instance built from that manifest by calling flight.digest on each .cache/index.sqlite. A digest comparison covers the core index only. Version and compare features.psv separately.
- If interrupted, keep readers off the instance and repeat the complete pinned manifest. The sources file and database do not publish as one atomic file. The CLI rejects a pin mismatch. For a rollback, use a separate clean directory with the earlier manifest and reviewed feature definitions, verify it, then switch readers.
- Use a clean instance for an analyzer, schema, profile or identity change, repository removal, permission revocation or branch-line change. Disable affected access immediately when permissions change. Apply the organization's retention procedure to every old copy, including temporary backups and derived data.
- For a new fork, give it a unique ID and capture its approved upstream and merge base outside the source CLI. Validate branch-specific overrides. The public reuse experiment does not automatically share cache entries across restricted instances.

### Opt-in tree delta

After a verified initial build, add a top-level JSON boolean `"tree_delta": true` to the complete manifest. Check runs.jsonl for each repository. An unchanged SHA should say unchanged. A new SHA with a valid prior pin and matching input IDs should say tree_delta. A new project, missing base or preimage mismatch should say full. This optimization relies on a complete, unchanged parser profile. A repeated SHA fast path cannot detect a corrupt index or a changed analyzer. Retain independent clean rebuilds. To revert, remove the option and run a full inventory. Use a new directory for a clean rebuild.

## 5. Production handoff checklist

Publish the manifest digest, supported and excluded paths, query evidence, incremental-vs-clean comparison, per-language issues, permission tests, owner sign-off and fallback policy. Keep review results advisory until the evaluation gates in [VALIDATION.md](VALIDATION.md) pass. See [SCALE.md](SCALE.md) for the distributed target architecture.
