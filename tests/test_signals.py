import unittest
from spark_index.ml.ranking import Retriever, np
from spark_index.ml.signals import FEATURES, ceiling, inputs
from unittest.mock import patch


class SignalTests(unittest.TestCase):
    def test_candidate_contract(self):
        docs = ["scan", "writer"]
        with patch("spark_index.ml.ranking.views", return_value=(["a.py", "b.py"], [docs]*5)):
            retriever = Retriever(None, "new", "code")
        ids, matrix = retriever.features("writer", [])
        self.assertEqual(inputs(matrix).shape, (2, len(FEATURES)))
        np.testing.assert_array_equal(ids, matrix[:, -1])
        self.assertEqual(ids[0], 1)
        with self.assertRaises(ValueError):
            inputs(matrix[:, :-1])

    def test_oracle_caps_at_five_and_includes_complete_misses(self):
        rows = [dict(candidates=6, targets=10), dict(candidates=0, targets=1)]
        self.assertEqual(ceiling(rows), dict(queries=2, zero_hits=1, recall=.3, oracle_recall5=.25))
