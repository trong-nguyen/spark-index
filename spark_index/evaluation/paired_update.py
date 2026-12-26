"""Paired whole-update timings for existing full manifest and optional delta path."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from spark_index.evaluation.flight import digest
from spark_index.indexing.indexer import build,CACHE,DB,LOCK
from spark_index.ml.history import HISTORY,CUTOFF,BASE
from spark_index.app.status import stats
from spark_index.evaluation.compare import paired


def benchmark():
    pins=json.loads(LOCK.read_text())
    history=json.loads(HISTORY.read_text())
    rows=[]
    with TemporaryDirectory(dir=CACHE) as directory:
        dbs={name:Path(directory)/(name+".sqlite") for name in ["baseline","candidate"]}
        for dest in dbs.values():
            shutil.copyfile(BASE,dest)
        for step in range(1,CUTOFF+1):
            spec={r:dict(p,sha=history[r][CUTOFF-step]["sha"]) for r,p in pins.items()}
            reports={}
            for key in (list(dbs) if step%2 else list(reversed(dbs))):
                reports[key]=build(dbs[key],spec,delta=key=="candidate")
            a,b=reports["baseline"],reports["candidate"]
            if a["totals"]!=b["totals"] or a["issues"]!=b["issues"]:
                raise ValueError(f"counts differ at step {step}")
            for old,new in zip(a["stages"],b["stages"]):
                if (old["deleted"],old["extracted"])!=(new["deleted"],new["extracted"]) or new["mode"]!="tree_delta":
                    raise ValueError((step,old,new))
            rows.append(dict(repo="fleet",step=step,baseline=a["seconds"],candidate=b["seconds"]))
            if step%30==0 and digest(dbs["baseline"])!=digest(dbs["candidate"]):
                raise ValueError(f"content mismatch {step}")
            (CACHE/"paired-updates.json").write_text(json.dumps(rows))
        final=digest(dbs["candidate"])
        if final!=digest(DB):
            raise ValueError("final index differs from clean build")
    result=dict(digest=final,paired_seconds=paired(rows),steps=rows,
                baseline_seconds=stats([r["baseline"] for r in rows]),
                delta_seconds=stats([r["candidate"] for r in rows]))
    comparison=result["paired_seconds"]
    comparison["faster"]=comparison.pop("losses")
    comparison["slower"]=comparison.pop("gains")
    Path("reports/pilot/update-results.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result["paired_seconds"])


if __name__=="__main__":
    benchmark()

