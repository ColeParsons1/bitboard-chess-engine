"""Draw rules: repetition, fifty-move rule, insufficient material."""

import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

import cli
from fen import parse_fen, START_FEN
from search import Searcher


def play(board, *ucis):
    for uci in ucis:
        move = cli.parse_move_uci(board, uci)
        assert move is not None, uci
        board.make_move(move)


class TestDrawRules(unittest.TestCase):
    def test_threefold_repetition(self):
        board = parse_fen(START_FEN)
        shuffle = ("g1f3", "g8f6", "f3g1", "f6g8")
        play(board, *shuffle)
        self.assertEqual(board.repetition_count(), 2)
        self.assertIsNone(board.draw_reason())
        play(board, *shuffle)
        self.assertEqual(board.repetition_count(), 3)
        self.assertEqual(board.draw_reason(), "threefold repetition")

    def test_pawn_move_resets_repetition_window(self):
        board = parse_fen(START_FEN)
        play(board, "g1f3", "g8f6", "f3g1", "f6g8", "e2e4")
        self.assertEqual(board.repetition_count(), 1)

    def test_fifty_move_rule(self):
        board = parse_fen("4k3/8/8/8/8/8/8/R3K3 w - - 99 70")
        self.assertIsNone(board.draw_reason())
        play(board, "a1a2")
        self.assertEqual(board.draw_reason(), "fifty-move rule")

    def test_insufficient_material(self):
        drawn = ["4k3/8/8/8/8/8/8/4K3 w - - 0 1",
                 "4k3/8/8/8/8/8/8/2B1K3 w - - 0 1",
                 "4k3/8/8/8/8/8/8/1N2K3 w - - 0 1",
                 "4kb2/8/8/8/8/8/8/2B1K3 w - - 0 1"]   # same-colored bishops
        playable = ["4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",
                    "2b1k3/8/8/8/8/8/8/2B1K3 w - - 0 1",  # opposite colors
                    "4k3/8/8/8/8/8/8/1NB1K3 w - - 0 1",
                    "4k3/8/8/8/8/8/8/R3K3 w - - 0 1"]
        for fen in drawn:
            self.assertTrue(parse_fen(fen).insufficient_material(), fen)
        for fen in playable:
            self.assertFalse(parse_fen(fen).insufficient_material(), fen)


class TestSearchDraws(unittest.TestCase):
    def test_fifty_move_rule_flattens_score(self):
        # White is a queen up, but every move hits the hundredth halfmove.
        board = parse_fen("7k/8/8/8/8/8/8/K5Q1 w - - 99 80")
        self.assertEqual(Searcher().search(board, 2).score, 0)

    def test_losing_side_takes_repetition(self):
        board = parse_fen("6k1/8/8/8/8/8/8/K1Q5 b - - 0 1")
        play(board, "g8h7", "a1b1", "h7g8", "b1a1")
        # Back at the start position: repeating h7 scores a draw, which
        # beats any other line for the side a queen down.
        result = Searcher().search(board, 3)
        self.assertEqual(result.move.uci(), "g8h7")
        self.assertEqual(result.score, 0)


class TestPlayModeDraws(unittest.TestCase):
    def test_play_announces_insufficient_material(self):
        buf = io.StringIO()
        with mock.patch("builtins.input", side_effect=AssertionError), \
                redirect_stdout(buf):
            cli.main(["play", "--fen", "4k3/8/8/8/8/8/8/2B1K3 w - - 0 1"])
        self.assertIn("draw by insufficient material.", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
