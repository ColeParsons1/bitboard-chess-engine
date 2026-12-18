"""CLI tests: perft subcommand output, move parsing, scripted play mode."""

import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

import cli
from fen import parse_fen, START_FEN


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.main(argv)
        return buf.getvalue()

    def test_perft_command(self):
        self.assertEqual(self.run_cli(["perft", "3"]).strip(), "8902")

    def test_perft_divide_total(self):
        out = self.run_cli(["perft", "2", "--divide"])
        self.assertIn("e2e4: 20", out)
        self.assertTrue(out.strip().endswith("total: 400"))

    def test_board_command(self):
        out = self.run_cli(["board"])
        self.assertIn("1 R N B Q K B N R", out)
        self.assertIn("8 r n b q k b n r", out)

    def test_parse_move_uci(self):
        board = parse_fen(START_FEN)
        self.assertIsNotNone(cli.parse_move_uci(board, "e2e4"))
        self.assertIsNone(cli.parse_move_uci(board, "e2e5"))

    def test_play_mode_scripted(self):
        inputs = iter(["e2e4", "zz99", "quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--depth", "2"])
        self.assertIn("illegal move: zz99", out)
        self.assertEqual(out.count("engine:"), 1)  # auto-reply to e2e4

    def test_play_as_black_engine_opens(self):
        inputs = iter(["quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--color", "black", "--depth", "2"])
        self.assertEqual(out.count("engine:"), 1)

    def test_analysis_mode_go(self):
        inputs = iter(["e2e4", "go 2", "quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--color", "both"])
        self.assertEqual(out.count("engine:"), 1)

    def test_play_detects_checkmate(self):
        # Fool's mate final position: white is checkmated.
        fen = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
        with mock.patch("builtins.input", side_effect=AssertionError):
            out = self.run_cli(["play", "--fen", fen])
        self.assertIn("checkmate.", out)


if __name__ == "__main__":
    unittest.main()
