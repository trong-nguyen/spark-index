"""Incremental source index. No checkout, build, imports or execution of indexed code."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import importlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import time

from spark_index.indexing.fetch import CACHE, LOCK

DB = CACHE / "index.sqlite"
LANGS = {".scala":"scala", ".java":"java", ".py":"python",
         ".cc":"cpp", ".cpp":"cpp", ".cxx":"cpp", ".h":"cpp", ".hpp":"cpp"}
TEXT = {".sql", ".md", ".proto", ".thrift", ".rst", ".sbt", ".conf", ".cmake"}
DECL = set("""class_definition object_definition trait_definition function_definition
function_declaration method_declaration class_declaration interface_declaration
constructor_declaration class_specifier struct_specifier enum_declaration""".split())
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
TEST = re.compile(r"(^|/)(tests?|testing|it|suites|test_[^/]+)(/|$)|(?:Test|Tests|Suite|Spec)\.")
SCHEMA = """
CREATE TABLE IF NOT EXISTS pins(repo TEXT PRIMARY KEY, sha TEXT, url TEXT);
CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY,repo TEXT,path TEXT,blob TEXT,
 kind TEXT,lang TEXT,issue TEXT,UNIQUE(repo,path));
CREATE TABLE IF NOT EXISTS symbols(file INTEGER,name TEXT,start INTEGER,end INTEGER);
CREATE INDEX IF NOT EXISTS spans ON symbols(file,start,end);
CREATE INDEX IF NOT EXISTS symname ON symbols(name COLLATE NOCASE);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(file UNINDEXED,start UNINDEXED,
 title,decl,body,tokenize='unicode61');
