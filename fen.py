"""FEN parsing and serialization (Forsyth-Edwards Notation)."""

from board import (
    Board, WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
    CASTLE_WK, CASTLE_WQ, CASTLE_BK, CASTLE_BQ,
)

CHAR_TO_PIECE = {
    'P': (WHITE, PAWN), 'N': (WHITE, KNIGHT), 'B': (WHITE, BISHOP),
    'R': (WHITE, ROOK), 'Q': (WHITE, QUEEN), 'K': (WHITE, KING),
    'p': (BLACK, PAWN), 'n': (BLACK, KNIGHT), 'b': (BLACK, BISHOP),
    'r': (BLACK, ROOK), 'q': (BLACK, QUEEN), 'k': (BLACK, KING),
}

PIECE_TO_CHAR = {(c, p): ch for ch, (c, p) in CHAR_TO_PIECE.items()}

_CASTLE_BITS = {'K': CASTLE_WK, 'Q': CASTLE_WQ, 'k': CASTLE_BK, 'q': CASTLE_BQ}

# Castling right -> (color, king square, rook square) that it requires.
_CASTLE_HOMES = [(CASTLE_WK, WHITE, 4, 7), (CASTLE_WQ, WHITE, 4, 0),
                 (CASTLE_BK, BLACK, 60, 63), (CASTLE_BQ, BLACK, 60, 56)]

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def parse_fen(fen):
    """Build a Board from a FEN string."""
    parts = fen.split()
    if len(parts) < 2:
        raise ValueError("FEN needs at least piece placement and side: %r" % fen)
    board = Board()

    rows = parts[0].split('/')
    if len(rows) != 8:
        raise ValueError("FEN board must have 8 ranks: %r" % fen)
    for i, row in enumerate(rows):
        rank = 7 - i
        file = 0
        for ch in row:
            if ch.isdigit():
                file += int(ch)
            elif ch in CHAR_TO_PIECE:
                if file > 7:
                    raise ValueError("rank overflow in FEN: %r" % fen)
                color, pt = CHAR_TO_PIECE[ch]
                board.pieces[color][pt] |= 1 << (rank * 8 + file)
                file += 1
            else:
                raise ValueError("bad FEN character %r" % ch)
        if file != 8:
            raise ValueError("rank %d has %d files in FEN: %r" % (rank + 1, file, fen))

    side = parts[1]
    if side == 'w':
        board.side = WHITE
    elif side == 'b':
        board.side = BLACK
    else:
        raise ValueError("bad side to move %r" % side)

    castling = parts[2] if len(parts) > 2 else '-'
    board.castling = 0
    if castling != '-':
        for ch in castling:
            bit = _CASTLE_BITS.get(ch)
            if bit is None or board.castling & bit:
                raise ValueError("bad castling field %r" % castling)
            board.castling |= bit

    ep = parts[3] if len(parts) > 3 else '-'
    if ep == '-':
        board.ep = None
    else:
        if (len(ep) != 2 or ep[0] not in 'abcdefgh'
                or ep[1] != ('6' if board.side == WHITE else '3')):
            raise ValueError("bad en-passant square %r for %s to move"
                             % (ep, 'white' if board.side == WHITE else 'black'))
        board.ep = (ord(ep[0]) - ord('a')) + (int(ep[1]) - 1) * 8

    try:
        board.halfmove = int(parts[4]) if len(parts) > 4 else 0
        board.fullmove = int(parts[5]) if len(parts) > 5 else 1
    except ValueError:
        raise ValueError("move counters must be integers: %r" % fen)
    if board.halfmove < 0 or board.fullmove < 1:
        raise ValueError("move counters out of range: %r" % fen)
    if len(parts) > 6:
        raise ValueError("too many FEN fields: %r" % fen)

    _validate(board)
    board.hash = board.compute_hash()
    return board


def _validate(board):
    """Reject positions the move generator cannot handle sensibly."""
    for color, name in ((WHITE, 'white'), (BLACK, 'black')):
        kings = bin(board.pieces[color][KING]).count('1')
        if kings != 1:
            raise ValueError("%s must have exactly one king (found %d)"
                             % (name, kings))
    back_ranks = 0xFF | (0xFF << 56)
    if (board.pieces[WHITE][PAWN] | board.pieces[BLACK][PAWN]) & back_ranks:
        raise ValueError("pawns cannot stand on the first or eighth rank")
    for bit, color, king_sq, rook_sq in _CASTLE_HOMES:
        if board.castling & bit and not (
                board.pieces[color][KING] >> king_sq & 1
                and board.pieces[color][ROOK] >> rook_sq & 1):
            raise ValueError("castling right without king and rook on "
                             "their home squares")
    them = BLACK if board.side == WHITE else WHITE
    if board.in_check(them):
        raise ValueError("the side not to move is in check")


def to_fen(board):
    """Serialize a Board back into a FEN string."""
    rows = []
    for rank in range(7, -1, -1):
        empty = 0
        row = []
        for file in range(8):
            pc = board.piece_at(rank * 8 + file)
            if pc is None:
                empty += 1
            else:
                if empty:
                    row.append(str(empty))
                    empty = 0
                row.append(PIECE_TO_CHAR[pc])
        if empty:
            row.append(str(empty))
        rows.append(''.join(row))

    side = 'w' if board.side == WHITE else 'b'

    castling = ''
    if board.castling & CASTLE_WK:
        castling += 'K'
    if board.castling & CASTLE_WQ:
        castling += 'Q'
    if board.castling & CASTLE_BK:
        castling += 'k'
    if board.castling & CASTLE_BQ:
        castling += 'q'
    if not castling:
        castling = '-'

    if board.ep is None:
        ep = '-'
    else:
        ep = chr(ord('a') + board.ep % 8) + str(board.ep // 8 + 1)

    return "%s %s %s %s %d %d" % ('/'.join(rows), side, castling, ep,
                                  board.halfmove, board.fullmove)
