"""Negamax search with alpha-beta pruning, material and piece-square
evaluation, MVV-LVA move ordering and a simple quiescence search for
captures."""

import time

from board import (
    WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    EN_PASSANT, Move, popcount,
)
from moves import pseudo_legal_moves, legal_moves

MATE_SCORE = 100000
MATE_BOUND = MATE_SCORE - 1000   # scores beyond this are mate scores

# Transposition table entry flags.
TT_EXACT, TT_LOWER, TT_UPPER = 0, 1, 2

PIECE_VALUES = {PAWN: 100, KNIGHT: 320, BISHOP: 330, ROOK: 500, QUEEN: 900, KING: 0}

# Midgame piece-square tables from the "Simplified Evaluation Function"
# (Tomasz Michniewski), written as the board is drawn from White's side:
# the first row is rank 8 (a8..h8) and the last row is rank 1.  White
# looks a square up with ``square ^ 56``; Black uses the square as is,
# which mirrors the table vertically.
PAWN_PSQT = [
      0,   0,   0,   0,   0,   0,   0,   0,
     50,  50,  50,  50,  50,  50,  50,  50,
     10,  10,  20,  30,  30,  20,  10,  10,
      5,   5,  10,  25,  25,  10,   5,   5,
      0,   0,   0,  20,  20,   0,   0,   0,
      5,  -5, -10,   0,   0, -10,  -5,   5,
      5,  10,  10, -20, -20,  10,  10,   5,
      0,   0,   0,   0,   0,   0,   0,   0,
]
KNIGHT_PSQT = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20,   0,   0,   0,   0, -20, -40,
    -30,   0,  10,  15,  15,  10,   0, -30,
    -30,   5,  15,  20,  20,  15,   5, -30,
    -30,   0,  15,  20,  20,  15,   0, -30,
    -30,   5,  10,  15,  15,  10,   5, -30,
    -40, -20,   0,   5,   5,   0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]
BISHOP_PSQT = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,  10,  10,   5,   0, -10,
    -10,   5,   5,  10,  10,   5,   5, -10,
    -10,   0,  10,  10,  10,  10,   0, -10,
    -10,  10,  10,  10,  10,  10,  10, -10,
    -10,   5,   0,   0,   0,   0,   5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]
ROOK_PSQT = [
      0,   0,   0,   0,   0,   0,   0,   0,
      5,  10,  10,  10,  10,  10,  10,   5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
     -5,   0,   0,   0,   0,   0,   0,  -5,
      0,   0,   0,   5,   5,   0,   0,   0,
]
QUEEN_PSQT = [
    -20, -10, -10,  -5,  -5, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,   5,   5,   5,   0, -10,
     -5,   0,   5,   5,   5,   5,   0,  -5,
      0,   0,   5,   5,   5,   5,   0,  -5,
    -10,   5,   5,   5,   5,   5,   0, -10,
    -10,   0,   5,   0,   0,   0,   0, -10,
    -20, -10, -10,  -5,  -5, -10, -10, -20,
]
KING_PSQT = [
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
     20,  20,   0,   0,   0,   0,  20,  20,
     20,  30,  10,   0,   0,  10,  30,  20,
]

# Endgame king table (same source): with the queens and most pieces gone
# the king belongs in the centre, not tucked in a corner.
KING_EG_PSQT = [
    -50, -40, -30, -20, -20, -30, -40, -50,
    -30, -20, -10,   0,   0, -10, -20, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -30,   0,   0,   0,   0, -30, -30,
    -50, -30, -30, -30, -30, -30, -30, -50,
]

# Non-pawn material at the start (both sides); used to blend the middlegame
# and endgame king tables as pieces come off.
PHASE_MATERIAL = 2 * (2 * 320 + 2 * 330 + 2 * 500 + 900)

PSQT = {PAWN: PAWN_PSQT, KNIGHT: KNIGHT_PSQT, BISHOP: BISHOP_PSQT,
        ROOK: ROOK_PSQT, QUEEN: QUEEN_PSQT, KING: KING_PSQT}


def _mirror(square):
    """Flip a square vertically (a1 <-> a8)."""
    return square ^ 56


def evaluate(board):
    """Static evaluation from the side-to-move's perspective (centipawns)."""
    score = 0
    w, b = board.pieces
    non_pawn = 0
    for pt in (KNIGHT, BISHOP, ROOK, QUEEN):
        non_pawn += PIECE_VALUES[pt] * (popcount(w[pt]) + popcount(b[pt]))
    phase = min(non_pawn, PHASE_MATERIAL)   # PHASE_MATERIAL = full middlegame
    for color in (WHITE, BLACK):
        k = board.pieces[color][KING]
        if k:
            sq = (k & -k).bit_length() - 1
            idx = _mirror(sq) if color == WHITE else sq
            val = (KING_PSQT[idx] * phase +
                   KING_EG_PSQT[idx] * (PHASE_MATERIAL - phase)) // PHASE_MATERIAL
            score += val if color == WHITE else -val
        for pt in range(5):
            bb = board.pieces[color][pt]
            while bb:
                s = (bb & -bb).bit_length() - 1
                bb &= bb - 1
                val = PIECE_VALUES[pt] + PSQT[pt][_mirror(s) if color == WHITE else s]
                score += val if color == WHITE else -val
    return score if board.side == WHITE else -score


