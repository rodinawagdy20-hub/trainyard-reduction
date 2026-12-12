"""Tests for the Trainyard rules themselves (no reduction involved)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trainyard.simulator import Level
from trainyard.tiles import (EMPTY, arrival, cross, merge, rail, rock, spawn,
                             splitter)


def level(*rows):
    return Level([[dict(cell) for cell in row] for row in rows])


class StraightLine(unittest.TestCase):
    def test_train_reaches_the_station(self):
        lv = level([spawn("E"), rail("E", "W"), rail("E", "W"), arrival("W")])
        result = lv.run()
        self.assertTrue(result.won)
        self.assertEqual(result.steps, 3)

    def test_station_entered_from_the_wrong_side_crashes(self):
        lv = level([spawn("E"), rail("E", "W"), arrival("E")])
        result = lv.run()
        self.assertFalse(result.won)
        self.assertEqual(result.crash, (0, 2))

    def test_rail_that_does_not_lead_anywhere_crashes(self):
        lv = level([spawn("E"), rail("N", "S")])
        self.assertFalse(lv.run().won)

    def test_two_arrivals_must_both_be_filled(self):
        lv = level([spawn("E"), rail("E", "W"), arrival("W")],
                   [rock(), rock(), arrival("W")])
        self.assertFalse(lv.run().won)


class Splitter(unittest.TestCase):
    def test_a_splitter_makes_two_trains(self):
        # the train runs east, hits the splitter, and a copy goes north
        lv = level([rock(), rock(), arrival("S"), rock()],
                   [spawn("E"), rail("E", "W"), splitter("W", "E", "N"),
                    arrival("W")])
        result = lv.run()
        self.assertTrue(result.won, result.reason)


class Merge(unittest.TestCase):
    def build(self, delay):
        # two trains arrive at the merge cell from the south and from the east
        rows = [
            [rock(), rail("N", "S"), arrival("S"), rock()],
            [rock(), rock(), merge("N", "S", "E"), rail("E", "W")],
            [rock(), rock(), rail("N", "S"), rock()],
            [rock(), rock(), spawn("N"), rock()],
        ]
        if delay:
            rows.append([rock(), rock(), rock(), spawn("W")])
            rows[1][3] = rail("N", "S")   # make the second train come later
        else:
            rows[1].append(spawn("W"))
        return level(*rows)

    def test_two_trains_on_the_same_step_merge(self):
        self.assertTrue(self.build(delay=False).run().won)

    def test_a_single_train_cannot_use_a_merge_cell(self):
        result = self.build(delay=True).run()
        self.assertFalse(result.won)


class Crossings(unittest.TestCase):
    def test_trains_cross_without_touching(self):
        # one train goes west along row 1, another goes south down column 2;
        # they share only the crossing cell, at different times
        lv = level([rock(), rock(), spawn("S"), rock(), rock()],
                   [arrival("E"), rail("E", "W"), cross(), rail("E", "W"),
                    spawn("W")],
                   [rock(), rock(), arrival("N"), rock(), rock()])
        result = lv.run()
        self.assertTrue(result.won, result.reason)


if __name__ == "__main__":
    unittest.main()
