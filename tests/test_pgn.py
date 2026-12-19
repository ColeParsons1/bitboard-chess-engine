"""PGN export of games."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import cli
from fen import parse_fen, START_FEN
from pgn import game_to_pgn, game_result
from san import parse_san


def line(fen, *sans):
    board = parse_fen(fen)
    moves = []
    for san in sans:
        move = parse_san(board, san)
        moves.append(move)
        board.make_move(move)
    return board, moves


class TestPgn(unittest.TestCase):
    def test_fools_mate(self):
        board, moves = line(START_FEN, "f3", "e5", "g4", "Qh4")
        self.assertEqual(game_result(board), "0-1")
        text = game_to_pgn(START_FEN, moves, date="2026.12.18")
        self.assertIn('[Result "0-1"]', text)
        self.assertIn('[Date "2026.12.18"]', text)
        self.assertNotIn("[FEN", text)
        self.assertTrue(text.endswith("1. f3 e5 2. g4 Qh4# 0-1\n"))

    def test_custom_start_with_black_to_move(self):
        fen = "4k3/8/8/8/8/8/7p/R3K3 b Q - 0 40"
        _, moves = line(fen, "Kd7", "O-O-O+")
        text = game_to_pgn(fen, moves)
        self.assertIn('[SetUp "1"]', text)
        self.assertIn('[FEN "%s"]' % fen, text)
        self.assertIn("40... Kd7 41. O-O-O+ *", text)

    def test_unfinished_and_drawn_results(self):
        board, _ = line(START_FEN, "e4")
        self.assertEqual(game_result(board), "*")
        board = parse_fen("4k3/8/8/8/8/8/8/2B1K3 w - - 0 1")
        self.assertEqual(game_result(board), "1/2-1/2")
        board = parse_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")   # stalemate
        self.assertEqual(game_result(board), "1/2-1/2")

    def test_long_games_wrap_at_80_columns(self):
        shuffle = ["Nf3", "Nf6", "Ng1", "Ng8"] * 2 + ["e4", "e5", "Nc3", "Nc6"] + \
                  ["Nf3", "Nf6", "Bb5", "Bb4", "O-O", "O-O", "d3", "d6"] * 1
        _, moves = line(START_FEN, *shuffle)
        movetext = game_to_pgn(START_FEN, moves).split("\n\n", 1)[1]
        for row in movetext.splitlines():
            self.assertLessEqual(len(row), 80)

    def test_play_writes_pgn_file(self):
        path = os.path.join(tempfile.mkdtemp(), "game.pgn")
        inputs = iter(["e4", "quit"])
        buf = io.StringIO()
        with mock.patch("builtins.input", lambda prompt="": next(inputs)), \
                redirect_stdout(buf):
            cli.main(["play", "--depth", "1", "--pgn", path])
        with open(path) as fh:
            text = fh.read()
        self.assertIn('[White "Human"]', text)
        self.assertIn('[Black "bitboard-chess-engine"]', text)
        self.assertRegex(text, r"1\. e4 \S+ \*")
        self.assertIn("PGN written to", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
