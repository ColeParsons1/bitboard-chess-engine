"""SAN output and parsing."""

import unittest

from fen import parse_fen, START_FEN
from moves import legal_moves
from san import move_to_san, parse_san, moves_to_san

KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"


def by_uci(board, uci):
    return next(m for m in legal_moves(board) if m.uci() == uci)


class TestSan(unittest.TestCase):
    def san(self, fen, uci):
        board = parse_fen(fen)
        return move_to_san(board, by_uci(board, uci))

    def test_basic_moves(self):
        self.assertEqual(self.san(START_FEN, "e2e4"), "e4")
        self.assertEqual(self.san(START_FEN, "g1f3"), "Nf3")

    def test_castling_and_captures(self):
        self.assertEqual(self.san(KIWIPETE, "e1g1"), "O-O")
        self.assertEqual(self.san(KIWIPETE, "e1c1"), "O-O-O")
        self.assertEqual(self.san(KIWIPETE, "d5e6"), "dxe6")
        self.assertEqual(self.san(KIWIPETE, "e2a6"), "Bxa6")
        self.assertEqual(self.san(KIWIPETE, "f3h3"), "Qxh3")

    def test_en_passant(self):
        self.assertEqual(self.san("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6"), "exd6")

    def test_promotion_and_check(self):
        fen = "4k3/1P6/8/8/8/8/8/4K3 w - - 0 1"
        self.assertEqual(self.san(fen, "b7b8q"), "b8=Q+")
        self.assertEqual(self.san(fen, "b7b8n"), "b8=N")

    def test_mate_suffix(self):
        self.assertEqual(self.san("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1", "e1e8"), "Re8#")

    def test_disambiguation(self):
        # Knights on b1 and f1 can both reach d2; rooks on a1 and a5 share a file.
        self.assertEqual(self.san("4k3/8/8/R7/8/8/8/RN2KN2 w - - 0 1", "b1d2"), "Nbd2")
        self.assertEqual(self.san("4k3/8/8/R7/8/8/8/RN2KN2 w - - 0 1", "a1a3"), "R1a3")
        # Three queens attacking the same square need the full square.
        fen = "7k/8/8/8/Q1Q5/8/Q7/4K3 w - - 0 1"
        self.assertEqual(self.san(fen, "a4b3"), "Qa4b3")

    def test_parse_round_trip(self):
        for fen in (START_FEN, KIWIPETE):
            board = parse_fen(fen)
            for move in legal_moves(board):
                self.assertEqual(parse_san(board, move_to_san(board, move)), move)

    def test_parse_variants(self):
        board = parse_fen(KIWIPETE)
        self.assertEqual(parse_san(board, "0-0").uci(), "e1g1")
        self.assertEqual(parse_san(board, "Qxh3!").uci(), "f3h3")
        self.assertIsNone(parse_san(board, "Ke3"))
        self.assertIsNone(parse_san(board, ""))

    def test_moves_to_san_leaves_board(self):
        board = parse_fen(START_FEN)
        line = [by_uci(board, "e2e4")]
        board.make_move(line[0])
        line.append(by_uci(board, "e7e5"))
        board.unmake_move()
        self.assertEqual(moves_to_san(board, line), ["e4", "e5"])
        self.assertEqual(board.history, [])


if __name__ == "__main__":
    unittest.main()
