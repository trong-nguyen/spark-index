"""Operator-supplied local Git mirrors only. Keep internal data outside this working tree."""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time

from spark_index.indexing.indexer import build,DB,CACHE
from spark_index.knowledge.search import Search

ID=re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
PIN=re.compile(r"[a-f0-9]{40}")


def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()


def materialize(manifest):
    scope=manifest["scope"]
    if not ID.fullmatch(scope):
        raise ValueError("invalid scope")
    if Path("scope.txt").exists() and Path("scope.txt").read_text().strip()!=scope:
        raise ValueError("do not mix access scopes")
    CACHE.mkdir(exist_ok=True)
    entries=manifest["repositories"]
    if not entries:
        raise ValueError("empty fleet")
    pins={}
    for spec in entries:
        repo=spec["id"]
        if not ID.fullmatch(repo) or repo in pins:
            raise ValueError("invalid or duplicate repository id")
        if not spec.get("owner") or not spec.get("profile"):
            raise ValueError("owner and profile required")
        sha=spec["commit"]
        if not PIN.fullmatch(sha):
            raise ValueError("full 40-character lowercase commit required")
        source=Path(spec["mirror"])
        if not source.is_absolute() or not source.is_dir():
            raise ValueError("absolute local mirror directory required")
        if git("-C",str(source),"rev-parse","--is-bare-repository")!="true":
            raise ValueError("expected a bare mirror")
        if git("-C",str(source),"cat-file","-t",sha)!="commit":
            raise ValueError("expected a commit")
        url=spec["web"]
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::\d+)?/[\w./-]+",url):
            raise ValueError("expected credential-free HTTPS repository web URL")
        pins[repo]=dict(sha=sha,url=url)
    if Path("sources.json").exists():
        previous=json.loads(Path("sources.json").read_text())
        if set(previous)-set(pins):
            raise ValueError("repository removal requires a clean instance")
        if any(pins[r]["url"]!=s["url"] for r,s in previous.items()):
            raise ValueError("repository identity changed")
    Path("scope.txt").write_text(scope)
    for spec in entries:
        repo=spec["id"]
        sha=spec["commit"]
        target=CACHE/repo
        if not target.exists():
            git("init","--bare","-q",str(target))
        if git("-C",str(target),"rev-parse","--is-bare-repository")!="true":
            raise ValueError("unexpected existing cache")
        git("-C",str(target),"fetch","--quiet","--no-tags","--depth=1",
            str(Path(spec["mirror"]).resolve()),sha)
        git("-C",str(target),"update-ref","refs/heads/pinned",sha)
    return pins


def ingest(file):
    manifest=json.loads(file.read_text(encoding="utf-8-sig"))
    pins=materialize(manifest)
    if not Path("features.psv").exists():
        Path("features.psv").write_text("")
    stats=build(DB,pins,delta=manifest.get("tree_delta",False))
    Path("sources.json").write_text(json.dumps(pins,indent=2,sort_keys=True)+"\n")
    report=dict(scope=manifest["scope"],pins=pins,**stats)
    with Path("runs.jsonl").open("a") as f:
        f.write(json.dumps(report)+"\n")
    print(json.dumps(report,indent=2))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("action",choices=["index","find","code","feature","tests"])
    p.add_argument("query")
    p.add_argument("--repo")
    p.add_argument("--line",type=int,default=1)
    p.add_argument("--limit",type=int,default=5)
    a=p.parse_args()
    file=Path(a.query).resolve() if a.action=="index" else None
    root=a.directory.resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("use an isolated directory outside spark-index")
    if a.action=="index":
        root.mkdir(parents=True,exist_ok=True)
        if any(root.iterdir()) and not (root/"scope.txt").is_file():
            raise ValueError("choose an empty directory for a new instance")
    os.chdir(root)
    if file:
        ingest(file)
        return
    if not Path("scope.txt").is_file():
        raise ValueError("not a managed instance")
    s=Search(catalog=Path("features.psv"))
    if dict((r["repo"],r["sha"]) for r in s.pins.values())!={r:v["sha"] for r,v in json.loads(Path("sources.json").read_text()).items()}:
        raise RuntimeError("incomplete refresh; rerun index")
    if a.action=="code":
        result=s.code(a.repo,a.query,a.line)
    elif a.action=="feature":
        result=s.feature(a.query)
    else:
        result=s.find(a.query,max(1,min(a.limit,50)),a.repo,"test" if a.action=="tests" else "code")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()

