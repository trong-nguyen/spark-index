"""Thirty real points in history. Count and measure reusable syntax, never compiled semantics."""
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import sqlite3
import time
from spark_index.ml.history import HISTORY
from spark_index.indexing.indexer import blobs,extract,tree,CACHE

OFFSETS=(0,25,50,75,100,120)


def connect(file):
    db=sqlite3.connect(file)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS parses(
            oid TEXT,lang TEXT,parser TEXT,fingerprint TEXT,
            declarations INTEGER,chunks INTEGER,issue TEXT,PRIMARY KEY(oid,lang,parser));
    """)
    return db


def parse(record):
    meta,decl,blocks=extract(record)
    # Keep path, kind, and filename boost outside the shared syntax identity.
    stable=[meta[3:],decl,[(a,c,d) for a,b,c,d in blocks]]
    digest=sha256(json.dumps(stable,separators=(",",":")).encode()).hexdigest()
    return meta[2],meta[3],digest,len(decl),len(blocks),meta[-1]


def run(file):
    db=connect(file)
    parser=sha256(Path("spark_index/indexing/indexer.py").read_bytes().replace(b"\r\n",b"\n")+
                  Path("requirements.txt").read_bytes().replace(b"\r\n",b"\n")).hexdigest()
    history=json.loads(HISTORY.read_text())
    report=[]
    unique=set()
    start=time.monotonic()
    cached=set(db.execute("SELECT oid,lang FROM parses WHERE parser=?",(parser,)).fetchall())
    with db, ProcessPoolExecutor(max_workers=6) as pool:
        for offset in OFFSETS:
            for repo,rows in sorted(history.items()):
                sha=rows[offset]["sha"]
                inputs=list(tree(repo,sha))
                pending=[]
                for path,oid,lang in inputs:
                    unique.add((oid,lang))
                    if (oid,lang) not in cached:
                        pending.append((path,oid,lang))
                        cached.add((oid,lang))
                source=blobs(repo,pending)
                while batch:=list(islice(source,192)):
                    db.executemany("INSERT INTO parses VALUES(?,?,?,?,?,?,?)",
                        [(oid,lang,parser,digest,n,m,issue)
                         for (_,oid,lang,_),(_,_,digest,n,m,issue)
                         in zip(batch,pool.map(parse,batch,chunksize=4))])
                report.append(dict(offset=offset,repo=repo,sha=sha,inputs=len(inputs),parsed=len(pending)))
    db.close()
    total=sum(r["inputs"] for r in report)
    return dict(snapshot_count=len(report),inputs=total,distinct=len(unique),
                reusable_fraction=round(1-len(unique)/total,5),
                parsed=sum(r["parsed"] for r in report),seconds=round(time.monotonic()-start,2),
                snapshots=report)


if __name__=="__main__":
    file=CACHE/"reuse.sqlite"
    cold=run(file)
    warm=run(file)
    assert warm["parsed"]==0
    assert cold["distinct"]==warm["distinct"]
    cold["cached_seconds"]=warm["seconds"]
    print({k:v for k,v in cold.items() if k!="snapshots"})
    Path("reports/pilot/reuse-results.json").write_text(json.dumps(cold,indent=2)+"\n")

