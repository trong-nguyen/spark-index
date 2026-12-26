"""Read-only CLI. Results are source evidence and candidates, never runtime verification."""
from collections import defaultdict
from fnmatch import fnmatchcase
import argparse
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import quote
from spark_index.indexing.indexer import DB, git_bytes, terms

STOP=set("for to of a the which who where is how what with by does can in on at into when from and an".split())


def tokens(query):
    return [w for w in dict.fromkeys(terms(query).split()) if w not in STOP and len(w)>1][:20]


class Search:
    def __init__(self,path=DB,catalog=Path("config/pilot/features.psv")):
        self.db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
        self.db.row_factory=sqlite3.Row
        self.pins={r["repo"]:r for r in self.db.execute("SELECT * FROM pins")}
        self.catalog={}
        self.links=defaultdict(list)
        self.anchors=defaultdict(list)
        self.missing=[]
        names=defaultdict(list)
        for row in self.db.execute("SELECT * FROM files WHERE kind='code' ORDER BY repo,path"):
            names[row["repo"],row["path"].split("/")[-1]].append(row)
        for line in catalog.read_text(encoding="utf8").splitlines():
            key,title,aliases,selectors=line.split("|")
            if key in self.catalog:
                raise ValueError(key)
            self.catalog[key]=(title,aliases)
            for selector in selectors.split():
                repo,glob=selector.split(":")
                rows=[r for r in names[repo,glob.split("/")[-1]]
                      if "/" not in glob or fnmatchcase(r["path"],glob)]
                if not rows:
                    self.missing.append(selector)
                for row in rows:
                    self.links[row["id"]].append(key)
                    self.anchors[key].append(row)

    def close(self):
        self.db.close()

    def hit(self,row,start,end,evidence):
        repo=row["repo"]
        spec=self.pins[repo]
        base=spec["url"].removesuffix(".git")
        link=f"{base}/blob/{spec['sha']}/{quote(row['path'])}#L{start}-L{end}"
        return dict(repo=repo,path=row["path"],start=start,end=end,link=link,
                    kind=row["kind"],issue=row["issue"],evidence=evidence,
                    features=self.links.get(row["id"],[]))

    def anchor_hit(self,row):
        filename=Path(row["path"]).name
        name={
            "HashJoinExecTransformer.scala":"BroadcastHashJoinExecTransformer",
            "SumAggregate.cpp":"constructDecimalSumAgg",
            "variantExpressions.scala":"ParseJson",
            "Window.cpp":"Window::Window",
            "Writer.cpp":"Writer::write",
            "DeltaDeletionVectorReader.cpp":"DeltaDeletionVectorReader::loadSerializedDeletionVector",
            "SubstraitToVeloxPlan.cc":"SubstraitToVeloxPlanConverter::toVeloxPlan",
            "VeloxPlanConverter.cc":"VeloxPlanConverter::toVeloxPlan",
            "SubstraitToVeloxPlanValidator.cc":"SubstraitToVeloxPlanValidator::validate",
            "Spiller.cpp":"SpillerBase::spill",
            "OrderBy.cpp":"OrderBy::OrderBy",
            "HashAggregation.cpp":"HashAggregation::HashAggregation",
            "AsyncDataCache.cpp":"AsyncDataCache::AsyncDataCache",
        }.get(filename,Path(filename).stem)
        symbol=self.db.execute("""SELECT * FROM symbols WHERE file=? AND name=? COLLATE NOCASE
             ORDER BY end-start DESC,start,name LIMIT 1""",(row["id"],name)).fetchone()
        if not symbol:
            return self.hit(row,1,1,"file only")
        return dict(**self.hit(row,symbol["start"],symbol["end"],"catalog declaration"),
                    symbol=symbol["name"])

    def feature(self,key):
        if key not in self.catalog:
            raise ValueError("unknown feature")
        return [self.anchor_hit(r) for r in self.anchors[key]]

    def code(self,repo,path,line):
        row=self.db.execute("SELECT * FROM files WHERE repo=? AND path=?",(repo,path)).fetchone()
        if not row or line<1:
            raise ValueError("unknown path or invalid line")
        data=git_bytes(repo,"cat-file","blob",row["blob"]).decode(errors="replace").split("\n")
        if line>len(data) or (line==len(data) and not data[-1]):
            raise ValueError("line outside file")
        spans=self.db.execute("""SELECT name,start,end FROM symbols WHERE file=? AND start<=?
                 AND end>=? ORDER BY end-start,name""",(row["id"],line,line))
        scopes=[dict(s) for s in spans]
        nearby=" ".join(data[max(line-3,0):line+2])
        likely=self.match(Path(path).stem+" "+" ".join(s["name"] for s in scopes)+" "+nearby)
        anchor=self.anchor_hit(row)
        direct=anchor["start"]<=line<=anchor["end"] and "symbol" in anchor
        return dict(span_features=self.links.get(row["id"],[]) if direct else [],
                    **self.hit(row,line,line,"file membership; line applicability requires review"),
                    source=data[line-1][:500],scopes=scopes,
                    candidates=[k for k in likely if k not in self.links.get(row["id"],[])][:3])

    def match(self,query):
        q=set(tokens(query))
        scores=[]
        for key,(title,aliases) in self.catalog.items():
            label=set(tokens(title))
            shared=q & (label|set(tokens(aliases)))
            if len(shared)>=2 or query.lower()==key:
                scores.append((-(len(shared)+len(q&label)+100*(query.lower()==key)),key))
        return [k for _,k in sorted(scores)]

    def lexical(self,query,k=10,repo=None,kind=None):
        words=tokens(query)
        if not words:
            return []
        clauses=["chunks MATCH ?"]
        args=[" OR ".join('"'+w+'"' for w in words)]
        for key,value in [("repo",repo),("kind",kind)]:
            if value:
                clauses.append(key+"=?")
                args.append(value)
        sql="""SELECT f.*,c.start,bm25(chunks,0,0,8,4,1) AS cost
                 FROM chunks c CROSS JOIN files f ON f.id=c.file WHERE """+" AND ".join(clauses)
        sql+=" ORDER BY cost,repo,path,start LIMIT ?"
        result=[]
        seen=set()
        for row in self.db.execute(sql,(*args,max(150,12*k))):
            if row["id"] not in seen:
                seen.add(row["id"])
                result.append(self.hit(row,row["start"],row["start"],"BM25 block start (40 lines)"))
                if len(result)==k:
                    break
        return result

    def find(self,query,k=10,repo=None,kind="code"):
        picks=[]
        if kind in ("code",None):
            for key in self.match(query)[:2]:
                picks.extend(r for r in self.feature(key) if not repo or r["repo"]==repo)
        out={}
        for hit in picks+self.lexical(query,k,repo,kind):
            out.setdefault((hit["repo"],hit["path"]),hit)
        return list(out.values())[:k]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["list","feature","code","find","tests"])
    parser.add_argument("query",nargs="?",default="")
    parser.add_argument("--repo")
    parser.add_argument("--line",type=int,default=1)
    parser.add_argument("-k",type=int,default=5,choices=range(1,101),metavar="K")
    args=parser.parse_args()
    s=Search()
    from spark_index.knowledge.registry import Registry,INDEX
    registry=Registry(s) if INDEX.exists() else None
    if args.command=="list":
        out=dict(catalog=s.catalog,missing=s.missing,registered=sorted(registry.by_key) if registry else [])
    elif args.command=="code":
        out=s.code(args.repo,args.query,args.line)
        if registry:
            out["registrations"]=registry.reverse(args.repo,args.query,args.line)
    elif args.command=="feature":
        out=registry.forward(args.query) if registry and ":" in args.query else s.feature(args.query)
    else:
        out=s.find(args.query,args.k,args.repo,"test" if args.command=="tests" else "code")
    print(json.dumps(out,indent=2))


if __name__=="__main__":
    main()

