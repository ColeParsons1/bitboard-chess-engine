"""FEN parse/serialize round-trip tests."""

import unittest

from fen import parse_fen, to_fen, START_FEN
from board import WHITE, sq_name


FENS = [
    START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "4k3/8/8/8/8/8/4P3/4K3 w - - 5 39",
    "8/8/8/2k5/2pP4/8/B7/4K3 b - d3 0 3",
    "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 2",
]


class TestFen(unittest.TestCase):
    def test_round_trip(self):
        for fen in FENS:
            self.assertEqual(to_fen(parse_fen(fen)), fen,
                             "round trip failed for %r" % fen)

    def test_piece_placement(self):
        board = parse_fen(START_FEN)
        self.assertIsNotNone(board.piece_at(0))
        self.assertEqual(sq_name(4), "e1")
        self.assertEqual(board.piece_at(4), (WHITE, 5))  # white king on e1

    def test_en_passant_square(self):
        board = parse_fen("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 2")
        self.assertEqual(sq_name(board.ep), "e3")

    def test_bad_fen_rejected(self):
        for bad in ["", "rnbqkbnr", "9/8/8/8/8/8/8/8 w - - 0 1",
                   "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR x - - 0 1"]:
            with self.assertRaises((ValueError, KeyError, IndexError)):
                parse_fen(bad)

    def test_illegal_positions_rejected(self):
        cases = {
            "no white king": "4k3/8/8/8/8/8/8/8 w - - 0 1",
            "two black kings": "3kk3/8/8/8/8/8/8/4K3 w - - 0 1",
            "pawn on rank 8": "P3k3/8/8/8/8/8/8/4K3 w - - 0 1",
            "pawn on rank 1": "4k3/8/8/8/8/8/8/p3K3 w - - 0 1",
            "castling without rook": "4k3/8/8/8/8/8/8/4K3 w K - 0 1",
            "castling, king moved": "r3k2r/8/8/8/8/8/8/R4K1R w Q - 0 1",
            "repeated castling flag": "r3k2r/8/8/8/8/8/8/R3K2R w KK - 0 1",
            "unknown castling flag": "r3k2r/8/8/8/8/8/8/R3K2R w X - 0 1",
            "ep on wrong rank": "4k3/8/8/3pP3/8/8/8/4K3 w - d3 0 1",
            "ep garbage": "4k3/8/8/3pP3/8/8/8/4K3 w - z9 0 1",
            "side not to move in check": "4k3/8/8/8/8/8/8/4R1K1 w - - 0 1",
            "non-numeric clock": "4k3/8/8/8/8/8/8/4K3 w - - x 1",
            "fullmove zero": "4k3/8/8/8/8/8/8/4K3 w - - 0 0",
            "extra field": "4k3/8/8/8/8/8/8/4K3 w - - 0 1 extra",
        }
        for label, fen in cases.items():
            with self.assertRaises(ValueError, msg=label):
                parse_fen(fen)

    def test_board_round_trip_after_moves(self):
        """FEN must be stable across make/unmake cycles."""
        from moves import legal_moves
        board = parse_fen(START_FEN)
        base = to_fen(board)
        for move in legal_moves(board):
            board.make_move(move)
            to_fen(board)  # must not raise
            board.unmake_move()
        self.assertEqual(to_fen(board), base)


if __name__ == "__main__":
    unittest.main()
