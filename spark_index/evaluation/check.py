"""Verify catalog landmarks against the pinned blobs, bidirectionally."""
import json
import statistics
import time
from pathlib import Path
from spark_index.knowledge.search import Search


def check():
    s=Search()
    assert not s.missing,s.missing
    timings=[]
    count=0
    for key in sorted(s.catalog):
        hits=s.feature(key)
        assert hits,key
        for hit in hits:
            assert "symbol" in hit,hit
            begin=time.perf_counter()
            reverse=s.code(hit["repo"],hit["path"],hit["start"])
            timings.append(1000*(time.perf_counter()-begin))
            assert key in reverse["span_features"],hit
            assert any(scope["name"]==hit["symbol"] for scope in reverse["scopes"]),hit
            count+=1
    assert not s.code("spark",s.feature("decimal-sum")[0]["path"],1)["span_features"]
    assert s.find("decimal sum overflow")[0]["repo"]=="spark"
    result=dict(features=len(s.catalog),references=count,files=len(s.links),
                reverse_median_ms=round(statistics.median(timings),2),
                reverse_p95_ms=round(statistics.quantiles(timings,n=100)[94],2))
    s.close()
    return result


if __name__=="__main__":
    print(json.dumps(check(),indent=2))
