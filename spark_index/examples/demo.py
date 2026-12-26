"""End-to-end rehearsal using disposable local Git sources and no pilot data."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def demo(root):
    instance = root / "instance"
    specs = []
    for name in ("engine", "plugin"):
        src = root / name
        mirror = root / (name + ".git")
        run("git", "init", "-q", src)
        (src / "shared.py").write_text("def scan():\n    return 1\n")
        if name == "plugin":
            (src / "tests").mkdir()
            (src / "tests/test_shared.py").write_text("def test_scan(): pass\n")
        run("git", "-C", src, "add", ".")
        run("git", "-C", src, "-c", "user.name=Fixture", "-c",
            "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
            "commit", "-qm", "Synthetic source")
        run("git", "clone", "-q", "--bare", src, mirror)
        specs.append(dict(id=name, mirror=str(mirror), owner="demo", profile="python",
                          web="https://example.invalid/"+name,
                          commit=run("git", "-C", src, "rev-parse", "HEAD")))
    manifest = root / "manifest.json"
    manifest.write_text(json.dumps(dict(scope="demo", repositories=specs)))
    run(sys.executable, "-m", "spark_index.indexing.onboard", instance, "index", manifest)

    def cli(*args):
        return json.loads(run(sys.executable, "-m", "spark_index.knowledge.evidence", instance, *args))

    state = cli("snapshot")

    def write(name, rows):
        path = root / name
        path.write_text("".join(json.dumps(r)+"\n" for r in [state, *rows]), encoding="utf8")
        return path

    src = "engine:shared.py"
    dep = "plugin:shared.py"
    test = "plugin:tests/test_shared.py"
    edges = write("edges.jsonl", [
        dict(src="scan", kind="implements", dst=src, first=1, last=2, origin="fixture:catalog"),
        dict(src=src, kind="affects", dst=dep, origin="fixture:build"),
        dict(src=dep, kind="covered_by", dst=test, origin="fixture:coverage")
    ])
    cases = write("cases.jsonl", [
        dict(id="one", node=src, line=1, features=["scan"], tests=[test]),
        dict(id="two", node=dep, line=2, tests=[test])
    ])
    assert cli("load", edges)["edges"] == 3
    assert cli("feature", "scan")[0][0] == src
    assert test in cli("impact", src, "1")["tests"]
    summary = cli("evaluate", cases)["summary"]
    assert summary["direct"]["tests"]["recall"] == .5
    assert summary["expanded"]["tests"]["recall"] == 1
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        demo(Path(temp))
