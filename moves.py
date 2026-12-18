"""Legal move generation for all pieces, including castling, en passant
and promotions.  Pseudo-legal moves are filtered by make/unmake king-safety
checks, which also handles pins and en-passant discovered checks."""

from board import (
    WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    NORMAL, DOUBLE_PAWN, EN_PASSANT, CASTLE_K, CASTLE_Q,
    KNIGHT_MOVES, KING_MOVES, RAYS, PAWN_ATTACKS,
    CASTLE_WK, CASTLE_WQ, CASTLE_BK, CASTLE_BQ,
    A1, E1, H1, A8, E8, H8,
    Move, lsb,
)


def _pawn_moves(board, color, square, moves):
    us_bb = board.occupied(color)
    rank = square // 8
    if color == WHITE:
        one = square + 8
        promo_rank = rank == 6
        start_rank = rank == 1
    else:
        one = square - 8
        promo_rank = rank == 1
        start_rank = rank == 6

    if not (us_bb >> one) & 1 and not (board.occupied(BLACK if color == WHITE else WHITE) >> one) & 1:
        if promo_rank:
            for promo in (QUEEN, ROOK, BISHOP, KNIGHT):
                moves.append(Move(square, one, promotion=promo))
        else:
            moves.append(Move(square, one))
            if start_rank:
                two = one + 8 if color == WHITE else one - 8
                if not (board.all_occupied() >> two) & 1:
                    moves.append(Move(square, two, flag=DOUBLE_PAWN))

    them = board.occupied(BLACK if color == WHITE else WHITE)
    for to in PAWN_ATTACKS[color][square]:
        if (them >> to) & 1:
            if promo_rank:
                for promo in (QUEEN, ROOK, BISHOP, KNIGHT):
                    moves.append(Move(square, to, promotion=promo))
            else:
                moves.append(Move(square, to))
        elif board.ep is not None and to == board.ep:
            moves.append(Move(square, to, flag=EN_PASSANT))


def _knight_and_king_moves(board, color, square, piece_table, moves):
    us = board.occupied(color)
    for to in piece_table[square]:
        if not (us >> to) & 1:
            moves.append(Move(square, to))


def _slider_moves(board, color, square, moves, diagonal, orthogonal):
    us = board.occupied(color)
    for df, dr, path in RAYS[square]:
        is_diag = df != 0 and dr != 0
        if is_diag and not diagonal:
            continue
        if not is_diag and not orthogonal:
            continue
        for to in path:
            bit = 1 << to
            if us & bit:
                break
            moves.append(Move(square, to))
            if board.all_occupied() & bit:
                break


def pseudo_legal_moves(board):
    """All pseudo-legal moves for the side to move (may leave king in check)."""
    color = board.side
    moves = []
    own = board.pieces[color]

    pawns = own[PAWN]
    while pawns:
        s = lsb(pawns)
        pawns &= pawns - 1
        _pawn_moves(board, color, s, moves)

    knights = own[KNIGHT]
    while knights:
        s = lsb(knights)
        knights &= knights - 1
        _knight_and_king_moves(board, color, s, KNIGHT_MOVES, moves)

    king = own[KING]
    if king:
        _knight_and_king_moves(board, color, lsb(king), KING_MOVES, moves)

    for pt in (BISHOP, ROOK, QUEEN):
        bb = own[pt]
        while bb:
            s = lsb(bb)
            bb &= bb - 1
            _slider_moves(board, color, s, moves,
                          diagonal=pt in (BISHOP, QUEEN),
                          orthogonal=pt in (ROOK, QUEEN))

    _castling_moves(board, color, moves)
    return moves


def _castling_moves(board, color, moves):
    them = BLACK if color == WHITE else WHITE
    if board.in_check(color):
        return
    if color == WHITE:
        king_sq, home = E1, 0
        wk, wq = CASTLE_WK, CASTLE_WQ
    else:
        king_sq, home = E8, 7
        wk, wq = CASTLE_BK, CASTLE_BQ

    if board.castling & wk:
        f, g = home * 8 + 5, home * 8 + 6
        if (not board.all_occupied() & ((1 << f) | (1 << g))
                and not board.attacked_by(f, them)
                and not board.attacked_by(g, them)):
            moves.append(Move(king_sq, g, flag=CASTLE_K))
    if board.castling & wq:
        b, c, d = home * 8 + 1, home * 8 + 2, home * 8 + 3
        if (not board.all_occupied() & ((1 << b) | (1 << c) | (1 << d))
                and not board.attacked_by(d, them)
                and not board.attacked_by(c, them)):
            moves.append(Move(king_sq, c, flag=CASTLE_Q))


def legal_moves(board):
    """All fully legal moves for the side to move."""
    color = board.side
    out = []
    for move in pseudo_legal_moves(board):
        board.make_move(move)
        if not board.in_check(color):
            out.append(move)
        board.unmake_move()
    return out


def is_legal(board, move):
    """Check a single move (already pseudo-legal shaped) for legality."""
    color = board.side
    board.make_move(move)
    ok = not board.in_check(color)
    board.unmake_move()
    return ok
