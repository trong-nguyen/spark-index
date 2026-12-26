"""Export two public review records from the shadow journal, including a miss."""
from pathlib import Path
import json
from spark_index.ml.history import HISTORY
from spark_index.indexing.indexer import CACHE,git_bytes

EXAMPLES=[("spark",67),("spark",77)]


def export():
    history=json.loads(HISTORY.read_text())
    output={}
    for repo,n in EXAMPLES:
        record=json.loads((CACHE/"walk"/f"{n:03}.json").read_text())
        part=record["results"][repo]
        detail=part["review"]
        sha=detail["head"]
        title=git_bytes(repo,"show","-s","--format=%s",sha).decode().strip()
        links=[]
        for path,item in detail["changed"].items():
            for side in ("before","after"):
                for hit in item[side+"_links"]:
                    links.append({k:hit[k] for k in ("feature","repo","path","start","end","link","evidence")}|dict(side=side))
        output[sha[:8]]=dict(title=title,repo=repo,base=detail["base"],head=sha,
                url=record["pins"][repo]["url"].removesuffix(".git"),
                changed_count=len(detail["changed"]),unmapped=detail["unmapped"],
                features=detail["features"],links=links,
                related=detail["related_candidates"],test=part["test"])
    assert {x["test"]["boosted_hit"] for x in output.values()}=={True,False}
    Path("reports/pilot/examples.json").write_text(json.dumps(output,indent=2)+"\n")


if __name__=="__main__":
    export()

