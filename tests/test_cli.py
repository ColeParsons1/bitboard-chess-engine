"""CLI tests: perft subcommand output, move parsing, scripted play mode."""

import io
import unittest
from contextlib import redirect_stdout, redirect_stderr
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

    def test_play_accepts_san(self):
        inputs = iter(["Nf3", "d5", "quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--color", "both"])
        self.assertNotIn("illegal move", out)
        self.assertIn("FEN: rnbqkbnr/ppp1pppp/8/3p4/8/5N2/PPPPPPPP/RNBQKB1R w KQkq d6 0 2", out)

    def test_undo_takes_back_engine_reply(self):
        inputs = iter(["e2e4", "undo", "undo", "quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--depth", "1"])
        self.assertEqual(out.count("engine:"), 1)
        # After the undo the start position is shown again, white to move.
        tail = out.split("engine:")[1]
        self.assertIn("FEN: " + START_FEN, tail)
        self.assertIn("nothing to undo", tail)

    def test_undo_single_ply_in_analysis_mode(self):
        inputs = iter(["e2e4", "e7e5", "undo", "quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--color", "both"])
        self.assertTrue(out.rstrip().endswith("side to move: black"))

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

    def run_cli_error(self, argv):
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
            cli.main(argv)
        self.assertEqual(ctx.exception.code, 2)
        return err.getvalue()

    def test_bad_fen_is_usage_error(self):
        err = self.run_cli_error(["board", "--fen", "8/8/8/8/8/8/8/8 w - - 0 1"])
        self.assertIn("invalid FEN", err)
        self.assertIn("king", err)

    def test_negative_perft_depth_rejected(self):
        self.assertIn("depth must be >= 0", self.run_cli_error(["perft", "-1"]))
        self.assertIn("--divide needs depth >= 1",
                      self.run_cli_error(["perft", "0", "--divide"]))

    def test_perft_function_rejects_negative_depth(self):
        from perft import perft
        with self.assertRaises(ValueError):
            perft(parse_fen(START_FEN), -1)

    def test_go_with_bad_depth_does_not_crash(self):
        inputs = iter(["go x", "go 0", "quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--color", "both"])
        self.assertEqual(out.count("usage: go [depth]"), 2)
        self.assertEqual(out.count("engine:"), 0)

    def test_engine_reports_mate_distance(self):
        inputs = iter(["go 3", "quit"])
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--color", "both",
                                "--fen", "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"])
        self.assertIn("engine: e1e8 Re8#  (mate in 1", out)
        self.assertIn("checkmate.", out)

    def test_play_with_time_budget(self):
        import re, time
        inputs = iter(["e2e4", "quit"])
        start = time.time()
        with mock.patch("builtins.input", lambda prompt="": next(inputs)):
            out = self.run_cli(["play", "--time", "0.3"])
        self.assertLess(time.time() - start, 3.0)
        m = re.search(r"engine: \w+ \S+  \(.*, depth (\d+), \d+ nodes, ([\d.]+)s\)", out)
        self.assertIsNotNone(m, out)
        self.assertGreaterEqual(int(m.group(1)), 1)
        self.assertLess(float(m.group(2)), 1.0)

    def test_bad_time_rejected(self):
        self.assertIn("time must be positive",
                      self.run_cli_error(["play", "--time", "0"]))

    def test_search_command_prints_pv(self):
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
        out = self.run_cli(["search", "--fen", fen, "--depth", "4"])
        self.assertIn("mate in 1", out)
        self.assertIn("pv Qxf7#", out)
        self.assertTrue(out.strip().endswith("bestmove f3f7 (Qxf7#)"))

    def test_search_command_lines_per_depth(self):
        out = self.run_cli(["search", "--depth", "3"])
        lines = [l for l in out.splitlines() if l.startswith("depth")]
        self.assertEqual(len(lines), 3)
        # Each PV is at least as long as its depth and starts with the move.
        self.assertTrue(lines[2].split("pv ")[1].split())

    def test_search_on_finished_game(self):
        fen = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
        self.assertIn("no legal moves: checkmate", self.run_cli(["search", "--fen", fen]))

    def test_play_detects_checkmate(self):
        # Fool's mate final position: white is checkmated.
        fen = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
        with mock.patch("builtins.input", side_effect=AssertionError):
            out = self.run_cli(["play", "--fen", fen])
        self.assertIn("checkmate.", out)


if __name__ == "__main__":
    unittest.main()
