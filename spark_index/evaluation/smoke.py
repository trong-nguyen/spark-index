import json
from pathlib import Path
import statistics
import time
from spark_index.app.pilot import Pilot


def run():
    obj=Pilot()
    results=[]
    for key,repo in [("decimal-sum","spark"),("deletion-vector","delta"),
                     ("broadcast","gluten"),("spill","velox"),("interactive","livy")]:
        anchor=next(r for r in obj.lookup(key) if r["repo"]==repo)
        for kind in ("code","test"):
            args=[obj.search.catalog[key][0],[]] if kind=="code" else ["",[anchor["path"]]]
            timings=[]
            first=None
            for _ in range(6):
                start=time.perf_counter()
                hits=obj.ranked(repo,*args)
                timings.append(1000*(time.perf_counter()-start))
                assert len(hits)==5 and all(h["repo"]==repo and h["kind"]==kind for h in hits)
                if first is not None:
                    assert first==hits
                first=hits
            row=dict(repo=repo,kind=kind,key=key,init_ms=round(timings[0],1),
                     warm_median_ms=round(statistics.median(timings[1:]),2),
                     top=hits[0]["path"],prior_only=hits[0]["prior_only"])
            print(repo,kind,row["warm_median_ms"],Path(row["top"]).name,flush=True)
            results.append(row)
    Path("reports/pilot/pilot-timings.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__=="__main__":
    run()