def _score_to_tt(score, ply):
    """Store mate scores relative to the node, not the root."""
    if score > MATE_BOUND:
        return score + ply
    if score < -MATE_BOUND:
        return score - ply
    return score


def _score_from_tt(score, ply):
    if score > MATE_BOUND:
        return score - ply
    if score < -MATE_BOUND:
        return score + ply
    return score


class SearchResult(object):
    """Outcome of a search.  ``depth`` is the deepest iteration that
    completed; results from an iteration aborted by the time limit are
    discarded because their scores are unreliable."""

    def __init__(self, move, score, depth, nodes, elapsed):
        self.move = move
        self.score = score
        self.depth = depth
        self.nodes = nodes
        self.elapsed = elapsed

    def __repr__(self):
        return "SearchResult(move=%s score=%d depth=%d nodes=%d %.2fs)" % (
            self.move.uci() if self.move else None, self.score, self.depth,
            self.nodes, self.elapsed)


class Searcher(object):
    """Alpha-beta negamax searcher over pseudo-legal moves with legality
    filtering inline (make/unmake)."""

    CHECK_EVERY = 1024  # nodes between clock reads
    TT_MAX_ENTRIES = 500000

    def __init__(self, use_tt=True, use_killers=True):
        self.use_tt = use_tt
        self.use_killers = use_killers   # killer + history ordering
        # Zobrist key -> (depth, score, flag, best move).  Kept across
        # searches so play mode reuses work from the previous move.
        self.tt = {}
        self.tt_hits = 0
        self.killers = [[None, None] for _ in range(128)]   # per ply
        self.history = {}   # (from, to) -> cutoff score for quiet moves
        self.nodes = 0
        self.start_time = 0.0
        self.time_limit = None
        self.stopped = False
        self._next_check = self.CHECK_EVERY

    def _tick(self):
        """Count a node and raise the stop flag once the time budget is
        spent.  The clock is read every CHECK_EVERY nodes."""
        self.nodes += 1
        if self.time_limit is not None and self.nodes >= self._next_check:
            self._next_check = self.nodes + self.CHECK_EVERY
            if time.time() - self.start_time > self.time_limit:
                self.stopped = True

    def _order(self, board, moves, first=None, ply=None):
        """Move ordering: the transposition-table move ``first``, then
        captures by MVV-LVA (most valuable victim, least valuable
        attacker), then the two killer moves for this ``ply``, then quiet
        moves by history score."""
        killers = self.killers[ply] if ply is not None and ply < len(self.killers) else ()
        history = self.history

        def key(move):
            if move == first:
                return 1 << 20
            victim = board.piece_at(move.to)
            attacker = board.piece_at(move.frm)
            bonus = PIECE_VALUES[move.promotion] if move.promotion is not None else 0
            if victim is None:
                if move.flag == EN_PASSANT:
                    return 10 * PIECE_VALUES[PAWN] - PIECE_VALUES[PAWN]
                if bonus:
                    return bonus
                if move in killers:
                    return 95 if move == killers[0] else 90
                h = history.get((move.frm, move.to), 0)
                return 80.0 * h / (h + 1000.0)
            return 10 * PIECE_VALUES[victim[1]] - PIECE_VALUES[attacker[1]] + bonus
        moves.sort(key=key, reverse=True)
        return moves

    def search(self, board, depth, time_limit=None):
        """Iterative deepening to ``depth``; returns a SearchResult."""
        self.nodes = 0
        self.start_time = time.time()
        self.time_limit = time_limit
        self.stopped = False
        self._next_check = self.CHECK_EVERY
        self.tt_hits = 0
        self.killers = [[None, None] for _ in range(128)]
        self.history = {}
        if len(self.tt) > self.TT_MAX_ENTRIES:
            self.tt.clear()
        best_move, best_score, completed = None, -MATE_SCORE * 2, 0
        for d in range(1, depth + 1):
            score, move = self._negamax(board, d, -MATE_SCORE * 2, MATE_SCORE * 2, 0)
            if self.stopped:
                # An aborted iteration only searched part of the tree; keep
                # it only if no iteration finished at all.
                if best_move is None and move is not None:
                    best_move, best_score = move, score
                break
            completed = d
            if move is not None:
                best_move, best_score = move, score
            if abs(score) > MATE_SCORE - 1000:
                break
        return SearchResult(best_move, best_score, completed, self.nodes,
                            time.time() - self.start_time)

    @staticmethod
    def _is_draw(board):
        """Draw rules inside the tree.  A single repetition counts: if the
        position recurs, the side that could avoid it already had the
        chance, so the line is scored as a draw."""
        if board.halfmove >= 100:
            return True
        if board.halfmove >= 4 and board.hash in board.history[-board.halfmove:]:
            return True
        return board.insufficient_material()

    def principal_variation(self, board, first=None, max_len=20):
        """The expected line of play: ``first`` (normally the search's best
        move) followed by the best moves stored in the transposition
        table.  Stops at an unknown, illegal or repeated position."""
        line, seen = [], set()
        move = first
        while len(line) < max_len:
            if move is None:
                entry = self.tt.get(board.hash)
                move = entry[3] if entry else None
            if move is None or board.hash in seen or move not in legal_moves(board):
                break
            seen.add(board.hash)
            line.append(move)
            board.make_move(move)
            move = None
        for _ in line:
            board.unmake_move()
        return line

    def _negamax(self, board, depth, alpha, beta, ply=0):
        """Return (score, best_move).  ``ply`` is the distance from the
        root, used so that nearer mates score higher than distant ones."""
        self._tick()
        color = board.side
        if ply > 0 and self._is_draw(board):
            return 0, None
        if depth == 0:
            return self._quiescence(board, alpha, beta), None

        alpha_orig = alpha
        tt_move = None
        entry = self.tt.get(board.hash) if self.use_tt else None
        if entry is not None:
            e_depth, e_score, e_flag, tt_move = entry
            if ply > 0 and e_depth >= depth:
                score = _score_from_tt(e_score, ply)
                if e_flag == TT_EXACT:
                    self.tt_hits += 1
                    return score, tt_move
                if e_flag == TT_LOWER and score > alpha:
                    alpha = score
                elif e_flag == TT_UPPER and score < beta:
                    beta = score
                if alpha >= beta:
                    self.tt_hits += 1
                    return score, tt_move

        best, best_move = -MATE_SCORE * 2, None
        moves = self._order(board, pseudo_legal_moves(board), tt_move, ply)
        any_legal = False
        for move in moves:
            board.make_move(move)
            if board.in_check(color):
                board.unmake_move()
                continue
            any_legal = True
            child_score, _ = self._negamax(board, depth - 1, -beta, -alpha, ply + 1)
            score = -child_score
            board.unmake_move()
            if score > best:
                best, best_move = score, move
            if best > alpha:
                alpha = best
            if alpha >= beta and self.use_killers and move.promotion is None and \
                    board.piece_at(move.to) is None and move.flag != EN_PASSANT:
                # Quiet move refuted the line: remember it for siblings.
                if ply < len(self.killers):
                    k = self.killers[ply]
                    if k[0] != move:
                        k[1], k[0] = k[0], move
                key = (move.frm, move.to)
                self.history[key] = self.history.get(key, 0) + depth * depth
            if alpha >= beta or self.stopped:
                break

        if not any_legal:
            if board.in_check(color):
                return -MATE_SCORE + ply, None     # checkmated
            return 0, None                          # stalemate
        if self.use_tt and not self.stopped:
            if best <= alpha_orig:
                flag = TT_UPPER
            elif best >= beta:
                flag = TT_LOWER
            else:
                flag = TT_EXACT
            self.tt[board.hash] = (depth, _score_to_tt(best, ply), flag, best_move)
        return best, best_move

    def _quiescence(self, board, alpha, beta):
        self._tick()
        stand_pat = evaluate(board)
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        color = board.side
        # Tactical moves only: captures (including en passant) and queen
        # promotions, which swing material as much as a capture does.
        captures = [m for m in self._order(board, pseudo_legal_moves(board))
                    if board.piece_at(m.to) is not None
                    or m.flag == EN_PASSANT or m.promotion == QUEEN]
        for move in captures:
            board.make_move(move)
            if board.in_check(color):
                board.unmake_move()
                continue
            score = -self._quiescence(board, -beta, -alpha)
            board.unmake_move()
            if self.stopped:
                return alpha
            if score >= beta:
                return beta
            if score > alpha:
                alpha = score
        return alpha


def mate_in(score):
    """Moves to mate for a mate score (positive: side to move mates,
    negative: side to move gets mated), or None for ordinary scores."""
    if score > MATE_BOUND:
        return (MATE_SCORE - score + 1) // 2
    if score < -MATE_BOUND:
        return -((MATE_SCORE + score + 1) // 2)
    return None


def format_score(score):
    """Human-readable score: 'mate in 2', 'mated in 1' or '+35 cp'."""
    m = mate_in(score)
    if m is None:
        return "%+d cp" % score
    if m > 0:
        return "mate in %d" % m
    return "mated in %d" % -m


def find_best_move(board, depth=3, time_limit=None):
    """Convenience wrapper returning (move, score)."""
    searcher = Searcher()
    result = searcher.search(board, depth, time_limit)
    return result.move, result.score
