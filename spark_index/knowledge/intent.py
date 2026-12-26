"""Bidirectional historical associations via Git first-parent blame, never feature proof."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sqlite3
import time
from spark_index.indexing.indexer import CACHE,git_bytes,terms
from spark_index.ml.history import HISTORY,COUNT
from spark_index.knowledge.search import Search,tokens

HDB=CACHE/"intent.sqlite"


def blame(args):
    repo,sha,path=args
    data=git_bytes(repo,"--literal-pathspecs","blame","--first-parent","--incremental",
                   f"{sha}~{COUNT}..{sha}","--",path)
    return [(repo,path,int(start),int(start)+int(n)-1,rev.decode())
            for rev,start,n in re.findall(rb"^([0-9a-f]{40}) \d+ (\d+) (\d+)$",data,re.M)]


def build_intent():
    start=time.monotonic()
    s=Search()
    history=json.loads(HISTORY.read_text())
    db=sqlite3.connect(HDB)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS bases(repo TEXT PRIMARY KEY,sha TEXT);
        CREATE TABLE IF NOT EXISTS spans(repo TEXT,path TEXT,start INTEGER,end INTEGER,sha TEXT,
            PRIMARY KEY(repo,path,start));
        CREATE INDEX IF NOT EXISTS revision ON spans(repo,sha);
        CREATE VIRTUAL TABLE IF NOT EXISTS titles USING fts5(repo UNINDEXED,sha UNINDEXED,
            title UNINDEXED,words);
    """)
    report={}
    with ThreadPoolExecutor(5) as pool:
        for repo,rows in history.items():
            sha=s.pins[repo]["sha"]
            if sha!=rows[0]["sha"]:
                raise ValueError("Refresh history first")
            titles=git_bytes(repo,"log","--first-parent",f"-{COUNT}","--format=%H%x09%s",sha)
            labels=dict(row.split("\t",1) for row in titles.decode(errors="replace").splitlines())
            assert set(labels)=={r["sha"] for r in rows}
            paths={path for r in rows for path in r["paths"]}
            files=[(repo,sha,p) for p, in s.db.execute(
                "SELECT path FROM files WHERE repo=? AND issue!='oversize_or_binary' ORDER BY path",
                (repo,)) if p in paths]
            with db:
                for table in ["spans","titles","bases"]:
                    db.execute("DELETE FROM "+table+" WHERE repo=?",(repo,))
                db.execute("INSERT INTO bases VALUES(?,?)",(repo,sha))
                db.executemany("INSERT INTO titles VALUES(?,?,?,?)",
                    [(repo,k,t,terms(t)) for k,t in labels.items()])
                for result in pool.map(blame,files):
                    db.executemany("INSERT INTO spans VALUES(?,?,?,?,?)",
                                   [r for r in result if r[-1] in labels])
            spans,lines,revs=db.execute("""SELECT count(*),sum(end-start+1),count(distinct sha)
              FROM spans WHERE repo=?""",(repo,)).fetchone()
            report[repo]=dict(files_checked=len(files),spans=spans,lines=lines,changes=revs)
            print(repo,report[repo],flush=True)
    db.close()
    s.close()
    report["seconds"]=round(time.monotonic()-start,2)
    Path("reports/pilot/intent-results.json").write_text(json.dumps(report,indent=2)+"\n")


class Intent:
    def __init__(self,search):
        self.search=search
        self.db=sqlite3.connect(HDB.resolve().as_uri()+"?mode=ro",uri=True)
        if dict(self.db.execute("SELECT repo,sha FROM bases"))!={r:p["sha"] for r,p in search.pins.items()}:
            raise RuntimeError("Stale intent index. Run python -m spark_index.knowledge.intent")

    def association(self,repo,sha,title,path,start,end):
        row=self.search.db.execute("SELECT * FROM files WHERE repo=? AND path=?",(repo,path)).fetchone()
        hit=self.search.hit(row,start,end,"last change on first-parent history")
        hit.update(title=title,change=sha,commit=self.search.pins[repo]["url"].removesuffix(".git")+"/commit/"+sha)
        return hit

    def reverse(self,repo,path,line):
        sql="""SELECT s.repo,s.sha,t.title,path,start,end FROM spans s JOIN titles t
            ON t.repo=s.repo AND t.sha=s.sha WHERE s.repo=? AND s.path=? AND s.start<=? AND s.end>=?"""
        return [self.association(*r) for r in self.db.execute(sql,(repo,path,line,line))]

    def find(self,query,k=10):
        words=tokens(query)
        if not words:
            return []
        hits=[]
        expr=" OR ".join('"'+w+'"' for w in words)
        if re.fullmatch(r"[A-Za-z]+-\d+",query):
            expr=" AND ".join('"'+w+'"' for w in words)
        sql="""SELECT repo,sha,title FROM titles WHERE titles MATCH ?
               ORDER BY bm25(titles),repo,sha LIMIT 60"""
        for repo,sha,title in self.db.execute(sql,(expr,)):
            for path,a,b in self.db.execute("""SELECT path,start,end FROM spans WHERE repo=? AND sha=?
                                            ORDER BY path,start LIMIT 4""",(repo,sha)):
                hits.append(self.association(repo,sha,title,path,a,b))
                if len(hits)==k:
                    return hits
        return hits


if __name__=="__main__":
    import sys
    if len(sys.argv)==1:
        build_intent()
    else:
        print(json.dumps(Intent(Search()).find(" ".join(sys.argv[1:])),indent=2))
