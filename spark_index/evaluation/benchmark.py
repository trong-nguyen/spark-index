"""Paired candidate retrieval evaluation. Keep labels separate from graph inputs."""
from hashlib import sha256
import json
from statistics import mean
from time import perf_counter

from spark_index.knowledge.evidence import impact


def evaluate(db, state, stream):
    if json.loads(next(stream, "null")) != state:
        raise ValueError("wrong evaluation snapshot")
    cases = {}
    digest = sha256()
    for line in stream:
        case = json.loads(line)
        key = case["id"]
        if not key or key in cases:
            raise ValueError("empty or duplicate case id")
        digest.update(json.dumps(case, sort_keys=True).encode() + b"\n")
        results = cases[key] = {}
        targets = {}
        for task in ("features", "tests"):
            values = case.get(task, [])
            if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
                raise ValueError("expected list of target IDs")
            if values:
                targets[task] = set(values)
        if not targets:
            raise ValueError("case has no labels")
        for method, depth in (("direct", 0), ("expanded", 2)):
            start = perf_counter()
            found = impact(db, case["node"], case["line"], depth)
            row = results[method] = dict(ms=round((perf_counter()-start)*1000, 4),
                                         truncated=found["truncated"], edges=found["edges_read"])
            for task, truth in targets.items():
                predicted = list(found[task])
                row[task] = dict(candidates=len(predicted),
                                 recall=len(truth.intersection(predicted))/len(truth),
                                 recall5=len(truth.intersection(predicted[:5]))/len(truth))
    if not cases:
        raise ValueError("no cases")
    summary = {}
    for method in ("direct", "expanded"):
        rows = [r[method] for r in cases.values()]
        summary[method] = dict(truncated=sum(r["truncated"] for r in rows),
                               mean_ms=mean(r["ms"] for r in rows))
        for task in ("features", "tests"):
            labeled = [r[task] for r in rows if task in r]
            if labeled:
                summary[method][task] = dict(n=len(labeled), **{
                    metric: mean(r[metric] for r in labeled)
                    for metric in ("candidates", "recall", "recall5")})
    return dict(snapshot=state, cases_sha256=digest.hexdigest(), summary=summary, cases=cases)
