"""Command-line interface: ASCII board printing, perft, and interactive
play against the alpha-beta engine."""

import argparse
import sys

from board import WHITE, BLACK
from fen import parse_fen, to_fen, START_FEN
from moves import legal_moves
from perft import perft
from search import Searcher, MATE_SCORE, format_score
from san import move_to_san, parse_san, moves_to_san
from pgn import game_to_pgn

WELCOME = """Commands:
  e2e4 / Nf3   play a move in UCI (promotion e7e8q) or SAN
  go [d]       engine plays a move for the side to move (depth d)
  moves        list legal moves
  undo         take back the last move (and the engine's reply)
  board        redraw the board
  fen          print the FEN
  pgn          print the game so far as PGN
  new          go back to the starting position
  quit         leave
"""


def _fen_arg(text):
    """argparse type: parse and validate a FEN, so errors are reported as
    clean usage errors rather than tracebacks."""
    try:
        parse_fen(text)
    except (ValueError, IndexError) as exc:
        raise argparse.ArgumentTypeError("invalid FEN: %s" % exc)
    return text


def _depth_arg(minimum):
    def parse(text):
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError("depth must be an integer: %r" % text)
        if value < minimum:
            raise argparse.ArgumentTypeError("depth must be >= %d" % minimum)
        return value
    return parse


def parse_move(board, text):
    """Accept a move in UCI (``g1f3``) or SAN (``Nf3``, ``O-O``)."""
    return parse_move_uci(board, text) or parse_san(board, text)


def parse_move_uci(board, uci):
    """Find the legal move matching a UCI string like 'e2e4' or 'e7e8q'."""
    uci = uci.strip().lower()
    for move in legal_moves(board):
        if move.uci() == uci:
            return move
    return None


def _seconds_arg(text):
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("time must be a number of seconds: %r" % text)
    if not value > 0:
        raise argparse.ArgumentTypeError("time must be positive")
    return value


def _engine_move(board, searcher, depth, time_limit=None):
    result = searcher.search(board, depth, time_limit)
    print("engine: %s %s  (%s, depth %d, %d nodes, %.2fs)" %
          (result.move.uci(), move_to_san(board, result.move),
           format_score(result.score), result.depth,
           result.nodes, result.elapsed))
    board.make_move(result.move)


def analyse(board, depth, time_limit=None, out=None):
    """Iterative-deepening analysis printing one line per finished depth:
    depth, score, nodes, time and the principal variation in SAN."""
    out = out or sys.stdout
    searcher = Searcher()
    result = None
    for d in range(1, depth + 1):
        remaining = None
        if time_limit is not None:
            remaining = time_limit - (result.elapsed if result else 0.0)
            if remaining <= 0:
                break
        step = searcher.search(board, d, remaining)
        if step.depth < d:          # ran out of time inside this depth
            break
        elapsed = step.elapsed + (result.elapsed if result else 0.0)
        result = step
        result.elapsed = elapsed
        pv = searcher.principal_variation(board, step.move)
        out.write("depth %2d  %-10s nodes %7d  %6.2fs  pv %s\n" % (
            d, format_score(step.score), step.nodes, elapsed,
            " ".join(moves_to_san(board, pv))))
        if abs(step.score) > MATE_SCORE - 1000:
            break
    if result is None:   # not even depth 1 finished in time
        result = searcher.search(board, 1)
    out.write("bestmove %s (%s)\n" % (result.move.uci(), move_to_san(board, result.move)))
    return result


def _game_pgn(start_fen, board, human_color):
    names = {WHITE: "?", BLACK: "?"}
    if human_color is not None:
        names[human_color] = "Human"
        names[BLACK if human_color == WHITE else WHITE] = "bitboard-chess-engine"
    return game_to_pgn(start_fen, [u[0] for u in board._undo],
                       white=names[WHITE], black=names[BLACK])


def play(fen=START_FEN, human_color=WHITE, depth=4, time_limit=None,
         pgn_path=None):
    """Interactive game: human versus engine.

    ``time_limit`` caps each engine move in seconds; the search then
    returns the deepest iteration finished in time (up to ``depth``).

    The engine automatically replies whenever it is not ``human_color``'s
    turn.  Pass ``human_color=None`` for analysis mode (engine moves only
    on ``go``)."""
    board = parse_fen(fen)
    start_fen = fen
    try:
        _play_loop(board, start_fen, human_color, depth, time_limit)
    finally:
        if pgn_path:
            with open(pgn_path, "w") as fh:
                fh.write(_game_pgn(start_fen, board, human_color))
            print("PGN written to", pgn_path)


