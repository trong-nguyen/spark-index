"""Advisory, repository-scoped retrieval. Does not run upstream code."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import time
from spark_index.ml.learn import score
from spark_index.knowledge.intent import Intent,HDB
from spark_index.ml.ranking import Retriever, np, HISTORY
from spark_index.knowledge.registry import Registry
from spark_index.knowledge.search import Search,tokens
from spark_index.indexing.indexer import CACHE,terms

from spark_index.ml.signals import FEATURES, RAW as SIGNALS, inputs


class Pilot:
    def __init__(self):
        self.search=Search()
        self.registry=Registry(self.search)
        self.intent=Intent(self.search) if HDB.exists() else None
        self.models={}
        self.retrievers={}
        self.history=json.loads(HISTORY.read_text())
        expected=json.loads(Path("reports/pilot/learned.json").read_text())
        for repo,spec in self.search.pins.items():
            if self.history[repo][0]["sha"]!=spec["sha"]:
                raise RuntimeError("Stale history. Run python -m spark_index.ml.history after refresh.")
        for kind in ("code","test"):
            if tuple(expected[kind].get("features", FEATURES)) != FEATURES:
                raise RuntimeError("Model schema mismatch. Retrain with learn.py.")
            raw=(CACHE/(kind+".json")).read_text()
            if sha256(raw.encode()).hexdigest()!=expected[kind]["tree_digest"]:
                raise RuntimeError("Tree checksum differs. Run python -m spark_index.ml.learn before using the pilot.")
            self.models[kind]=json.loads(raw)

    def ranked(self,repo,title="",sources=(),k=5):
        kind="test" if sources else "code"
        if repo not in self.history:
            raise ValueError("unknown repository")
        if not 1<=k<=40:
            raise ValueError("k must be 1 to 40")
        if not sources and not tokens(title):
            raise ValueError("enter at least one descriptive term")
        for path in sources:
            if not self.search.db.execute(
                "SELECT 1 FROM files WHERE repo=? AND path=? AND kind='code'",(repo,path)).fetchone():
                raise ValueError("expected a pinned source path: "+path)
        key=(repo,kind)
        if key not in self.retrievers:
            r=Retriever(self.search.db,repo,kind)
            for change in self.history[repo]:
                r.update(change["paths"])
            self.retrievers[key]=r
        r=self.retrievers[key]
        query=" ".join(terms(Path(p).stem) for p in sorted(set(sources))) if sources else terms(title)
        ids,x=r.features(query,list(dict.fromkeys(sources)))
        scores=score(self.models[kind],inputs(x))
        hits=[]
        for i in np.lexsort((ids,-scores))[:k]:
            path=r.paths[ids[i]]
            row=self.search.db.execute("SELECT * FROM files WHERE repo=? AND path=?",(repo,path)).fetchone()
            # Only claim a matching line where there is an actual token in this file.
            candidates=set(tokens(query))
            best,count=1,0
            for block in self.search.db.execute("""SELECT start,body FROM owned o CROSS JOIN chunks c
                    ON c.rowid=o.chunk WHERE o.file=? ORDER BY start""",(row["id"],)):
                overlap=len(candidates.intersection(block["body"].split()))
                if overlap>count:
                    best,count=block["start"],overlap
            signals={name:round(float(v),4) for name,v in zip(SIGNALS,x[i]) if v>0}
            hit=self.search.hit(row,best,best,"ranked file; matching block start" if count else "ranked file only")
            hit.update(signals=signals,score=round(float(scores[i]),4),
                       prior_only=not bool(x[i,:5].any()))
            hits.append(hit)
        return hits

    def lookup(self,q,k=10):
        if q in self.registry.by_key:
            return self.registry.forward(q)
        if q in self.search.catalog:
            return self.search.feature(q)
        matches=[]
        for prefix in ("sql:","table:","config:"):
            matches+=self.registry.forward(prefix+q)
        if matches:
            return matches
        return self.search.find(q,k)

    def reverse(self,repo,path,n):
        result=self.search.code(repo,path,n)
        result["history"]=self.intent.reverse(repo,path,n) if self.intent else []
        result["registrations"]=self.registry.reverse(repo,path,n)
        return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("title",nargs="?",default="")
    p.add_argument("--changed",action="append",default=[])
    p.add_argument("-k",type=int,default=5)
    args=p.parse_args()
    if bool(args.title)==bool(args.changed):
        p.error("provide a change title or one or more --changed source paths")
    pilot=Pilot()
    print(json.dumps(pilot.ranked(args.repo,args.title,args.changed,args.k),indent=2))

