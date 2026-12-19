"""Search behaviour tests: mate finding, captures, legality of engine moves."""

import unittest

from fen import parse_fen
from moves import legal_moves
from search import Searcher, evaluate, MATE_SCORE


class TestSearch(unittest.TestCase):
    def test_finds_mate_in_one(self):
        # Back-rank mate: Re8#.
        board = parse_fen("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1")
        result = Searcher().search(board, 3)
        self.assertEqual(result.move.uci(), "e1e8")
        self.assertGreater(result.score, MATE_SCORE - 100)

    def test_prefers_free_queen(self):
        board = parse_fen(
            "rnb1kbnr/pppp1ppp/8/4p1q1/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 1")
        result = Searcher().search(board, 3)
        self.assertEqual(result.move.uci(), "f3g5")  # Nxg5 wins the hanging queen

    def test_engine_moves_are_legal(self):
        board = parse_fen("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        searcher = Searcher()
        for _ in range(4):
            result = searcher.search(board, 3)
            self.assertIn(result.move, legal_moves(board))
            board.make_move(result.move)
            reply = legal_moves(board)
            if not reply:
                break
            board.make_move(reply[0])

    def test_evaluation_sign(self):
        board = parse_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        self.assertEqual(evaluate(board), 0)  # symmetric position

    def test_piece_square_tables_face_the_right_way(self):
        # Advanced pawns and a castled king must score better, for both colors.
        e2 = evaluate(parse_fen("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"))
        e4 = evaluate(parse_fen("4k3/8/8/8/4P3/8/8/4K3 w - - 0 1"))
        e7 = evaluate(parse_fen("7k/4P3/8/8/8/8/8/K7 w - - 0 1"))
        self.assertLess(e2, e4)
        self.assertLess(e4, e7)
        black_e5 = evaluate(parse_fen("4k3/8/8/4p3/8/8/8/4K3 b - - 0 1"))
        black_e7 = evaluate(parse_fen("4k3/4p3/8/8/8/8/8/4K3 b - - 0 1"))
        self.assertGreater(black_e5, black_e7)
        castled = evaluate(parse_fen("rnbq1rk1/pppppppp/8/8/8/8/PPPPPPPP/RNBQ1RK1 w - - 0 1"))
        exposed = evaluate(parse_fen("rnbq1rk1/pppppppp/8/8/8/6K1/PPPPPPPP/RNBQ1R2 w - - 0 1"))
        self.assertGreater(castled, exposed)

    def test_king_centralises_in_endgames_only(self):
        corner = evaluate(parse_fen("7k/8/8/8/8/8/P7/K7 w - - 0 1"))
        centre = evaluate(parse_fen("7k/8/8/8/3K4/8/P7/8 w - - 0 1"))
        self.assertGreater(centre, corner + 50)
        # With all pieces on, the castled corner king is still preferred.
        start = "rnbq1rk1/pppppppp/8/8/8/8/PPPPPPPP/RNBQ1RK1 w - - 0 1"
        central = "rnbq1rk1/pppppppp/8/8/8/4K3/PPPPPPPP/RNBQ1R2 w - - 0 1"
        self.assertGreater(evaluate(parse_fen(start)), evaluate(parse_fen(central)))

    def test_evaluation_material(self):
        board = parse_fen("4k3/8/8/8/8/8/8/4K2R w - - 0 1")
        self.assertGreater(evaluate(board), 400)  # extra rook for white

    def test_prefers_shortest_mate(self):
        # Ra8 mates at once; a waiting move such as Kh1 mates a move later.
        # The fixed-depth tree search must still choose the immediate mate.
        board = parse_fen("7k/1R6/8/8/8/8/R7/6K1 w - - 0 1")
        searcher = Searcher()
        score, move = searcher._negamax(board, 4, -2 * MATE_SCORE, 2 * MATE_SCORE)
        self.assertEqual(move.uci(), "a2a8")
        self.assertEqual(score, MATE_SCORE - 1)

    def test_quiescence_sees_en_passant(self):
        board = parse_fen("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1")
        stand_pat = evaluate(board)
        q = Searcher()._quiescence(board, -2 * MATE_SCORE, 2 * MATE_SCORE)
        self.assertGreater(q, stand_pat + 50)  # exd6 wins the d-pawn

    def test_quiescence_sees_promotion(self):
        board = parse_fen("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        stand_pat = evaluate(board)
        q = Searcher()._quiescence(board, -2 * MATE_SCORE, 2 * MATE_SCORE)
        self.assertGreater(q, stand_pat + 700)  # a8=Q

    def test_time_limit_keeps_last_completed_iteration(self):
        # A search cut short by its time budget must return the move of the
        # deepest finished iteration, not a half-searched one.
        board = parse_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        result = Searcher().search(board, 6, time_limit=0.5)
        self.assertGreaterEqual(result.depth, 1)
        self.assertLess(result.depth, 6)
        self.assertLess(result.elapsed, 2.0)
        full = Searcher().search(board, result.depth)
        self.assertEqual(result.move, full.move)
        self.assertEqual(result.score, full.score)

    def test_format_score(self):
        from search import format_score, mate_in
        self.assertEqual(format_score(35), "+35 cp")
        self.assertEqual(format_score(-120), "-120 cp")
        self.assertEqual(format_score(MATE_SCORE - 1), "mate in 1")
        self.assertEqual(format_score(MATE_SCORE - 3), "mate in 2")
        self.assertEqual(format_score(-(MATE_SCORE - 2)), "mated in 1")
        self.assertIsNone(mate_in(500))


class TestTranspositionTable(unittest.TestCase):
    POSITIONS = [
        "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    ]

    def test_same_scores_as_plain_search(self):
        for fen in self.POSITIONS:
            plain = Searcher(use_tt=False).search(parse_fen(fen), 3)
            hashed = Searcher(use_tt=True).search(parse_fen(fen), 3)
            self.assertEqual(plain.score, hashed.score, fen)

    def test_searches_fewer_nodes(self):
        fen = "r1bq1rk1/pp2bppp/2n2n2/3p4/3P4/2NBPN2/PP3PPP/R2QK2R w KQ - 0 9"
        # Killers off in both, so the saving measured is the table's alone.
        plain = Searcher(use_tt=False, use_killers=False).search(parse_fen(fen), 3)
        hashed = Searcher(use_tt=True, use_killers=False).search(parse_fen(fen), 3)
        self.assertEqual(plain.score, hashed.score)
        self.assertLess(hashed.nodes, plain.nodes * 0.6)

    def test_mate_scores_survive_the_table(self):
        board = parse_fen("7k/1R6/8/8/8/8/R7/6K1 w - - 0 1")
        searcher = Searcher()
        first = searcher.search(board, 4)
        again = searcher.search(board, 4)   # answered partly from the table
        self.assertEqual(first.move.uci(), "a2a8")
        self.assertEqual(again.move.uci(), "a2a8")
        self.assertEqual(again.score, MATE_SCORE - 1)

    def test_principal_variation_is_legal_and_restores_board(self):
        from fen import to_fen
        board = parse_fen("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        before = to_fen(board)
        searcher = Searcher()
        result = searcher.search(board, 4)
        pv = searcher.principal_variation(board, result.move)
        self.assertEqual(pv[0], result.move)
        self.assertGreaterEqual(len(pv), 2)
        for move in pv:
            self.assertIn(move, legal_moves(board))
            board.make_move(move)
        for _ in pv:
            board.unmake_move()
        self.assertEqual(to_fen(board), before)


class TestQuietMoveOrdering(unittest.TestCase):
    def test_killers_and_history_cut_nodes_not_scores(self):
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"
        without = Searcher(use_killers=False).search(parse_fen(fen), 3)
        searcher = Searcher()
        with_ = searcher.search(parse_fen(fen), 3)
        self.assertEqual(without.score, with_.score)
        self.assertLess(with_.nodes, without.nodes)
        self.assertTrue(searcher.history)
        self.assertTrue(any(k[0] is not None for k in searcher.killers))


if __name__ == "__main__":
    unittest.main()
