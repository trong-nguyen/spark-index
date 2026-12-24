"""Paired ranking deltas on frozen cases, or fully labelled CI runs at fixed budgets."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean


def paired(rows,block=10,draws=5000):
    # Input is chronological within repository. Preserve local dependence within blocks.
    groups=defaultdict(list)
    for row in rows:
        groups[row["repo"]].append(row["candidate"]-row["baseline"])
    if not groups:
        raise ValueError("no comparable rows")
    rng=random.Random(17)
    pools=[]
    for key in sorted(groups):
        vals=groups[key]
        pools.append([(sum(vals[i:i+block]),len(vals[i:i+block])) for i in range(0,len(vals),block)])
    estimates=[]
    for _ in range(draws):
        sample=[rng.choice(pool) for pool in pools for _ in pool]
        estimates.append(sum(v for v,n in sample)/sum(n for v,n in sample))
    estimates.sort()
    delta=mean(r["candidate"]-r["baseline"] for r in rows)
    return dict(n=len(rows),baseline=round(mean(r["baseline"] for r in rows),5),
                candidate=round(mean(r["candidate"] for r in rows),5),delta=round(delta,5),
                gains=sum(r["candidate"]>r["baseline"] for r in rows),
                losses=sum(r["candidate"]<r["baseline"] for r in rows),
                interval95=[round(estimates[int(q*draws)],5) for q in (.025,.975)],
                block_size=block,draws=draws)


def compare(base,candidate,base_key,candidate_key):
    def load(path):
        rows=json.loads(path.read_text())
        index={(r["repo"],r["sha"]):r for r in rows}
        if len(rows)!=len(index):
            raise ValueError("duplicate cases")
        return index
    left,right=load(base),load(candidate)
    if list(left)!=list(right) or any(left[k]["case_digest"]!=right[k]["case_digest"] or left[k]["targets"]!=right[k]["targets"] for k in left):
        raise ValueError("case order, inputs or labels differ")
    out={}
    for metric in ["hit1","hit5","recall5","mrr"]:
        rows=[dict(repo=k[0],baseline=r[base_key][metric],candidate=right[k][candidate_key][metric])
              for k,r in left.items()]
        out[metric]=paired(rows)
    out["by_repo_hit5"]={r:dict(n=sum(k[0]==r for k in left),
        wins=sum(right[k][candidate_key]["hit5"]>left[k][base_key]["hit5"] for k in left if k[0]==r),
        losses=sum(right[k][candidate_key]["hit5"]<left[k][base_key]["hit5"] for k in left if k[0]==r))
        for r in sorted({k[0] for k in left})}
    out["input_digests"]=[sha256(p.read_bytes()).hexdigest() for p in (base,candidate)]
    return out


def ci(rows,k):
    if k<1 or not rows:
        raise ValueError("need labelled changes and a positive budget")
    pairs=[]
    seen=set()
    totals={}
    for name in ("baseline","candidate"):
        total=cost=count=possible=failures=detected=breaking=caught=0
        severe_misses=[]
        for i,r in enumerate(rows):
            key=(r["repo"],r["change"])
            if name=="baseline":
                if key in seen:
                    raise ValueError("duplicate change")
                seen.add(key)
                pairs.append({"repo":key[0]})
            pool=r["targets"]
            ranked=r[name]
            if not pool or not r["complete"] or not set(ranked)<=set(pool) or len(set(ranked))!=len(ranked):
                raise ValueError("incomplete or invalid independent run")
            if any(t["outcome"] not in ("pass","regression") or not (0<t["cpu_s"]<float("inf"))
                   for t in pool.values()):
                raise ValueError("unadjudicated outcome or invalid cost")
            bad={t for t in pool if pool[t]["outcome"]=="regression"}
            selected=set(ranked[:k])
            if not set(r["mandatory"])<=selected:
                raise ValueError("mandatory suite omitted or over budget")
            severe_misses.extend([list(key)+[t] for t in sorted(bad-selected) if pool[t].get("critical")])
            total+=sum(t["cpu_s"] for t in pool.values())
            cost+=sum(pool[t]["cpu_s"] for t in ranked[:k])
            possible+=len(pool)
            count+=len(selected)
            failures+=len(bad)
            detected+=len(bad&selected)
            if bad:
                breaking+=1
                hit=int(bool(bad&selected))
                pairs[i][name]=hit
                caught+=hit
        totals[name]=dict(changes=len(rows),breaking=breaking,caught=caught,
            change_recall=caught/breaking if breaking else None,
            failing_tests=failures,detected=detected,test_recall=detected/failures if failures else None,
            selection_rate=count/possible,cpu_share=cost/total,critical_misses=severe_misses)
    valid=[r for r in pairs if "baseline" in r]
    totals["change_recall_delta"]=paired(valid) if valid else None
    return totals


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",type=Path)
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--base-key",default="fusion")
    parser.add_argument("--candidate-key",default="model")
    parser.add_argument("--ci",type=Path)
    parser.add_argument("-k",type=int,default=5)
    args=parser.parse_args()
    if args.ci:
        output=ci(json.loads(args.ci.read_text()),args.k)
    elif args.base and args.candidate:
        output=compare(args.base,args.candidate,args.base_key,args.candidate_key)
    else:
        if args.base or args.candidate:
            parser.error("supply both files")
        output={}
        for name in ("code","test"):
            path=Path(".cache")/(name+"-outcomes.json")
            output[name]=compare(path,path,args.base_key,args.candidate_key)
    print(json.dumps(output,indent=2))

