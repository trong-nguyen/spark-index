"""Offline operator rehearsal using a second instance and public Git data."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from spark_index.evaluation.flight import digest
from spark_index.indexing.indexer import git_bytes

with TemporaryDirectory() as tmp:
    base=Path(tmp)
    staged=base/"staged"
    clean=base/"clean"
    file=base/"repos.json"
    pins=json.loads(Path("config/pilot/sources.json").read_text())
    specs=[dict(id="mirror-"+r,mirror=str(Path(".cache",r).resolve()),
                commit=git_bytes(r,"rev-parse",p["sha"]+"~1").decode().strip(),
                web=p["url"].removesuffix(".git"),profile="source-only",owner="pilot")
           for r,p in pins.items() if r in ("livy","delta")]

    def run(root,cmd,arg,*opts):
        return subprocess.check_output([sys.executable,"-m","spark_index.indexing.onboard",str(root),cmd,str(arg),*opts],
                                       text=True)

    def ingest(target):
        file.write_text(json.dumps(dict(scope="fixture",repositories=specs,tree_delta=True)))
        run(target,"index",file)
        return json.loads((target/"runs.jsonl").read_text().splitlines()[-1])

    print(ingest(staged)["totals"])
    for spec in specs:
        spec["commit"]=pins[spec["id"][7:]]["sha"]
    update=ingest(staged)
    print(update["stages"])
    assert all(r["mode"]=="tree_delta" for r in update["stages"])
    assert all(r["extracted"]==0 for r in ingest(staged)["stages"])
    ingest(clean)
    assert digest(staged/".cache/index.sqlite")==digest(clean/".cache/index.sqlite")
    (staged/"features.psv").write_text("sessions|Livy sessions|interactive|mirror-livy:InteractiveSession.scala\n")
    hit=json.loads(run(staged,"feature","sessions"))[0]
    reverse=json.loads(run(staged,"code",hit["path"],"--repo","mirror-livy","--line",str(hit["start"])))
    assert "sessions" in reverse["span_features"]
    assert json.loads(run(staged,"find","deletion vector","--repo","mirror-delta"))
    assert json.loads(run(staged,"tests","interactive","--repo","mirror-livy"))
    print("PASS incremental = clean; repeat, forward, reverse, code and test discovery")

