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
            board.castling |= {'K': CASTLE_WK, 'Q': CASTLE_WQ,
                               'k': CASTLE_BK, 'q': CASTLE_BQ}[ch]

    ep = parts[3] if len(parts) > 3 else '-'
    board.ep = None if ep in ('-', '') else (ord(ep[0]) - ord('a')) + (int(ep[1]) - 1) * 8

    board.halfmove = int(parts[4]) if len(parts) > 4 else 0
    board.fullmove = int(parts[5]) if len(parts) > 5 else 1
    return board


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
