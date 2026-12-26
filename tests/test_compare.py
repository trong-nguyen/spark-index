from copy import deepcopy
import json
from pathlib import Path
import unittest
from spark_index.evaluation.compare import ci,paired


class Comparison(unittest.TestCase):
    def setUp(self):
        self.rows=json.loads(Path("tests/fixtures/ci-example.json").read_text())

    def test_cost_vs_recall(self):
        result=ci(self.rows,2)
        self.assertEqual(result["baseline"]["change_recall"],.5)
        self.assertEqual(result["candidate"]["test_recall"],2/3)
        self.assertEqual(result["candidate"]["cpu_share"],.7)
        self.assertEqual(len(result["baseline"]["critical_misses"]),1)
        self.assertEqual(result["candidate"]["critical_misses"],[])

    def test_incomplete(self):
        self.rows[1]["complete"]=False
        with self.assertRaises(ValueError):
            ci(self.rows,3)

    def test_flake(self):
        self.rows[0]["targets"]["smoke"]["outcome"]="flaky"
        with self.assertRaises(ValueError):
            ci(self.rows,3)

    def test_mandatory(self):
        self.rows[0]["mandatory"].append("io")
        with self.assertRaises(ValueError):
            ci(self.rows,2)

    def test_no_failures(self):
        self.assertIsNone(ci(self.rows[2:],2)["candidate"]["test_recall"])

