"""Read flight journals without touching their indexes. Export only aggregate metrics."""
from collections import Counter
import json
from pathlib import Path
import statistics
from spark_index.indexing.indexer import CACHE


def stats(samples):
    if not samples:
        return {}
    return dict(n=len(samples),median=round(statistics.median(samples),3),
                p95=sorted(samples)[max(0,(len(samples)*95+99)//100-1)],max=max(samples))


def summarize(fleet,walk):
    steps=[json.loads(line) for line in fleet.read_text().splitlines() if line.strip()]
    assert [s["step"] for s in steps]==list(range(len(steps)))
    report=dict(index_steps=steps[-1]["step"],elapsed_s=steps[-1]["elapsed"],
                incremental_s=stats([s["seconds"] for s in steps[1:]]),
                files_reparsed=sum(r["extracted"] for s in steps[1:] for r in s["stages"]),
                files_deleted=sum(r["deleted"] for s in steps[1:] for r in s["stages"]),
                canonical_match=steps[-1].get("matched"),digest=steps[-1].get("digest"))
    counts=Counter()
    scores={}
    rows=[]
    for path in sorted(walk.glob("*.json")):
        row=json.loads(path.read_text())
        assert row["step"]==len(rows)+1
        rows.append(row)
        for repo,item in row["results"].items():
            review=item["review"]
            counts["changes"]+=1
            counts["with_feature_links"]+=bool(review["features"])
            counts["with_cross_repo_candidates"]+=any(review["related_candidates"].values())
            counts["changed_paths"]+=len(review["changed"])
            counts["unmapped_non_test_paths"]+=len(review["unmapped"])
            counts["changed_test_paths"]+=len(review["changed_tests"])
            counts["paths_with_links"]+=sum(bool(v["before_links"] or v["after_links"])
                                            for v in review["changed"].values())
            if row["step"]<len(steps):
                assert steps[row["step"]]["commits"][repo]==review["head"]
            for task in ["code","test"]:
                for group in [repo,"overall"]:
                    metrics=scores.setdefault(task,{}).setdefault(group,Counter())
                    r=item[task]
                    if "skip" in r:
                        metrics["skip_"+r["skip"]]+=1
                        continue
                    metrics["eligible"]+=1
                    for method in ["boosted","fusion"]:
                        metrics[method+"_hit5"]+=int(r[method+"_hit"])
                    metrics["boosted_only"]+=int(r["boosted_hit"] and not r["fusion_hit"])
                    metrics["fusion_only"]+=int(r["fusion_hit"] and not r["boosted_hit"])
    report.update(review_steps=len(rows),review_match=rows[-1].get("match") if rows else None,
                  coverage=dict(counts),rankings=scores,step_compute_s=stats([v["elapsed"] for v in rows]))
    return report


if __name__=="__main__":
    report=summarize(CACHE/"fleet.jsonl",CACHE/"walk")
    print(json.dumps(report,indent=2))
    if report["canonical_match"] and report["review_match"] and report["index_steps"]==report["review_steps"]==120:
        Path("reports/pilot/flight-results.json").write_text(json.dumps(report,indent=2)+"\n")

