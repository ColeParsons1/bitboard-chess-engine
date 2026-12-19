"""Perft: legal move path counting, used to validate move generation."""

import sys

from board import Board, WHITE, BLACK
from fen import parse_fen, START_FEN
from moves import legal_moves


def perft(board, depth):
    """Count leaf nodes of the legal move tree to ``depth``."""
    if depth < 0:
        raise ValueError("perft depth must be >= 0, got %d" % depth)
    if depth == 0:
        return 1
    nodes = 0
    for move in legal_moves(board):
        if depth == 1:
            nodes += 1
            continue
        board.make_move(move)
        nodes += perft(board, depth - 1)
        board.unmake_move()
    return nodes


def perft_divide(board, depth):
    """Per-root-move node counts (divide), returned as {uci: count}."""
    if depth < 1:
        raise ValueError("divide depth must be >= 1, got %d" % depth)
    result = {}
    for move in legal_moves(board):
        if depth == 1:
            result[move.uci()] = 1
            continue
        board.make_move(move)
        result[move.uci()] = perft(board, depth - 1)
        board.unmake_move()
    return result


def _run(board, depth, out=sys.stdout):
    total = 0
    for move, count in sorted(perft_divide(board, depth).items()):
        out.write("%s: %d\n" % (move, count))
        total += count
    out.write("total: %d\n" % total)
    return total


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Perft node counting")
    parser.add_argument("depth", type=int)
    parser.add_argument("--fen", default=START_FEN)
    parser.add_argument("--divide", action="store_true",
                        help="print per-root-move counts")
    args = parser.parse_args(argv)

    board = parse_fen(args.fen)
    if args.divide:
        _run(board, args.depth)
    else:
        print(perft(board, args.depth))


if __name__ == "__main__":
    main()
