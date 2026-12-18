"""Perft validation against known-good node counts."""

import unittest

from fen import parse_fen, START_FEN
from perft import perft

KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -"


class TestStartPosPerft(unittest.TestCase):
    def test_depths_1_to_4(self):
        board = parse_fen(START_FEN)
        for depth, expected in [(1, 20), (2, 400), (3, 8902), (4, 197281)]:
            self.assertEqual(perft(board, depth), expected,
                             "start position perft(%d)" % depth)


class TestKiwipetePerft(unittest.TestCase):
    def test_depths_1_and_2(self):
        board = parse_fen(KIWIPETE)
        self.assertEqual(perft(board, 1), 48)
        self.assertEqual(perft(board, 2), 2039)

    def test_depth_3(self):
        board = parse_fen(KIWIPETE)
        self.assertEqual(perft(board, 3), 97862)


class TestOtherPositions(unittest.TestCase):
    """Extra cross-checks: en passant pins, promotions, castling."""

    def test_position_3(self):
        board = parse_fen("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - -")
        self.assertEqual(perft(board, 1), 14)
        self.assertEqual(perft(board, 2), 191)
        self.assertEqual(perft(board, 3), 2812)

    def test_position_4(self):
        board = parse_fen(
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1")
        self.assertEqual(perft(board, 1), 6)
        self.assertEqual(perft(board, 2), 264)
        self.assertEqual(perft(board, 3), 9467)

    def test_position_5_promotions(self):
        board = parse_fen(
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8")
        self.assertEqual(perft(board, 1), 44)
        self.assertEqual(perft(board, 2), 1486)

    def test_make_unmake_restores_position(self):
        from fen import to_fen
        board = parse_fen(KIWIPETE)
        before = to_fen(board)
        perft(board, 3)
        self.assertEqual(to_fen(board), before)


if __name__ == "__main__":
    unittest.main()