def _play_loop(board, start_fen, human_color, depth, time_limit):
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
        reason = board.draw_reason()
        if reason:
            print("draw by %s." % reason)
            return
        if human_color is not None and board.side != human_color:
            _engine_move(board, searcher, depth, time_limit)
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
            while board._undo:
                board.unmake_move()
        elif cmd == 'pgn':
            print(_game_pgn(start_fen, board, human_color))
        elif cmd == 'undo':
            if not board._undo:
                print("nothing to undo")
                continue
            board.unmake_move()
            # Against the engine, also take back its reply so it is the
            # human's turn again.
            if (human_color is not None and board.side != human_color
                    and board._undo):
                board.unmake_move()
        elif cmd == 'board':
            continue
        elif cmd == 'fen':
            continue
        elif cmd == 'moves':
            print(' '.join(sorted(m.uci() for m in legal_moves(board))))
        elif cmd == 'go':
            parts = line.split()
            try:
                d = int(parts[1]) if len(parts) > 1 else depth
            except ValueError:
                d = 0
            if d < 1:
                print("usage: go [depth], depth a positive integer")
                continue
            _engine_move(board, searcher, d, time_limit)
        else:
            move = parse_move(board, line)
            if move is None:
                print("illegal move:", line)
            else:
                board.make_move(move)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Bitboard chess engine: perft validation and play mode")
    sub = parser.add_subparsers(dest='command')

    p_perft = sub.add_parser('perft', help='count legal move paths')
    p_perft.add_argument('depth', type=_depth_arg(0))
    p_perft.add_argument('--fen', default=START_FEN, type=_fen_arg)
    p_perft.add_argument('--divide', action='store_true',
                        help='print per-root-move node counts')

    p_play = sub.add_parser('play', help='play against the engine')
    p_play.add_argument('--fen', default=START_FEN, type=_fen_arg)
    p_play.add_argument('--color', default='white',
                        choices=['white', 'black', 'both'],
                        help="side you play; 'both' = engine moves only on 'go'")
    p_play.add_argument('--depth', type=_depth_arg(1), default=None,
                        help='maximum search depth (default 4, or 64 with --time)')
    p_play.add_argument('--time', type=_seconds_arg, default=None,
                        help='seconds per engine move (iterative deepening '
                             'stops at the last finished depth)')
    p_play.add_argument('--pgn', metavar='FILE', default=None,
                        help='write the game as PGN to FILE when play ends')

    p_search = sub.add_parser('search', help='analyse a position and print the best line')
    p_search.add_argument('--fen', default=START_FEN, type=_fen_arg)
    p_search.add_argument('--depth', type=_depth_arg(1), default=None,
                          help='maximum depth (default 4, or 64 with --time)')
    p_search.add_argument('--time', type=_seconds_arg, default=None,
                          help='seconds to think')

    sub.add_parser('uci', help='speak the UCI protocol on stdin/stdout')

    p_match = sub.add_parser('match', help='engine-vs-engine match (A vs B)')
    p_match.add_argument('--depth-a', type=_depth_arg(1), default=3)
    p_match.add_argument('--depth-b', type=_depth_arg(1), default=2)
    p_match.add_argument('--time-a', type=_seconds_arg, default=None)
    p_match.add_argument('--time-b', type=_seconds_arg, default=None)
    p_match.add_argument('--openings', type=_depth_arg(1), default=4,
                         help='number of openings (each played with both colors)')
    p_match.add_argument('--max-plies', type=_depth_arg(1), default=120,
                         help='adjudicate a draw after this many plies')

    p_board = sub.add_parser('board', help='print the ASCII board')
    p_board.add_argument('--fen', default=START_FEN, type=_fen_arg)

    p_eval = sub.add_parser('eval', help='static evaluation of a position')
    p_eval.add_argument('--fen', default=START_FEN, type=_fen_arg)

    args = parser.parse_args(argv)

    if args.command == 'perft':
        board = parse_fen(args.fen)
        if args.divide and args.depth < 1:
            parser.error("--divide needs depth >= 1")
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
        depth = args.depth
        if depth is None:
            depth = 64 if args.time is not None else 4
        play(args.fen, color, depth, args.time, args.pgn)
    elif args.command == 'match':
        from match import EngineConfig, OPENINGS, run_match
        if args.openings > len(OPENINGS):
            parser.error("--openings must be <= %d" % len(OPENINGS))
        a = EngineConfig("A", args.depth_a, args.time_a)
        b = EngineConfig("B", args.depth_b, args.time_b)
        r = run_match(a, b, OPENINGS[:args.openings], args.max_plies, log=print)
        print("%s vs %s: +%d =%d -%d  score %.1f%%  Elo %+.0f" % (
            a, b, r["wins"], r["draws"], r["losses"], 100 * r["score"], r["elo"]))
    elif args.command == 'uci':
        import uci
        uci.main()
    elif args.command == 'search':
        board = parse_fen(args.fen)
        if not legal_moves(board):
            print("no legal moves: %s" % ("checkmate" if board.in_check(board.side)
                                          else "stalemate"))
            return
        depth = args.depth or (64 if args.time is not None else 4)
        analyse(board, depth, args.time)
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
