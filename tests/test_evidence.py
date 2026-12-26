import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from spark_index.evaluation.benchmark import evaluate
from spark_index.knowledge.evidence import connect, feature, impact, replace, require_current, snapshot
from spark_index.indexing.indexer import SCHEMA


A = "engine:shared.py"
B = "plugin:shared.py"
T = "plugin:tests/test_shared.py"
EDGES = [
    dict(src="scan", kind="implements", dst=A, first=2, last=4, origin="review:1"),
    dict(src=A, kind="affects", dst=B, origin="build:7"),
    dict(src=B, kind="affects", dst=A, origin="build:8"),
    dict(src=B, kind="covered_by", dst=T, origin="coverage:9"),
]


class GraphTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / ".cache").mkdir()
        (root / "scope.txt").write_text("fixture")
        (root / "sources.json").write_text(json.dumps({
            "engine": {"sha": "a"}, "plugin": {"sha": "b"}}))
        db = sqlite3.connect(root / ".cache/index.sqlite")
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO pins(repo,sha) VALUES (?,?)",
                       [("engine","a"), ("plugin","b")])
        db.executemany("INSERT INTO files(repo,path,kind) VALUES (?,?,?)",
                       [(*p.split(":"), "test" if p == T else "code") for p in (A,B,T)])
        db.commit()
        db.close()
        self.state = snapshot(root)
        self.db = connect(root)
        self.addCleanup(self.db.close)
        self.load(EDGES)

    def load(self, rows):
        replace(self.db, self.state, map(json.dumps, [self.state, *rows]))

    def test_bidirectional_boundaries_and_cycles(self):
        self.assertEqual(feature(self.db, "scan"), [(A,2,4,"review:1")])
        for line in (2,4):
            self.assertIn("scan", impact(self.db,A,line)["features"])
        result = impact(self.db,A,5)
        self.assertFalse(result["features"])
        self.assertEqual([s["origin"] for s in result["tests"][T]], ["build:7","coverage:9"])
        self.assertFalse(impact(self.db,A,3,depth=0)["tests"])
        self.assertTrue(impact(self.db,A,3,budget=1)["truncated"])
        self.load(reversed(EDGES))
        self.assertEqual(result, impact(self.db,A,5))

    def test_snapshot_and_atomic_retraction(self):
        for change in (dict(dst="other:file"), dict(first=0), dict(kind="bad")):
            with self.assertRaises(ValueError):
                self.load([{**EDGES[0], **change}])
            self.assertTrue(feature(self.db,"scan"))
        for change in (dict(scope="other"), dict(pins={})):
            with self.assertRaises(ValueError):
                require_current(self.db, {**self.state, **change})
        self.load([])
        self.assertFalse(feature(self.db,"scan"))

    def test_paired_recall_includes_unreachable_labels(self):
        case = dict(id="change", node=A, line=3, tests=[T,"missing"], features=["scan"])
        report = evaluate(self.db,self.state,map(json.dumps,[self.state,case]))
        self.assertEqual(report["summary"]["direct"]["tests"]["recall"],0)
        self.assertEqual(report["summary"]["expanded"]["tests"]["recall"],.5)
        self.assertEqual(report["summary"]["expanded"]["features"]["recall5"],1)
        with self.assertRaises(ValueError):
            evaluate(self.db,self.state,map(json.dumps,[self.state,case,case]))
