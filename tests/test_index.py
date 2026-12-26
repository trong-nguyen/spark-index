"""Reproducible tests. Offline fixtures plus checks against the five local snapshots."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from spark_index.evaluation import flight
from spark_index.indexing.indexer import DB, CACHE, build, extract
from spark_index.knowledge.registry import Registry, extract as derive
from spark_index.knowledge.review import changes
from spark_index.knowledge.search import Search


class LocalTests(unittest.TestCase):
    def test_syntax_languages(self):
        for lang,source in [("cpp","int sum(int x) {return x;}"),
                            ("scala","object Demo { def sum(x:Int) = x }"),
                            ("python","def sum(x):\n    return x"),
                            ("java","class Demo { int sum(int x){return x;} }")]:
            with self.subTest(lang=lang):
                meta,decl,chunks=extract(("src/example","abc",lang,source.encode()))
                self.assertEqual(meta[-1],"")
                self.assertIn("sum",[row[0] for row in decl])
                self.assertIn("sum",chunks[0][-1])

    def test_binary(self):
        self.assertEqual(extract(("a.h","x","cpp",b"\x00"))[0][-1],"oversize_or_binary")

    def test_deletion_and_move(self):
        a={"src/a.py":b"def old(): return 7","shared.py":b"def shared(): return 1"}
        b={"src/b.py":b"def new(): return 9","shared.py":a["shared.py"]}
        with tempfile.TemporaryDirectory() as tmp:
            paths=[Path(tmp)/f"{i}.sqlite" for i in range(2)]
            def run(path,files,sha,workers):
                entries=[(n,v.hex(),"python") for n,v in files.items()]
                with patch("spark_index.indexing.indexer.tree",return_value=entries),patch("spark_index.indexing.indexer.blobs",
                        side_effect=lambda repo,pending:iter([(*p,files[p[0]]) for p in pending])):
                    return build(path,{"demo":dict(sha=sha,url="https://example.com/demo.git")},workers)
            run(paths[0],a,"a",1)
            inc=run(paths[0],b,"b",1)
            self.assertEqual(inc["stages"][0]["deleted"],1)
            self.assertEqual(inc["stages"][0]["extracted"],1)
            run(paths[1],dict(reversed(list(b.items()))),"b",2)
            self.assertEqual(flight.digest(paths[0]),flight.digest(paths[1]))
            db=sqlite3.connect(paths[0])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chunks WHERE chunks MATCH 'old'").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chunks WHERE chunks MATCH 'new'").fetchone()[0],1)
            db.close()

    def test_delta_invalidates_old_and_new(self):
        from spark_index.indexing.delta_inventory import apply
        old={"before.py":("abc","python")}
        with self.assertRaises(ValueError):
            apply(old,[("after.py",None,("new","python")),("before.py","wrong",None)])
        self.assertEqual(old,{"before.py":("abc","python")})
        apply(old,[("before.py","abc",None),("after.py",None,("new","python"))])
        self.assertEqual(old,{"after.py":("new","python")})

    def test_stale_delta_reverts_to_full(self):
        from spark_index.indexing.indexer import SCHEMA,plan
        db=sqlite3.connect(":memory:")
        db.executescript(SCHEMA)
        db.execute("INSERT INTO pins VALUES('example','v1','origin')")
        db.execute("INSERT INTO files(repo,path,blob) VALUES('example','a.py','abc')")
        with patch("spark_index.indexing.delta_inventory.diff_records",return_value=[("a.py","unexpected",None)]):
            with patch("spark_index.indexing.indexer.tree",return_value=[]) as full:
                old,entries,mode=plan(db,"example",dict(sha="v2",url="origin"),True)
                self.assertEqual(mode,"full")
                self.assertIn("a.py",old)
                full.assert_called_once()
        db.close()

    def test_insert_delete_hunks(self):
        with patch("spark_index.knowledge.review.git_bytes",side_effect=[b"demo\0",b"@@ -1,0 +2,2 @@\n@@ -17,3 +19,0 @@"]):
            self.assertEqual(changes("repo","a","b"),{"demo":{"before":[[17,19]],"after":[[2,3]]}})


@unittest.skipUnless(DB.exists() and (CACHE/"registry.json").exists(),"Run python -m spark_index.indexing.indexer and registry.py")
class CorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=Search()
        cls.reg=Registry(cls.s)

    @classmethod
    def tearDownClass(cls):
        cls.s.close()

    def test_registry_rebuild(self):
        self.assertEqual(self.reg.data,json.loads(json.dumps(derive(self.s))))

    def test_pin_mismatch(self):
        data=dict(self.reg.data,pins={})
        with self.assertRaises(ValueError):
            Registry(self.s,data)

    def test_cross_repository(self):
        hits=self.reg.forward("sql:sum")
        self.assertEqual(set(r["repo"] for r in hits),{"spark","gluten","velox"})
        for row in hits:
            results=self.reg.reverse(row["repo"],row["path"],row["start"])
            self.assertIn(row,results)
            self.assertNotIn("TupleSketchUtils",row["path"])

    def test_other_projects(self):
        self.assertTrue(self.reg.forward("table:rowCommitTimestamp"))
        self.assertTrue(self.reg.forward("config:livy.server.spark-home"))

    def test_no_query_execution(self):
        self.assertEqual(self.s.lexical("' OR 1=1 --"),self.s.lexical("or"))
        with self.assertRaises(ValueError):
            self.s.code("spark","../../unrelated",1)

    def test_structural_integrity(self):
        db=self.s.db
        self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0],"ok")
        self.assertEqual(db.execute("SELECT count(*) FROM chunks").fetchone()[0],
                         db.execute("SELECT count(*) FROM owned").fetchone()[0])
        self.assertFalse(db.execute("""SELECT 1 FROM owned o CROSS JOIN chunks c ON o.chunk=c.rowid
                                       WHERE o.file<>c.file LIMIT 1""").fetchone())


if __name__=="__main__":
    unittest.main()


