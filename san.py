"""Standard Algebraic Notation (SAN): writing moves as ``Nf3``, ``exd5``,
``O-O``, ``e8=Q+`` and reading them back."""

from board import (
    PAWN, KING, PIECE_CHARS, CASTLE_K, CASTLE_Q, EN_PASSANT, sq_name,
)
from moves import legal_moves


def move_to_san(board, move, legal=None):
    """SAN for ``move``, which must be legal in ``board``.  ``legal`` may
    pass the precomputed legal move list."""
    if legal is None:
        legal = legal_moves(board)
    if move.flag == CASTLE_K:
        text = "O-O"
    elif move.flag == CASTLE_Q:
        text = "O-O-O"
    else:
        pt = board.piece_at(move.frm)[1]
        capture = board.piece_at(move.to) is not None or move.flag == EN_PASSANT
        if pt == PAWN:
            text = sq_name(move.frm)[0] + "x" if capture else ""
            text += sq_name(move.to)
            if move.promotion is not None:
                text += "=" + PIECE_CHARS[move.promotion]
        else:
            text = PIECE_CHARS[pt]
            rivals = [m for m in legal
                      if m.to == move.to and m.frm != move.frm
                      and board.piece_at(m.frm)[1] == pt]
            if rivals:
                same_file = any(m.frm % 8 == move.frm % 8 for m in rivals)
                same_rank = any(m.frm // 8 == move.frm // 8 for m in rivals)
                if not same_file:
                    text += sq_name(move.frm)[0]
                elif not same_rank:
                    text += sq_name(move.frm)[1]
                else:
                    text += sq_name(move.frm)
            if capture:
                text += "x"
            text += sq_name(move.to)
    board.make_move(move)
    if board.in_check(board.side):
        text += "#" if not legal_moves(board) else "+"
    board.unmake_move()
    return text


def _strip(text):
    text = text.strip().replace("0-0-0", "O-O-O").replace("0-0", "O-O")
    while text and text[-1] in "+#!?":
        text = text[:-1]
    return text


def parse_san(board, text):
    """Return the legal move written as ``text`` in SAN, or None.  Check
    and annotation suffixes are optional; ``0-0`` is accepted for
    castling."""
    want = _strip(text)
    if not want:
        return None
    legal = legal_moves(board)
    for move in legal:
        if _strip(move_to_san(board, move, legal)) == want:
            return move
    return None


def moves_to_san(board, moves):
    """SAN strings for a sequence of moves played from ``board`` (which is
    left unchanged)."""
    out = []
    for move in moves:
        out.append(move_to_san(board, move))
        board.make_move(move)
    for _ in moves:
        board.unmake_move()
    return out
