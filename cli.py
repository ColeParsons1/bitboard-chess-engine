"""Command-line interface: ASCII board printing, perft, and interactive
play against the alpha-beta engine."""

import argparse
import sys

from board import WHITE, BLACK
from fen import parse_fen, to_fen, START_FEN
from moves import legal_moves
from perft import perft
from search import Searcher, MATE_SCORE

WELCOME = """Commands:
  e2e4        play a move (from-to, promotion e7e8q)
  go [d]       engine plays a move for the side to move (depth d)
  moves        list legal moves
  board        redraw the board
  fen          print the FEN
  new          reset to the start position
  quit         leave
"""


def parse_move_uci(board, uci):
    """Find the legal move matching a UCI string like 'e2e4' or 'e7e8q'."""
    uci = uci.strip().lower()
    for move in legal_moves(board):
        if move.uci() == uci:
            return move
    return None


def _engine_move(board, searcher, depth):
    result = searcher.search(board, depth)
    print("engine: %s  (score %d, %d nodes, %.2fs)" %
          (result.move.uci(), result.score, result.nodes, result.elapsed))
    board.make_move(result.move)


def play(fen=START_FEN, human_color=WHITE, depth=4):
    """Interactive game: human versus engine.

    The engine automatically replies whenever it is not ``human_color``'s
    turn.  Pass ``human_color=None`` for analysis mode (engine moves only
    on ``go``)."""
    board = parse_fen(fen)
    searcher = Searcher()
    print(WELCOME)
    while True:
        print(board.ascii())
        print("FEN:", to_fen(board))
        print("side to move:", "white" if board.side == WHITE else "black")
        if not legal_moves(board):
            if board.in_check(board.side):
                print("checkmate.")
            else:
                print("stalemate.")
            return
        if human_color is not None and board.side != human_color:
            _engine_move(board, searcher, depth)
            continue
        try:
            line = input("> ").strip()
        except EOFError:
            print()
            return
        if not line:
            continue
        cmd = line.split()[0].lower()
        if cmd == 'quit':
            return
        elif cmd == 'new':
            board = parse_fen(START_FEN)
        elif cmd == 'board':
            continue
        elif cmd == 'fen':
            continue
        elif cmd == 'moves':
            print(' '.join(sorted(m.uci() for m in legal_moves(board))))
        elif cmd == 'go':
            d = int(line.split()[1]) if len(line.split()) > 1 else depth
            _engine_move(board, searcher, d)
        else:
            move = parse_move_uci(board, line)
            if move is None:
                print("illegal move:", line)
            else:
                board.make_move(move)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Bitboard chess engine: perft validation and play mode")
    sub = parser.add_subparsers(dest='command')

    p_perft = sub.add_parser('perft', help='count legal move paths')
    p_perft.add_argument('depth', type=int)
    p_perft.add_argument('--fen', default=START_FEN)
    p_perft.add_argument('--divide', action='store_true',
                        help='print per-root-move node counts')

    p_play = sub.add_parser('play', help='play against the engine')
    p_play.add_argument('--fen', default=START_FEN)
    p_play.add_argument('--color', default='white',
                        choices=['white', 'black', 'both'],
                        help="side you play; 'both' = engine moves only on 'go'")
    p_play.add_argument('--depth', type=int, default=4)

    p_board = sub.add_parser('board', help='print the ASCII board')
    p_board.add_argument('--fen', default=START_FEN)

    p_eval = sub.add_parser('eval', help='static evaluation of a position')
    p_eval.add_argument('--fen', default=START_FEN)

    args = parser.parse_args(argv)

    if args.command == 'perft':
        board = parse_fen(args.fen)
        if args.divide:
            from perft import perft_divide
            total = 0
            for move, count in sorted(perft_divide(board, args.depth).items()):
                print("%s: %d" % (move, count))
                total += count
            print("total: %d" % total)
        else:
            print(perft(board, args.depth))
    elif args.command == 'play':
        color = {'white': WHITE, 'black': BLACK, 'both': None}[args.color]
        play(args.fen, color, args.depth)
    elif args.command == 'eval':
        from search import evaluate
        board = parse_fen(args.fen)
        print(board.ascii())
        print("evaluation (side to move): %d centipawns" % evaluate(board))
    else:
        board = parse_fen(args.fen)
        print(board.ascii())
        if args.command != 'board':
            parser.print_help()


if __name__ == "__main__":
    main()
