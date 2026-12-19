"""Self-play match harness."""

import math
import unittest

from fen import parse_fen
from match import (EngineConfig, OPENINGS, elo_difference, material_balance,
                   play_game, run_match)
from moves import legal_moves


class TestMatch(unittest.TestCase):
    def test_openings_are_legal_and_distinct(self):
        self.assertEqual(len(set(OPENINGS)), len(OPENINGS))
        for fen in OPENINGS:
            self.assertTrue(legal_moves(parse_fen(fen)))

    def test_elo_difference(self):
        self.assertEqual(elo_difference(0.5), 0)
        self.assertAlmostEqual(elo_difference(0.75), 190.85, places=1)
        self.assertAlmostEqual(elo_difference(0.25), -190.85, places=1)
        self.assertTrue(math.isinf(elo_difference(1.0)))

    def test_material_balance(self):
        self.assertEqual(material_balance(parse_fen(OPENINGS[0])), 0)
        self.assertEqual(material_balance(parse_fen("4k3/8/8/8/8/8/8/R3K3 w - - 0 1")), 500)

    def test_game_ends_in_mate(self):
        # White to move mates at once.
        fen = "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"
        score, reason, plies = play_game(fen, EngineConfig("w", 2), EngineConfig("b", 1))
        self.assertEqual((score, reason, plies), (1.0, "checkmate", 1))

    def test_adjudication_on_material(self):
        fen = "4k3/8/8/8/8/8/8/R3K3 b - - 0 1"
        score, reason, _ = play_game(fen, EngineConfig("w", 1), EngineConfig("b", 1),
                                     max_plies=2)
        self.assertEqual((score, reason), (1.0, "material adjudication"))

    def test_short_match_counts_both_colors(self):
        logged = []
        r = run_match(EngineConfig("A", 2), EngineConfig("B", 1), OPENINGS[:1],
                      max_plies=16, log=logged.append)
        self.assertEqual(r["games"], 2)
        self.assertEqual(r["wins"] + r["draws"] + r["losses"], 2)
        self.assertEqual(len(logged), 2)
        self.assertIn("A(d2) vs B(d1)", logged[0])
        self.assertIn("B(d1) vs A(d2)", logged[1])


if __name__ == "__main__":
    unittest.main()
