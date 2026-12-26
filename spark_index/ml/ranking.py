"""Offline change localization and test-file ranking. Fit only on older history."""
import os
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
from collections import Counter,defaultdict
import json
from hashlib import sha256
import math
from pathlib import Path
import sqlite3
import time
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from spark_index.ml.signals import inputs, ceiling
from spark_index.ml.history import BASE,HISTORY,CUTOFF
from spark_index.indexing.indexer import DB,terms

METHODS=["path","stem","char","content","symbols","history","fusion","model"]
LIMIT=40


def views(db,repo,kind):
    # Never use catalog synonyms as supervised evaluation labels.
    sql="""SELECT f.path,c.decl,c.body FROM files f CROSS JOIN owned o ON f.id=o.file
           CROSS JOIN chunks c ON c.rowid=o.chunk WHERE f.repo=? AND f.kind=?
           ORDER BY f.path,c.start"""
    docs=defaultdict(lambda:[[],[]])
    for name,decl,body in db.execute(sql,(repo,kind)):
        docs[name][0].append(decl)
        docs[name][1].append(body)
    paths=list(docs)
    stem=[terms(Path(p).stem) for p in paths]
    return paths, [list(map(terms,paths)),stem,stem,
                   [" ".join(item[1]) for item in docs.values()],
                   [" ".join(item[0]) for item in docs.values()]]


class Retriever:
    def __init__(self,db,repo,kind):
        self.repo=repo
        self.kind=kind
        self.paths,texts=views(db,repo,kind)
        self.lookup={p:i for i,p in enumerate(self.paths)}
        self.mat=[]
        for i,docs in enumerate(texts):
            vectorizer=TfidfVectorizer(sublinear_tf=True,dtype=np.float32,
                    analyzer="char_wb" if i==2 else "word",
                    ngram_range=(3,4) if i==2 else (1,1))
            self.mat.append((vectorizer,vectorizer.fit_transform(docs).T.tocsr()))
        self.counts=Counter()
        self.co=defaultdict(Counter)

    def update(self,paths):
        ids=[self.lookup[p] for p in paths if p in self.lookup]
        self.counts.update(ids)
        if self.kind=="test" and len(paths)<=60:
            for p in paths:
                if p not in self.lookup:
                    self.co[p].update(ids)

    def features(self,q,sources):
        values=[]
        for vec,mat in self.mat:
            values.append((vec.transform([q])@mat).toarray()[0])
        popularity=np.zeros(len(self.paths))
        for index,n in self.counts.items():
            popularity[index]=math.log1p(n)
        prior=np.zeros_like(popularity)
        if sources:
            for name in sources:
                for idx,n in self.co.get(name,{}).items():
                    prior[idx]+=math.log1p(n)
        else:
            prior=popularity.copy()
        values.append(prior)
        ranks=[]
        for v in values:
            order=np.argsort(-v,kind="stable")
            rank=np.zeros(len(v))
            good=order[v[order]>0]
            rank[good]=1/(10+np.arange(len(good)))
            ranks.append(rank)
        mix=np.sum(ranks,axis=0)
        candidates=np.argsort(-mix,kind="stable")[:LIMIT]
        features=np.column_stack([*values,mix,popularity,*ranks])[candidates]
        return candidates,np.column_stack([features,candidates])


def cases(repo,kind,db,rows,stats):
    retriever=Retriever(db,repo,kind)
    code={x[0] for x in db.execute("SELECT path FROM files WHERE repo=? AND kind='code'",(repo,))}
    for n,row in reversed(list(enumerate(rows))):
        held=n<CUTOFF
        paths=row["paths"]
        actual={retriever.lookup[p] for p in paths if p in retriever.lookup}
        sources=sorted(code.intersection(paths)) if kind=="test" else []
        q=" ".join(terms(Path(p).stem) for p in sources) if kind=="test" else terms(row["title"])
        if held:
            stats["held_out"]+=1
        if not actual or not q.strip() or len(paths)>60:
            if held:
                reason="no_existing_target" if not actual else "empty_input" if not q.strip() else "large_change"
                stats[reason]+=1
        else:
            ids,x=retriever.features(q,sources)
            y=np.array([int(idx in actual) for idx in ids])
            label=dict(repo=repo,kind=kind,base=rows[CUTOFF]["sha"],title=q,sources=sources,
                       targets=sorted(retriever.paths[idx] for idx in actual))
            case_digest=sha256(json.dumps(label,sort_keys=True).encode()).hexdigest()
            yield held,repo,row["sha"],x,y,len(actual),case_digest
        if not held:
            retriever.update(paths)


def fit(data):
    x=np.vstack([case[3] for case in data if not case[0]])
    y=np.hstack([case[4] for case in data if not case[0]])
    model=HistGradientBoostingClassifier(max_iter=70,max_leaf_nodes=9,
        learning_rate=.08,l2_regularization=2,early_stopping=False,random_state=17)
    return model.fit(inputs(x),y)


def measure(data,model):
    outcomes=[]
    for held,repo,sha,x,y,targets,case_digest in data:
        if not held:
            continue
        scores=np.column_stack([x[:,:7],model.predict_proba(inputs(x))[:,1]])
        row=dict(repo=repo,sha=sha,case_digest=case_digest,targets=targets,candidates=int(y.sum()))
        for i,key in enumerate(METHODS):
            # Single-view scores must break ties by path, not by fusion rank.
            # See path_order feature appended when collecting benchmark data.
            order=np.lexsort((x[:,-1],-scores[:,i]))
            truth=y[order]*(scores[order,i]>0)
            loc=np.flatnonzero(truth)
            row[key]=dict(hit1=int(truth[0]),hit5=int(truth[:5].any()),
                          recall5=float(truth[:5].sum()/targets),
                          mrr=float(1/(loc[0]+1)) if len(loc) else 0.)
        outcomes.append(row)
    return outcomes


def summary(rows):
    return {key:{metric:round(float(np.mean([r[key][metric] for r in rows])),4)
                 for metric in rows[0][key]} for key in METHODS}


def evaluate(kind):
    t=time.perf_counter()
    db=sqlite3.connect(BASE)
    history=json.loads(HISTORY.read_text())
    data=[]
    stats=Counter()
    for repo,rows in sorted(history.items()):
        assert db.execute("SELECT sha FROM pins WHERE repo=?",(repo,)).fetchone()[0]==rows[CUTOFF]["sha"]
        data.extend(cases(repo,kind,db,rows,stats))
    db.close()
    m=fit(data)
    results=measure(data,m)
    byrepo={}
    for repo in sorted(history):
        subset=[r for r in results if r["repo"]==repo]
        if subset:
            byrepo[repo]=dict(n=len(subset),metrics=summary(subset))
    report=dict(task=kind,train_queries=sum(not c[0] for c in data),evaluated=len(results),
                excluded_and_total=dict(stats),shortlist=ceiling(results),metrics=summary(results),by_repo=byrepo,
                seconds=round(time.perf_counter()-t,2))
    Path(f".cache/{kind}-outcomes.json").write_text(json.dumps(results))
    return report


if __name__=="__main__":
    output={}
    for kind in ("code","test"):
        report=evaluate(kind)
        output[kind]=report
        print(kind,report["evaluated"],report["metrics"],flush=True)
    Path("reports/pilot/ranking-results.json").write_text(json.dumps(output,indent=2)+"\n")

