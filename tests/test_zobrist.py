"""Zobrist hashing: incremental updates must match a full recompute."""

import unittest

from fen import parse_fen, START_FEN
from moves import legal_moves
from cli import parse_move_uci

POSITIONS = [
    START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
]


def play(board, *ucis):
    for uci in ucis:
        board.make_move(parse_move_uci(board, uci))


class TestZobrist(unittest.TestCase):
    def walk(self, board, depth):
        self.assertEqual(board.hash, board.compute_hash())
        if depth == 0:
            return
        for move in legal_moves(board):
            before = board.hash
            board.make_move(move)
            self.walk(board, depth - 1)
            board.unmake_move()
            self.assertEqual(board.hash, before)

    def test_incremental_matches_recompute(self):
        # Covers castling, en passant, promotions and captures of rooks
        # that remove castling rights.
        for fen in POSITIONS:
            self.walk(parse_fen(fen), 2)

    def test_transposition_hashes_equal(self):
        a = parse_fen(START_FEN)
        play(a, "g1f3", "g8f6", "f3g1", "f6g8")
        self.assertEqual(a.hash, parse_fen(START_FEN).hash)
        b = parse_fen(START_FEN)
        play(b, "e2e4", "e7e5", "g1f3")
        c = parse_fen(START_FEN)
        play(c, "g1f3", "e7e5", "e2e4")
        self.assertEqual(b.hash, c.hash)

    def test_side_castling_and_ep_change_hash(self):
        base = parse_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1").hash
        self.assertNotEqual(base, parse_fen("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1").hash)
        self.assertNotEqual(base, parse_fen("r3k2r/8/8/8/8/8/8/R3K2R w Kkq - 0 1").hash)
        with_ep = parse_fen("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1").hash
        without = parse_fen("4k3/8/8/3pP3/8/8/8/4K3 w - - 0 1").hash
        self.assertNotEqual(with_ep, without)

    def test_unusable_ep_square_is_ignored(self):
        # After 1.e4 no black pawn can capture on e3, so the position equals
        # the same placement written without an en-passant square.
        board = parse_fen(START_FEN)
        play(board, "e2e4")
        same = parse_fen("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
        self.assertEqual(board.hash, same.hash)

    def test_history_tracks_played_positions(self):
        board = parse_fen(START_FEN)
        start = board.hash
        play(board, "e2e4", "e7e5")
        self.assertEqual(len(board.history), 2)
        self.assertEqual(board.history[0], start)
        board.unmake_move()
        board.unmake_move()
        self.assertEqual(board.history, [])
        self.assertEqual(board.hash, start)


if __name__ == "__main__":
    unittest.main()