CREATE TABLE IF NOT EXISTS owned(file INTEGER,chunk INTEGER,PRIMARY KEY(file,chunk));
"""


def terms(s):
    return " ".join(re.findall(r"[a-z0-9]+", CAMEL.sub(" ",s).lower()))


def git_bytes(repo, *args):
    return subprocess.check_output(["git","-C",str(CACHE/repo),*args])


def tree(repo, sha):
    for record in git_bytes(repo,"ls-tree","-rz",sha).split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t",1)
        mode, kind, oid = meta.decode().split()
        path = path.decode("utf8", "replace")
        ext = Path(path).suffix.lower()
        if mode.startswith("100") and (ext in LANGS or ext in TEXT):
            yield path, oid, LANGS.get(ext,ext[1:])


def blobs(repo, pending):
    proc = subprocess.Popen(["git","-C",str(CACHE/repo),"cat-file","--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for path, oid, lang in pending:
            proc.stdin.write((oid+"\n").encode())
            proc.stdin.flush()
            got, obj, size = proc.stdout.readline().split()
            buf = proc.stdout.read(int(size))
            if got.decode()!=oid or obj!=b"blob" or proc.stdout.read(1)!=b"\n":
                raise ValueError(path)
            yield path,oid,lang,buf
    finally:
        proc.stdin.close()
        proc.stdout.close()
        if proc.wait():
            raise RuntimeError("cat-file failed")


@lru_cache(None)
def parser(lang):
    from tree_sitter import Language, Parser
    return Parser(Language(importlib.import_module("tree_sitter_"+lang).language()))


def declarations(buf,lang):
    root = parser(lang).parse(buf).root_node
    stack = [root]
    rows = []
    while stack:
        node = stack.pop()
        if node.type in DECL:
            target = node
            name = node.child_by_field_name("name")
            while not name and (target := target.child_by_field_name("declarator")):
                if target.type in ("identifier","field_identifier","qualified_identifier"):
                    name = target
            if name:
                rows.append((name.text.decode(errors="replace")[:256],node.start_point.row+1,
                             node.end_point.row+int(node.end_point.column>0)))
        stack.extend(reversed(node.named_children))
    return rows, "partial_parse" if root.has_error else ""


def extract(item):
    path,oid,lang,buf = item
    kind = "test" if TEST.search(path) else "code" if lang in LANGS.values() else "doc"
    if len(buf)>2_000_000 or b"\x00" in buf:
        return (path,oid,kind,lang,"oversize_or_binary"), [], []
    decl,issue = declarations(buf,lang) if lang in LANGS.values() else ([], "")
    lines = buf.decode(errors="replace").split("\n")
    title = terms(Path(path).stem)
    chunks = []
    by_block = {}
    for name,start,end in decl:
        by_block.setdefault((start-1)//40,[]).append(terms(name))
    for i in range(0,len(lines),40):
        body = terms(" ".join(lines[i:i+40]))
        if body:
            chunks.append((i+1,title," ".join(by_block.get(i//40,[])),body))
    return (path,oid,kind,lang,issue),decl,chunks


def remove(db, fid):
    db.execute("DELETE FROM chunks WHERE rowid IN (SELECT chunk FROM owned WHERE file=?)",(fid,))
    db.execute("DELETE FROM owned WHERE file=?",(fid,))
    db.execute("DELETE FROM symbols WHERE file=?",(fid,))
    db.execute("DELETE FROM files WHERE id=?",(fid,))


def plan(db,repo,spec,delta):
    previous=db.execute("SELECT sha,url FROM pins WHERE repo=?",(repo,)).fetchone()
    if delta and previous and previous[1]==spec["url"]:
        if previous[0]==spec["sha"]:
            return {},[],"unchanged"
        from spark_index.indexing.delta_inventory import diff_records
        try:
            # No mutations until the entire delta and all preimages have been checked.
            old={}
            pending=[]
            for path,preimage,entry in diff_records(repo,previous[0],spec["sha"]):
                current=db.execute("SELECT id,blob FROM files WHERE repo=? AND path=?",
                                   (repo,path)).fetchone()
                if preimage!=(current[1] if current else None):
                    raise ValueError("preimage mismatch")
                if current:
                    old[path]=current
                if entry:
                    pending.append((path,*entry))
            return old,pending,"tree_delta"
        except (ValueError,subprocess.CalledProcessError):
            # Missing base object, broken preimage or unrepresentable pathname.
            pass
    old={p:(i,b) for i,p,b in db.execute("SELECT id,path,blob FROM files WHERE repo=?",(repo,))}
    return old,tree(repo,spec["sha"]),"full"


def update(db,repo,spec,pool,delta=False):
    tic = time.perf_counter()
    old,entries,mode=plan(db,repo,spec,delta)
    pending = []
    for path,oid,lang in entries:
        prev = old.pop(path,None)
        if prev and prev[1]==oid:
            continue
        if prev:
            remove(db,prev[0])
        pending.append((path,oid,lang))
    for fid,_ in old.values():
        remove(db,fid)
    from itertools import islice
    source = blobs(repo,pending)
    while batch := list(islice(source,192)):
        for meta,decl,chunks in pool.map(extract,batch,chunksize=4):
            fid = db.execute("INSERT INTO files(repo,path,blob,kind,lang,issue) VALUES(?,?,?,?,?,?)",
                             (repo,*meta)).lastrowid
            db.executemany("INSERT INTO symbols VALUES(?,?,?,?)",[(fid,*r) for r in decl])
            for chunk in chunks:
                cid = db.execute("INSERT INTO chunks VALUES(?,?,?,?,?)",(fid,*chunk)).lastrowid
                db.execute("INSERT INTO owned VALUES(?,?)",(fid,cid))
    db.execute("INSERT OR REPLACE INTO pins VALUES(?,?,?)",(repo,spec["sha"],spec["url"]))
    return dict(repo=repo,mode=mode,extracted=len(pending),deleted=len(old),seconds=round(time.perf_counter()-tic,3))


def build(path=DB,pins=None,workers=6,delta=False):
    pins = pins or json.loads(LOCK.read_text())
    start = time.perf_counter()
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    db.execute("PRAGMA cache_size=-262144")
    stats = []
    with db, ProcessPoolExecutor(workers) as pool:
        for repo,spec in sorted(pins.items()):
            stats.append(update(db,repo,spec,pool,delta))
            print(stats[-1],flush=True)
    totals = {t:db.execute("SELECT count(*) FROM "+t).fetchone()[0]
              for t in ("files","symbols","owned")}
    issues = dict(db.execute("SELECT issue,count(*) FROM files GROUP BY issue"))
    db.close()
    return dict(stages=stats,totals=totals,issues=issues,bytes=path.stat().st_size,
                seconds=round(time.perf_counter()-start,3))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",type=Path,default=DB)
    p.add_argument("--report",type=Path)
    p.add_argument("--delta",action="store_true")
    opts=p.parse_args()
    result=build(opts.db,delta=opts.delta)
    print(result)
    if opts.report:
        opts.report.write_text(json.dumps(result,indent=2)+"\n")

