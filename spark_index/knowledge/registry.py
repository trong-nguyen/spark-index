"""Pinned registration evidence and separately labelled declaration candidates."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import re
import time
from spark_index.indexing.indexer import CACHE,git_bytes,blobs
from spark_index.knowledge.search import Search

INDEX=CACHE/"registry.json"
RULES=[
 ("spark","/FunctionRegistry.scala","sql",r'^\s*expression\[(?P<sym>\w+)\]\("(?P<name>[^"]+)"'),
 ("spark","/FunctionRegistry.scala","sql",r'^\s*expressionBuilder\("(?P<name>[^"]+)",\s*(?P<sym>\w+)'),
 ("spark","/SQLConf.scala","config",r'\bbuild(?:Static)?Conf(?:FromConfigFile)?(?:\[\w+\])?\("(?P<name>spark\.sql\.[^"]+)"'),
 ("gluten","/ExpressionMappings.scala","sql",r'^\s*Sig\[(?P<sym>\w+)\]\((?P<const>[A-Z0-9_]+)\)'),
 ("gluten","/GlutenConfig.scala","config",r'\bbuild(?:Static)?Conf\("(?P<name>spark\.gluten\.[^"]+)"'),
 ("velox","/sparksql/aggregates/Register.cpp","sql",r'^\s*(?P<sym>register\w+)\(\s*prefix\s*\+\s*"(?P<name>\w+)"'),
 ("delta","/TableFeature.scala","table",r'extends\s+\w*Feature\(\s*(?:name\s*=\s*)?"(?P<name>[\w-]+)"'),
 ("delta","/DeltaSQLConf.scala","config",r'\bbuild(?:Static)?Conf\("(?P<name>[\w.-]+)"'),
 ("livy","/LivyConf.scala","config",r'\bEntry\("(?P<name>livy\.[^"]+)"'),
]


def pin_ids(s):
    return {r:row["sha"] for r,row in s.pins.items()}


def extract(s):
    source={}
    rows=list(s.db.execute("SELECT * FROM files WHERE kind='code' ORDER BY repo,path"))
    def read(r):
        if r["blob"] not in source:
            source[r["blob"]]=git_bytes(r["repo"],"cat-file","blob",r["blob"]).decode(errors="replace")
        return source[r["blob"]]
    native=[(r["path"],r["blob"],"cpp") for r in rows if r["repo"]=="velox"
            and r["path"].startswith("velox/functions/sparksql/") and r["path"].endswith(".cpp")]
    native_text={p:b.decode(errors="replace") for p,_,_,b in blobs("velox",native)}
    constants={}
    for r in rows:
        if r["repo"]=="gluten" and r["path"].endswith("/ExpressionNames.scala"):
            for line,txt in enumerate(read(r).split("\n"),1):
                m=re.search(r'^\s*final val (\w+)\s*=\s*"([^"]+)"',txt)
                if m:
                    constants[m[1]]=(m[2],r,line)
    facts=[]
    skipped=[]
    for repo,suffix,category,pattern in RULES:
        for row in rows:
            if row["repo"]!=repo or not row["path"].endswith(suffix):
                continue
            data=read(row)
            for match in re.finditer(pattern,data,re.M):
                start=match.start()+len(match[0])-len(match[0].lstrip())
                line=data.count("\n",0,start)+1
                if data[data.rfind("\n",0,start)+1:start].strip().startswith(("//","*")):
                    continue
                groups=match.groupdict()
                name=groups.get("name")
                if groups.get("const"):
                    if groups["const"] not in constants:
                        skipped.append(groups["const"])
                        continue
                    name,definition,num=constants[groups["const"]]
                    facts.append(("sql:"+name,definition,num,num,"constant",groups["const"]))
                if repo=="delta" and category=="config":
                    name="spark.databricks.delta."+name
                key=category+":"+name
                symbol=groups.get("sym","")
                end=data.count("\n",0,match.end())+1
                facts.append((key,row,line,end,"registration",symbol))
                if symbol:
                    # Gluten Sig[T] refers to an imported Spark expression, not local implementation.
                    target="spark" if repo=="gluten" else repo
                    candidates=s.db.execute("""SELECT f.*,s.start,s.end FROM symbols s
                        JOIN files f ON f.id=s.file WHERE s.name=? COLLATE NOCASE AND s.name=? AND
                        f.repo=? AND f.kind='code' ORDER BY f.path,s.start""",(symbol,symbol,target))
                    for c in candidates:
                        path=c["path"]
                        if target=="spark" and s.db.execute(
                            "SELECT 1 FROM symbols WHERE file=? AND start<? AND end>=? LIMIT 1",
                            (c["id"],c["start"],c["end"])).fetchone():
                            continue
                        if target=="spark" and not (path.startswith("sql/catalyst/") and path.endswith(".scala")):
                            continue
                        if target=="velox" and "/sparksql/aggregates/" not in path:
                            continue
                        facts.append((key,c,c["start"],c["end"],"symbol candidate",symbol))
    existing={(r["path"],key) for key,r,*_ in facts}
    for row in rows:
        path=row["path"]
        if row["repo"]!="velox" or path not in native_text:
            continue
        for line,txt in enumerate(native_text[path].splitlines(),1):
            if txt.strip().startswith(("//","*")):
                continue
            for name in re.findall(r'\bprefix\s*\+\s*"(\w+)"(?!\s*\+)',txt):
                key="sql:"+name
                if (path,key) not in existing:
                    facts.append((key,row,line,line,"native name candidate",""))
    unique=sorted(set((key,r["repo"],r["path"],a,b,k,sym) for key,r,a,b,k,sym in facts))
    return dict(pins=pin_ids(s),facts=unique,unresolved=sorted(set(skipped)))


class Registry:
    def __init__(self,s,data=None):
        self.s=s
        self.data=data or json.loads(INDEX.read_text())
        if self.data["pins"]!=pin_ids(s):
            raise ValueError("Stale registry. Run python -m spark_index.knowledge.registry")
        self.by_key=defaultdict(list)
        self.by_path=defaultdict(list)
        for fact in self.data["facts"]:
            self.by_key[fact[0]].append(fact)
            self.by_path[fact[1],fact[2]].append(fact)

    def format(self,fact):
        key,repo,path,a,b,reason,sym=fact
        row=self.s.db.execute("SELECT * FROM files WHERE repo=? AND path=?",(repo,path)).fetchone()
        return dict(**self.s.hit(row,a,b,reason),feature=key,symbol=sym)

    def forward(self,key):
        return [self.format(f) for f in self.by_key.get(key,())]

    def reverse(self,repo,path,start,end=None):
        return [self.format(f) for f in self.by_path.get((repo,path),())
                if f[3]<=(end or start) and start<=f[4]]


if __name__=="__main__":
    begin=time.perf_counter()
    s=Search()
    data=extract(s)
    reg=Registry(s,data)
    for key,repo,path,a,b,kind,sym in data["facts"]:
        assert any(v["feature"]==key for v in reg.reverse(repo,path,a))
    assert {"spark","gluten","velox"}=={r["repo"] for r in reg.forward("sql:sum")}
    INDEX.write_text(json.dumps(data,sort_keys=True))
    report=dict(keys=len(reg.by_key),edges=len(data["facts"]),unresolved=data["unresolved"],
                registrations=dict(Counter(r for _,r,_,_,_,k,_ in data["facts"] if k=="registration")),
                categories=dict(Counter(k.split(":")[0] for k in reg.by_key)),
                seconds=round(time.perf_counter()-begin,3))
    print(report)
    Path("reports/pilot/registry-results.json").write_text(json.dumps(report,indent=2)+"\n")

