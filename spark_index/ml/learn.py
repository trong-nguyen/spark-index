"""Train reproducible candidate rankers. Persist numeric trees, never Python pickles."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from spark_index.ml.signals import FEATURES, inputs
from spark_index.ml.ranking import BASE,HISTORY,CUTOFF,fit,cases,Counter,np
from spark_index.indexing.indexer import CACHE
from hashlib import sha256


def score(trees,x):
    scores=np.zeros(len(x))
    for tree in trees:
        indices=np.zeros(len(x),dtype=int)
        features,threshold,left,right,value=map(np.asarray,tree)
        # For leaves point both successors back at the same leaf.
        for _ in range(len(features)):
            new=np.where(x[np.arange(len(x)),features[indices]]<=threshold[indices],
                         left[indices],right[indices])
            if np.array_equal(new,indices):
                break
            indices=new
        scores+=value[indices]
    return scores


def export(model):
    trees=[]
    for group in model._predictors:
        nodes=group[0].nodes
        tree=[[int(n["feature_idx"]) for n in nodes],
              [float(n["num_threshold"]) for n in nodes]]
        for col in ["left","right"]:
            tree.append([i if n["is_leaf"] else int(n[col]) for i,n in enumerate(nodes)])
        tree.append([float(n["value"]) for n in nodes])
        trees.append(tree)
    return trees


def train(kind,google):
    history=json.loads(HISTORY.read_text())
    db=sqlite3.connect(BASE)
    data=[]
    for repo,rows in sorted(history.items()):
        if db.execute("SELECT sha FROM pins WHERE repo=?",(repo,)).fetchone()[0]!=rows[CUTOFF]["sha"]:
            raise ValueError("rebuild history.py")
        data.extend(cases(repo,kind,db,rows,Counter()))
    db.close()
    model=fit(data)
    trees=export(model)
    train=[row for row in data if not row[0]]
    test=[row for row in data if row[0]]
    x=np.vstack([inputs(r[3]) for r in test])
    logits=score(trees,x)+model._baseline_prediction.item()
    np.testing.assert_allclose(logits,model.decision_function(x),atol=1e-9)
    raw=json.dumps(trees,separators=(",",":"))
    (CACHE/(kind+".json")).write_text(raw)
    results=dict(features=FEATURES,evaluated=len(test),train=len(train),tree_digest=sha256(raw.encode()).hexdigest())
    scores={"boosted":logits}
    if google:
        np.savez(CACHE/(kind+".npz"),x=np.vstack([inputs(r[3]) for r in train]),
                 y=np.hstack([r[4] for r in train]),
                 group=np.hstack([np.repeat(i,len(r[4])) for i,r in enumerate(train)]),test=x)
        python=Path(".ydf/Scripts/python.exe" if sys.platform=="win32" else ".ydf/bin/python")
        subprocess.run([str(python),"-m","spark_index.ml.google_rank",kind],check=True)
        scores["google_ydf"]=np.load(CACHE/(kind+"-ydf.npy"))
    for name,values in scores.items():
        counts=Counter()
        by_repo={}
        offset=0
        for _,repo,sha,features,y,n,_ in test:
            shortlist=values[offset:offset+len(y)]
            offset+=len(y)
            chosen=y[np.lexsort((features[:,-1],-shortlist))]
            counts["hit1"]+=int(chosen[0])
            counts["hit5"]+=int(any(chosen[:5]))
            counts["recall"]+=float(sum(chosen[:5])/n)
            by_repo.setdefault(repo,[0,0])
            by_repo[repo][0]+=int(any(chosen[:5]))
            by_repo[repo][1]+=1
        results[name]=dict(hit1=counts["hit1"],hit5=counts["hit5"],
            recall5=round(counts["recall"]/len(test),4),hits_and_total=by_repo)
    return results


if __name__=="__main__":
    report={}
    for kind in ["code","test"]:
        report[kind]=train(kind,"--google" in sys.argv)
        print(kind,report[kind],flush=True)
    Path("reports/pilot/learned.json").write_text(json.dumps(report,indent=2)+"\n")

