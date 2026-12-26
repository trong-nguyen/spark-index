"""Replay historical revisions in a private database. Never change upstream refs or CI."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import time

from spark_index.indexing.indexer import build, CACHE, DB, git_bytes, LOCK

QUERIES = [
    "SELECT repo,sha,url FROM pins ORDER BY repo",
    "SELECT repo,path,blob,kind,lang,issue FROM files ORDER BY repo,path",
    """SELECT repo,path,name,start,end FROM files f JOIN symbols s ON f.id=s.file
       ORDER BY repo,path,start,end,name""",
    """SELECT repo,path,start,title,decl,body FROM files f CROSS JOIN owned o ON o.file=f.id
       CROSS JOIN chunks c ON c.rowid=o.chunk ORDER BY repo,path,start""",
]


def digest(path):
    db = sqlite3.connect(path)
    hasher = sha256()
    for sql in QUERIES:
        for row in db.execute(sql):
            hasher.update(json.dumps(row,separators=(",",":")).encode()+b"\n")
    db.close()
    return hasher.hexdigest()


def revisions(pins, steps):
    schedule = {}
    for repo,spec in pins.items():
        ids = git_bytes(repo,"rev-list","--first-parent",f"--max-count={steps+1}",spec["sha"])
        schedule[repo] = list(reversed(ids.decode().splitlines()))
        if len(schedule[repo]) != steps+1:
            raise ValueError(f"fetch at least {steps+1} commits for {repo}")
    return schedule


def run(steps, interval, label):
    pins = json.loads(LOCK.read_text())
    schedule = revisions(pins,steps)
    out = CACHE/(label+".jsonl")
    target = CACHE/(label+".sqlite")
    if target.exists() or out.exists() or target==DB:
        raise FileExistsError(label)
    origin = time.monotonic()
    for i in range(steps+1):
        time.sleep(max(0,origin+interval*i-time.monotonic()))
        view = {r:dict(spec,sha=schedule[r][i]) for r,spec in pins.items()}
        stats = build(target,view)
        row = dict(step=i,elapsed=round(time.monotonic()-origin,2),
                   commits={r:s["sha"] for r,s in view.items()},**stats)
        if i==steps:
            row["digest"] = digest(target)
            row["reference"] = digest(DB)
            row["matched"] = row["digest"]==row["reference"]
        with out.open("a",encoding="utf8") as f:
            f.write(json.dumps(row)+"\n")
        print(i,stats["seconds"],row.get("matched"),flush=True)
    if not row["matched"]:
        raise RuntimeError("incremental content diverged from the pinned reference")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--steps",type=int,default=3)
    parser.add_argument("--interval",type=float,default=0)
    parser.add_argument("--label",default="replay")
    opt=parser.parse_args()
    if not opt.label.isidentifier() or opt.steps<1:
        parser.error("use a new simple label and a positive step count")
    run(opt.steps,opt.interval,opt.label)


