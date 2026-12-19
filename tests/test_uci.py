"""UCI protocol front end."""

import io
import unittest

from board import WHITE, BLACK
from fen import to_fen
from uci import UciEngine, budget_seconds, parse_position, main


def run(lines):
    out = io.StringIO()
    main(io.StringIO("\n".join(lines) + "\n"), out)
    return out.getvalue().splitlines()


class TestUci(unittest.TestCase):
    def test_handshake(self):
        out = run(["uci", "isready", "quit"])
        self.assertEqual(out[0], "id name bitboard-chess-engine")
        self.assertIn("uciok", out)
        self.assertEqual(out[-1], "readyok")

    def test_position_with_moves(self):
        board = parse_position("startpos moves e2e4 e7e5 g1f3".split())
        self.assertEqual(to_fen(board),
                         "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2")
        board = parse_position("fen 4k3/8/8/8/8/8/4P3/4K3 w - - 0 1 moves e2e4".split())
        self.assertEqual(to_fen(board), "4k3/8/8/8/4P3/8/8/4K3 b - e3 0 1")

    def test_bad_position_reported(self):
        out = run(["position startpos moves e2e5", "quit"])
        self.assertEqual(out, ["info string error: illegal move in position: e2e5"])

    def test_go_finds_mate(self):
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
        out = run(["position fen " + fen, "go depth 3", "quit"])
        self.assertIn("score mate 1", out[0])
        self.assertEqual(out[-1], "bestmove f3f7")

    def test_go_on_finished_game(self):
        fen = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
        self.assertEqual(run(["position fen " + fen, "go depth 2"]), ["bestmove 0000"])

    def test_engine_keeps_playing_a_game(self):
        engine = UciEngine(io.StringIO())
        moves = []
        for _ in range(4):
            engine.handle("position startpos moves " + " ".join(moves))
            engine.handle("go depth 2")
            best = engine.out.getvalue().strip().splitlines()[-1].split()[1]
            moves.append(best)
        self.assertEqual(len(moves), 4)
        parse_position(["startpos", "moves"] + moves)   # all legal

    def test_time_budgets(self):
        self.assertEqual(budget_seconds(["depth", "6"], WHITE), (6, None))
        self.assertEqual(budget_seconds(["movetime", "250"], WHITE)[1], 0.25)
        depth, limit = budget_seconds("wtime 60000 btime 3000 winc 0 binc 0".split(), BLACK)
        self.assertAlmostEqual(limit, 0.1)          # 3000 ms / 30 moves
        depth, limit = budget_seconds("wtime 600 btime 600 winc 5000".split(), WHITE)
        self.assertAlmostEqual(limit, 0.2)          # capped at a third of the clock
        self.assertEqual(budget_seconds([], WHITE), (4, None))


if __name__ == "__main__":
    unittest.main()
