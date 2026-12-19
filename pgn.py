"""PGN export: turn a played game into Portable Game Notation."""

import datetime

from board import WHITE
from fen import parse_fen, START_FEN
from moves import legal_moves
from san import move_to_san


def game_result(board):
    """PGN result token for the position reached: '1-0', '0-1',
    '1/2-1/2' or '*' when the game is still going."""
    if not legal_moves(board):
        if board.in_check(board.side):
            return "0-1" if board.side == WHITE else "1-0"
        return "1/2-1/2"
    if board.draw_reason():
        return "1/2-1/2"
    return "*"


def game_to_pgn(start_fen, moves, result=None, white="?", black="?",
                event="Casual game", date=None):
    """PGN text for ``moves`` (Move objects) played from ``start_fen``.
    The result defaults to whatever the final position implies."""
    board = parse_fen(start_fen)
    tokens = []
    number = board.fullmove
    if board.side != WHITE:
        tokens.append("%d..." % number)
    for move in moves:
        if board.side == WHITE:
            tokens.append("%d." % board.fullmove)
        tokens.append(move_to_san(board, move))
        board.make_move(move)
    if result is None:
        result = game_result(board)
    tokens.append(result)

    if date is None:
        date = datetime.date.today().strftime("%Y.%m.%d")
    tags = [("Event", event), ("Site", "?"), ("Date", date), ("Round", "-"),
            ("White", white), ("Black", black), ("Result", result)]
    if start_fen.split()[:4] != START_FEN.split()[:4] or number != 1:
        tags += [("SetUp", "1"), ("FEN", start_fen)]
    lines = ['[%s "%s"]' % (k, v.replace('"', "'")) for k, v in tags]
    lines.append("")
    # Wrap movetext at 80 columns as the PGN standard recommends.
    line = ""
    for tok in tokens:
        if line and len(line) + 1 + len(tok) > 80:
            lines.append(line)
            line = tok
        else:
            line = tok if not line else line + " " + tok
    lines.append(line)
    return "\n".join(lines) + "\n"
