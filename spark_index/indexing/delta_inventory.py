"""Benchmark a manifest-delta interface before moving it into the ingestion path."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import median
import time

from spark_index.ml.history import HISTORY,CUTOFF
from spark_index.indexing.indexer import git_bytes,tree,LANGS,TEXT


def inventory(repo,sha):
    return {path:(oid,lang) for path,oid,lang in tree(repo,sha)}


def diff_records(repo,base,head):
    raw=git_bytes(repo,"diff-tree","--no-commit-id","--no-renames","--no-abbrev",
                  "--raw","-r","-z",base,head)
    records=iter(raw.split(b"\0"))
    for meta in records:
        if not meta:
            continue
        before,after,old,new,status=meta.split()
        path=next(records).decode("utf-8","strict")
        ext=Path(path).suffix.lower()
        if ext not in LANGS and ext not in TEXT:
            continue
        yield (path,old.decode() if before.startswith(b":100") else None,
               (new.decode(),LANGS.get(ext,ext[1:])) if after.startswith(b"100") else None)


def apply(state,records):
    # A caller checks its manifest parent and commits this small patch atomically.
    patch={}
    for path,previous,new in records:
        if path in patch or state.get(path,(None,None))[0]!=previous:
            raise ValueError("unexpected preimage; rebuild manifest")
        patch[path]=new
    for name,entry in patch.items():
        if entry is None:
            state.pop(name,None)
        else:
            state[name]=entry
    return len(patch)


def bench(item):
    repo,rows=item
    revs=[row["sha"] for row in reversed(rows[:CUTOFF+1])]
    state=inventory(repo,revs[0])
    result=[]
    for i,(base,head) in enumerate(zip(revs,revs[1:])):
        def full():
            return inventory(repo,head)
        def delta():
            return apply(state,diff_records(repo,base,head))
        row=dict(step=i+1,head=head)
        for fn in ([full,delta] if i%2 else [delta,full]):
            start=time.perf_counter()
            value=fn()
            row[fn.__name__]=round((time.perf_counter()-start)*1000,3)
            if fn==full:
                reference=value
            else:
                row["changed"]=value
        if state!=reference:
            raise RuntimeError((repo,head,"inventory mismatch"))
        row["files"]=len(reference)
        result.append(row)
    return repo,result


def summary(rows):
    stats=dict(updates=len(rows),delta_paths=sum(r["changed"] for r in rows),
               full_paths=sum(r["files"] for r in rows))
    for name in ("full","delta"):
        times=sorted(r[name] for r in rows)
        stats[name+"_median_ms"]=round(median(times),3)
        stats[name+"_p95_ms"]=times[(95*len(times)+99)//100-1]
    stats["faster"]=sum(r["delta"]<r["full"] for r in rows)
    return stats


if __name__=="__main__":
    history=json.loads(HISTORY.read_text())
    with ThreadPoolExecutor(3) as pool:
        rows=dict(pool.map(bench,sorted(history.items())))
    Path(".cache/inventory-timings.json").write_text(json.dumps(rows))
    report={r:summary(items) for r,items in rows.items()}
    report["overall"]=summary(sum(rows.values(),[]))
    Path("reports/pilot/inventory-results.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report["overall"])

