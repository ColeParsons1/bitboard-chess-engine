"""Engine-vs-engine matches: the self-play ladder that turns search
changes into a win-rate (and Elo) delta.

Each opening is played twice with colors swapped, so neither engine
profits from a lopsided start.  Games end by mate, stalemate, the draw
rules, or adjudication after ``max_plies``: a win for the side ahead by
at least ADJUDICATE_MARGIN centipawns of material, otherwise a draw."""

import math

from board import WHITE, popcount
from fen import parse_fen
from moves import legal_moves
from search import Searcher, PIECE_VALUES

# Short, balanced openings (after 1-3 moves) so games differ.
OPENINGS = [
    "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
    "rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1",
    "rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
    "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2",
    "rnbqkb1r/pppppppp/5n2/8/2PP4/8/PP2PPPP/RNBQKBNR b KQkq - 0 2",
    "rnbqkbnr/ppp1pppp/8/3p4/2PP4/8/PP2PPPP/RNBQKBNR b KQkq - 0 2",
    "rnbqkbnr/pppp1ppp/4p3/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
    "rnbqkbnr/pp1ppppp/2p5/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
]


class EngineConfig(object):
    """A player: fixed depth and/or seconds per move."""

    def __init__(self, name, depth=3, time_limit=None):
        self.name = name
        self.depth = depth
        self.time_limit = time_limit

    def __repr__(self):
        if self.time_limit:
            return "%s(%.2fs)" % (self.name, self.time_limit)
        return "%s(d%d)" % (self.name, self.depth)


ADJUDICATE_MARGIN = 300   # a clean extra minor piece or more


def material_balance(board):
    """White's material minus Black's, in centipawns (no king)."""
    total = 0
    for pt, value in PIECE_VALUES.items():
        total += value * (popcount(board.pieces[WHITE][pt]) -
                          popcount(board.pieces[1 - WHITE][pt]))
    return total


def play_game(fen, white, black, max_plies=120):
    """Play one game; returns (score for white in {1, 0.5, 0}, reason,
    plies played)."""
    board = parse_fen(fen)
    searchers = {WHITE: (white, Searcher()), 1 - WHITE: (black, Searcher())}
    plies = 0
    while True:
        if not legal_moves(board):
            if board.in_check(board.side):
                return (0.0 if board.side == WHITE else 1.0), "checkmate", plies
            return 0.5, "stalemate", plies
        reason = board.draw_reason()
        if reason:
            return 0.5, reason, plies
        if plies >= max_plies:
            balance = material_balance(board)
            if abs(balance) >= ADJUDICATE_MARGIN:
                return (1.0 if balance > 0 else 0.0), "material adjudication", plies
            return 0.5, "adjudicated draw", plies
        cfg, searcher = searchers[board.side]
        result = searcher.search(board, cfg.depth, cfg.time_limit)
        board.make_move(result.move)
        plies += 1


def elo_difference(score):
    """Elo gap implied by an expected score in (0, 1); +/-inf at the ends."""
    if score <= 0.0:
        return float("-inf")
    if score >= 1.0:
        return float("inf")
    return -400.0 * math.log10(1.0 / score - 1.0)


def run_match(a, b, openings=None, max_plies=120, log=None):
    """Play every opening twice (a as white, then b as white).  Returns a
    dict with a's wins/draws/losses, score fraction and Elo difference."""
    openings = OPENINGS if openings is None else openings
    wins = draws = losses = 0
    for i, fen in enumerate(openings):
        for a_white in (True, False):
            white, black = (a, b) if a_white else (b, a)
            score, reason, plies = play_game(fen, white, black, max_plies)
            a_score = score if a_white else 1.0 - score
            if a_score == 1.0:
                wins += 1
            elif a_score == 0.0:
                losses += 1
            else:
                draws += 1
            if log:
                log("game %2d: %s vs %s  %s  (%s, %d plies)" % (
                    2 * i + (0 if a_white else 1) + 1, white, black,
                    {1.0: "1-0", 0.5: "1/2-1/2", 0.0: "0-1"}[score], reason, plies))
    games = wins + draws + losses
    frac = (wins + 0.5 * draws) / games if games else 0.0
    return {"games": games, "wins": wins, "draws": draws, "losses": losses,
            "score": frac, "elo": elo_difference(frac)}
