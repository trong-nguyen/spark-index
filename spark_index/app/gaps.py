"""Derive an operator review queue. No auto-promotion of inferred features."""
from collections import Counter,defaultdict
from pathlib import Path
import json
from urllib.parse import quote


def report(folder):
    measures=defaultdict(Counter)
    unknown=defaultdict(lambda:defaultdict(list))
    prior={}
    for f in sorted(folder.glob("*.json")):
        data=json.loads(f.read_text())
        for repo,record in data["results"].items():
            r=record["review"]
            if repo in prior:
                assert r["base"]==prior[repo]
            prior[repo]=r["head"]
            c=measures[repo]
            c["changes"]+=1
            c["has_code"]+=any(t["kind"]=="code" for t in r["changed"].values())
            c["linked"]+=bool(r["features"])
            c["related"]+=any(r["related_candidates"].values())
            c["unmapped_non_test_paths"]+=len(r["unmapped"])
            for path in r["unmapped"]:
                item=r["changed"][path]
                if item["kind"]!="code":
                    continue
                c["unmapped_code_paths"]+=1
                if not (item["after"] or item["before"]):
                    continue
                revision=r["head"] if item["after"] else r["base"]
                line=(item["after"] or item["before"])[0][0]
                url=data["pins"][repo]["url"].removesuffix(".git")
                unknown[repo][path].append(f"{url}/blob/{revision}/{quote(path)}#L{line}")
    assert len(measures)==5 and all(c["changes"]==120 for c in measures.values())
    lines=["# Review queue from the original 600 changes","",
        "Use this queue to request owner labels. No candidate here is a verified feature. Counts are per repository and change, and the same path can recur. One broad edit can dominate file counts. A link means an edited line overlapped a registry or catalog range. A related match is an additional source candidate in another project.",
        "","| Project | Changes | With code | With feature links | Cross-project candidates | Unmapped non-test path occurrences | Of which code |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for repo,c in sorted(measures.items()):
        lines.append("| "+repo+" | "+" | ".join(str(c[k]) for k in
            ["changes","has_code","linked","related","unmapped_non_test_paths","unmapped_code_paths"])+" |")
    lines.extend(["","## How to improve without contaminating the benchmark","",
        "Review the most frequent unmapped production paths below plus a random control sample. The links open the first changed hunk of the most recent unmapped occurrence. Classify as missing contract, missing binding, broad internal utility, unrelated maintenance or unsupported syntax. Record the accepted scope, excluded cases, test IDs and evidence SHA. Require a negative fixture for misleading near-matches.",
        "",
        "Use these 600 changes only for development after inspecting the gaps. Measure future changes on a later sealed window or a held-out fork. Compare precision and abstentions as well as recall. Never promote a path solely because it changed often."])
    for repo,paths in sorted(unknown.items()):
        lines.extend(["","## "+repo,""])
        for path,hits in sorted(paths.items(),key=lambda v:(-len(v[1]),v[0]))[:5]:
            lines.append(f"- {len(hits)} changes · [{path}]({hits[-1]})")
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    Path("reports/pilot/REVIEW-QUEUE.md").write_text(report(Path(".cache/walk")),encoding="utf8")

