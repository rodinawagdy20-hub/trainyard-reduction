"""End-to-end tests: the level is winnable exactly when the variables chosen
to be true satisfy the formula."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trainyard.cnf import CNF
from trainyard.reduction import Reduction


CASES = [
    ("a|b a|c", 1),
    ("a|b a|c", 2),
    ("a|b|c a|b a|c", 2),
    ("a|b|c b|d a|d", 2),
    ("a|b|c|d a|e|f c|f", 2),
    ("a|b|c a|b|c a|b|c", 3),
    ("a b", 0),
    ("a|b|c a|c", 3),
]


class Shape(unittest.TestCase):
    def test_one_terminus_per_row_plus_one_drain(self):
        cnf = CNF.parse("a|b|c a|b a|c")
        level, info = Reduction(cnf, ["a", "c"]).build()
        arrivals = [cell for row in level.rows for cell in row
                    if cell["type"] == "arrival"]
        self.assertEqual(len(arrivals), cnf.n + 1)

    def test_one_departure_station_per_true_variable(self):
        cnf = CNF.parse("a|b|c a|b a|c")
        level, info = Reduction(cnf, ["a", "c"]).build()
        spawns = [cell for row in level.rows for cell in row
                  if cell["type"] == "spawn"]
        self.assertEqual(len(spawns), 2)

    def test_one_splitter_per_column_and_one_per_false_row(self):
        cnf = CNF.parse("a|b|c a|b a|c")
        level, info = Reduction(cnf, ["a", "c"]).build()
        splitters = [cell for row in level.rows for cell in row
                     if cell["type"] == "splitter"]
        # 3 columns (one copy per clause) + 1 replicator stage (row "b")
        self.assertEqual(len(splitters), cnf.m + 1)

    def test_the_and_tree_needs_one_merge_per_column_minus_one(self):
        cnf = CNF.parse("a|b|c a|b a|c")
        level, info = Reduction(cnf, ["a", "c"]).build()
        merges = [cell for row in level.rows for cell in row
                  if cell["type"] == "merge"]
        self.assertEqual(len(merges), cnf.m - 1)


class Correctness(unittest.TestCase):
    """This is the theorem, checked on small instances."""

    def test_won_exactly_when_the_true_variables_satisfy_the_formula(self):
        for formula, k in CASES:
            cnf = CNF.parse(formula)
            for size in range(0, k + 1):
                for subset in cnf.subsets(size):
                    used = cnf.extend(subset, k)
                    level, _ = Reduction(cnf, used).build()
                    result = level.run()
                    self.assertEqual(
                        result.won, cnf.satisfied_by(used),
                        "%s with %s: level %s but satisfies=%s"
                        % (formula, used, result.won, cnf.satisfied_by(used)))

    def test_a_missing_clause_train_loses_the_level(self):
        # "a" alone satisfies neither clause of "a|b a|c", so column 2 never
        # receives a train and the AND cannot produce one
        cnf = CNF.parse("a|b a|c")
        level, info = Reduction(cnf, ["b"]).build()
        result = level.run()
        self.assertFalse(result.won)
        self.assertIsNotNone(result.crash)   # the AND cell gets a lone train

    def test_unsatisfiable_instance_never_wins(self):
        cnf = CNF.parse("a|b|c b|d a|d")
        for subset in cnf.subsets(1):
            used = cnf.extend(subset, 1)
            level, _ = Reduction(cnf, used).build()
            self.assertFalse(level.run().won)


if __name__ == "__main__":
    unittest.main()
