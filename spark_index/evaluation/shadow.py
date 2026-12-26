"""Independent walk-forward review with prior-snapshot candidate selection."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import shutil
import time
from pathlib import Path
from spark_index.evaluation.flight import digest
from spark_index.ml.history import HISTORY,BASE,CUTOFF,LOCK
from spark_index.indexing.indexer import build, CACHE, DB, terms
from spark_index.ml.ranking import Retriever, np
from spark_index.ml.learn import score
from spark_index.ml.signals import inputs as model_inputs
from spark_index.knowledge.review import Snapshot,review


def predict(view,kind,repo,rows,i,model):
    change=rows[i]
    paths=change["paths"]
    if len(paths)>60:
        return dict(skip="large_change")
    known={p:view.files[repo,p]["kind"] for p in paths if (repo,p) in view.files}
    targets=[p for p in known if known[p]==kind]
    inputs=[p for p in known if known[p]=="code"] if kind=="test" else []
    title=terms(change["title"]) if kind=="code" else " ".join(terms(Path(p).stem) for p in inputs)
    if not targets or not title:
        return dict(skip="no_prior_target" if not targets else "empty_input")
    r=Retriever(view.search.db,repo,kind)
    for older in reversed(rows[i+1:]):
        r.update(older["paths"])
    ids,x=r.features(title,inputs)
    predicted=score(model,model_inputs(x))
    record=dict(targets=targets)
    for name,values in [("fusion",x[:,6]),("boosted",predicted)]:
        paths=[r.paths[ids[j]] for j in np.lexsort((ids,-values))[:5]]
        record[name]=paths
        record[name+"_hit"]=bool(set(paths).intersection(targets))
    return record


def replay(count,interval,label):
    source=json.loads(LOCK.read_text())
    changes=json.loads(HISTORY.read_text())
    target=CACHE/(label+".sqlite")
    folder=CACHE/label
    if not label.isidentifier() or count<1 or count>CUTOFF:
        raise ValueError("invalid replay parameters")
    folder.mkdir(exist_ok=True)
    snapshots={repo:dict(spec,sha=changes[repo][count]["sha"]) for repo,spec in source.items()}
    completed=sorted(folder.glob("*.json"))
    if completed:
        snapshots=json.loads(completed[-1].read_text())["pins"]
    if not target.exists() and count==CUTOFF and not completed:
        shutil.copyfile(BASE,target)
    build(target,snapshots)
    models={kind:json.loads((CACHE/(kind+".json")).read_text()) for kind in ("code","test")}
    begin=time.monotonic()
    old=Snapshot(target)
    for step in range(len(completed)+1,count+1):
        time.sleep(max(0,begin+interval*(step-len(completed)-1)-time.monotonic()))
        start=time.monotonic()
        i=count-step
        results={}
        for repo in sorted(source):
            assert old.registry.data["pins"][repo]==changes[repo][i+1]["sha"]
            results[repo]={kind:predict(old,kind,repo,changes[repo],i,models[kind]) for kind in models}
        # Keep the previous index for resolving deleted ranges during this transition.
        backup=CACHE/(label+"_before.sqlite")
        old.close()
        shutil.copyfile(target,backup)
        old=Snapshot(backup)
        snapshots={repo:dict(spec,sha=changes[repo][i]["sha"]) for repo,spec in source.items()}
        updated=build(target,snapshots)
        new=Snapshot(target)
        for repo in sorted(source):
            results[repo]["review"]=review(old,new,repo)
        old.close()
        old=new
        record=dict(step=step,pins=snapshots,results=results,update=updated,
                    elapsed=round(time.monotonic()-start,2))
        if step==count:
            record["match"]=digest(target)==digest(DB)
            assert record["match"]
        dest=folder/f"{step:03}.json"
        dest.with_suffix(".tmp").write_text(json.dumps(record))
        dest.with_suffix(".tmp").replace(dest)
        print(step,record["elapsed"],{r:v["review"]["features"][:4] for r,v in results.items()},flush=True)
    old.close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--steps",type=int,default=3)
    p.add_argument("--interval",type=int,default=0)
    p.add_argument("--label",default="sample")
    args=p.parse_args()
    replay(args.steps,args.interval,args.label)

