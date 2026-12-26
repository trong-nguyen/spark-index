"""Collect public first-parent change labels and rebuild a frozen pre-evaluation snapshot."""
import json
import re
import subprocess
from pathlib import Path
from spark_index.indexing.indexer import CACHE, LOCK, build, git_bytes

CUTOFF=120
COUNT=400
HISTORY=CACHE/"history.json"
BASE=CACHE/"baseline.sqlite"


def mine(repo,sha):
    data=git_bytes(repo,"log","--first-parent","--diff-merges=first-parent",
                   "--no-renames","--format=%x00%H%x09%s","--name-only",f"-{COUNT}",sha)
    out=[]
    for change in data.decode(errors="replace").split("\0")[1:]:
        message,*paths=change.strip().splitlines()
        rev,title=message.split("\t",1)
        title=re.sub(r"\[.*?\]|\(#\d+\)|\b[A-Z]+-\d+\b"," ",title)
        out.append(dict(sha=rev,title=title.strip(),paths=sorted(p for p in paths if p.strip())))
    if len(out)!=COUNT:
        raise ValueError(f"Fetch {COUNT+1} first-parent commits for {repo} using --history")
    return out


def collect():
    pins=json.loads(LOCK.read_text())
    records={}
    baseline={}
    for repo,spec in pins.items():
        rows=mine(repo,spec["sha"])
        records[repo]=rows
        baseline[repo]=dict(spec,sha=rows[CUTOFF]["sha"])
        print(repo,len(rows),baseline[repo]["sha"],flush=True)
    HISTORY.write_text(json.dumps(records))
    return baseline


if __name__=="__main__":
    print(build(BASE,collect()))

