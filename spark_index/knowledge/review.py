"""Review a pair of materialized snapshots. Keep hypotheses separate from affected declarations."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
from spark_index.indexing.indexer import CACHE, DB, git_bytes
from spark_index.knowledge.registry import Registry,extract
from spark_index.knowledge.search import Search


class Snapshot:
    def __init__(self,path):
        self.search=Search(Path(path))
        self.registry=Registry(self.search,extract(self.search))
        self.files={(r["repo"],r["path"]):r for r in
                    self.search.db.execute("SELECT * FROM files ORDER BY repo,path")}
        self.anchors={}
        for row in self.files.values():
            if row["id"] in self.search.links:
                self.anchors[row["repo"],row["path"]]=self.search.anchor_hit(row)

    def close(self):
        self.search.close()

    def spans(self,repo,path,hunks):
        hits={}
        for a,b in hunks:
            for h in self.registry.reverse(repo,path,a,b):
                hits[h["link"],h["feature"]]=h
            landmark=self.anchors.get((repo,path))
            if landmark and landmark["start"]<=b and landmark["end"]>=a:
                for key in landmark["features"]:
                    hits[landmark["link"],key]=dict(landmark,feature=key)
        return list(hits.values())


def changes(repo,old,new):
    # --no-renames deliberately visits both sides of a move.
    cmd=["diff","--no-ext-diff","--no-textconv","--no-renames",old,new]
    paths=git_bytes(repo,*cmd,"--name-only","-z").split(b"\0")
    result={}
    for p in paths:
        if not p:
            continue
        name=p.decode()
        diff=git_bytes(repo,"--literal-pathspecs",*cmd,"-U0","--",name)
        before,after=[],[]
        for x,n,y,m in re.findall(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@",diff,re.M):
            for target,line,count in [(before,x,n),(after,y,m)]:
                size=int(count or b"1")
                if size:
                    target.append([int(line),int(line)+size-1])
        result[name]=dict(before=before,after=after)
    return result


def review(old,new,repo):
    a=old.registry.data["pins"][repo]
    b=new.registry.data["pins"][repo]
    paths=changes(repo,a,b)
    keys=set()
    tests=[]
    unresolved=[]
    for path,item in paths.items():
        kind=None
        for view,side in [(old,"before"),(new,"after")]:
            row=view.files.get((repo,path))
            if row:
                kind=row["kind"]
                if row["issue"]:
                    item[side+"_issue"]=row["issue"]
            hits=view.spans(repo,path,item[side])
            item[side+"_links"]=hits
            keys.update(h["feature"] for h in hits)
        item["kind"]=kind or "unindexed"
        if kind=="test":
            tests.append(path)
        elif not item["before_links"] and not item["after_links"]:
            unresolved.append(path)
    related={}
    for key in sorted(keys):
        records=new.registry.forward(key) if ":" in key else new.search.feature(key)
        related[key]=[r for r in records if r["repo"]!=repo]
    return dict(repo=repo,base=a,head=b,changed=paths,features=sorted(keys),
                related_candidates=related,changed_tests=tests,unmapped=unresolved,
                safety="Advisory only. Unmapped paths require owner review. Never skip required suites.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("base_db",type=Path)
    p.add_argument("--head-db",type=Path,default=DB)
    args=p.parse_args()
    print(json.dumps(review(Snapshot(args.base_db),Snapshot(args.head_db),args.repo),indent=2))

